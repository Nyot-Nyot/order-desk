"""Products application services (catalog, CSV import, aliases, search, unit conversions)."""

import csv
import io
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from modules.products.domain.rules import (
    MatchType,
    ProductStatus,
    fuzzy_similarity,
    normalize_product_text,
    normalize_unit,
)
from modules.products.infrastructure.models import (
    ProductAliasModel,
    ProductModel,
    UnitConversionModel,
)
from modules.products.infrastructure.repositories import ProductRepository
from modules.tenants.infrastructure.models import TenantModel
from shared.exceptions.errors import ConflictError, NotFoundError, ValidationAppError

REQUIRED_PRODUCT_COLUMNS = frozenset(
    {"sku", "product_name", "base_unit", "selling_unit", "product_status"}
)
FUZZY_MATCH_THRESHOLD = 0.72
FUZZY_AMBIGUITY_MARGIN = 0.08


@dataclass(frozen=True, slots=True)
class ProductImportRowError:
    """Validation or conflict error reported for a CSV row."""

    row_number: int
    sku: str | None
    reason: str


@dataclass(frozen=True, slots=True)
class ProductImportResult:
    """Summary of a product CSV import operation."""

    created: int
    rejected: int
    errors: list[ProductImportRowError]


@dataclass(frozen=True, slots=True)
class AliasCreationResult:
    """Result of attaching an alias to a product, including ambiguity check."""

    alias: ProductAliasModel
    is_ambiguous: bool
    ambiguous_with_skus: list[str]


@dataclass(frozen=True, slots=True)
class ProductSearchMatch:
    """Ranked candidate returned by product search."""

    product: ProductModel
    match_type: MatchType
    matched_term: str
    score: float = 1.0


@dataclass(frozen=True, slots=True)
class ProductSearchResult:
    """Search outcome highlighting ambiguity when multiple SKUs match."""

    query: str
    is_ambiguous: bool
    candidates: list[ProductSearchMatch]


@dataclass(frozen=True, slots=True)
class UnitConversionResult:
    """Converted quantity and unit metadata."""

    original_quantity: Decimal
    original_unit: str
    normalized_quantity: Decimal
    normalized_unit: str
    factor: Decimal


class ProductService:
    """Business operations for catalog, aliases, search, and unit conversions."""

    def __init__(
        self,
        db: Session,
        repo: ProductRepository | None = None,
        tenant: TenantModel | None = None,
    ) -> None:
        self._db = db
        self._tenant = tenant
        self._repo = repo or ProductRepository(db, tenant=tenant)

    @property
    def _tenant_id(self) -> UUID | None:
        return self._tenant.id if self._tenant is not None else None

    def list_products(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ProductModel], int]:
        """List catalog products with optional filters."""
        return self._repo.list_products(search=search, status=status, limit=limit, offset=offset)

    def get_product(self, identifier: str) -> ProductModel:
        """Retrieve a product by UUID or SKU."""
        product: ProductModel | None = None
        try:
            product = self._repo.get_by_id(UUID(identifier))
        except ValueError:
            product = self._repo.get_by_sku(identifier)
        if product is None:
            raise NotFoundError(
                code="PRODUCT_NOT_FOUND",
                message=f"Product '{identifier}' was not found",
            )
        return product

    def add_alias(self, identifier: str, alias_text: str) -> AliasCreationResult:
        """Attach an alias to a product and report if shared with other SKUs."""
        product = self.get_product(identifier)
        cleaned = alias_text.strip()
        normalized = normalize_product_text(cleaned)
        if not normalized:
            raise ValidationAppError(
                code="INVALID_ALIAS",
                message="Product alias cannot be empty",
            )

        existing = self._repo.find_aliases(normalized)
        if any(item.product_id == product.id for item in existing):
            raise ConflictError(
                code="DUPLICATE_ALIAS",
                message=f"Alias '{cleaned}' already exists on SKU '{product.sku}'",
            )

        alias_model = self._repo.add_alias(
            ProductAliasModel(
                product_id=product.id,
                alias=cleaned,
                normalized_alias=normalized,
            )
        )
        self._db.commit()

        other_skus = sorted(
            {item.product.sku for item in existing if item.product_id != product.id}
        )
        return AliasCreationResult(
            alias=alias_model,
            is_ambiguous=len(other_skus) > 0,
            ambiguous_with_skus=other_skus,
        )

    def register_unit_conversion(
        self,
        *,
        from_unit: str,
        to_unit: str,
        factor: Decimal,
        product_identifier: str | None = None,
    ) -> UnitConversionModel:
        """Register a product-specific or global unit conversion rule."""
        norm_from = normalize_unit(from_unit)
        norm_to = normalize_unit(to_unit)
        if not norm_from or not norm_to or norm_from == norm_to:
            raise ValidationAppError(
                code="INVALID_UNIT_CONVERSION",
                message="from_unit and to_unit must be distinct non-empty units",
            )
        if factor <= 0:
            raise ValidationAppError(
                code="INVALID_UNIT_CONVERSION",
                message="Conversion factor must be positive",
            )

        product_id: UUID | None = None
        if product_identifier:
            product_id = self.get_product(product_identifier).id

        if (
            self._repo.get_unit_conversion(
                product_id=product_id,
                from_unit=norm_from,
                to_unit=norm_to,
            )
            is not None
        ):
            raise ConflictError(
                code="DUPLICATE_UNIT_CONVERSION",
                message=f"Conversion '{norm_from}' -> '{norm_to}' already exists",
            )

        conversion = self._repo.create_unit_conversion(
            UnitConversionModel(
                product_id=product_id,
                from_unit=norm_from,
                to_unit=norm_to,
                factor=factor,
                is_active=True,
            )
        )
        self._db.commit()
        return conversion

    def list_unit_conversions(
        self, product_identifier: str | None = None
    ) -> list[UnitConversionModel]:
        """List active unit conversion rules."""
        product_id = self.get_product(product_identifier).id if product_identifier else None
        return self._repo.list_unit_conversions(product_id=product_id)

    def convert_quantity(
        self,
        *,
        product_id: UUID,
        quantity: Decimal,
        from_unit: str,
        to_unit: str,
    ) -> UnitConversionResult:
        """Convert quantity using configured product-specific or global rules."""
        if quantity <= 0:
            raise ValidationAppError(
                code="INVALID_QUANTITY",
                message="Quantity must be greater than zero",
            )
        norm_from = normalize_unit(from_unit)
        norm_to = normalize_unit(to_unit)
        if not norm_from or not norm_to:
            raise ValidationAppError(
                code="UNKNOWN_UNIT",
                message="Unit cannot be empty",
            )

        if norm_from == norm_to:
            return UnitConversionResult(
                original_quantity=quantity,
                original_unit=norm_from,
                normalized_quantity=quantity,
                normalized_unit=norm_to,
                factor=Decimal("1"),
            )

        rule = self._repo.get_unit_conversion(
            product_id=product_id,
            from_unit=norm_from,
            to_unit=norm_to,
        )
        if rule is None:
            rule = self._repo.get_unit_conversion(
                product_id=None,
                from_unit=norm_from,
                to_unit=norm_to,
            )
        if rule is None:
            raise ValidationAppError(
                code="UNSUPPORTED_UNIT_CONVERSION",
                message=f"No configured unit conversion from '{norm_from}' to '{norm_to}'",
            )

        factor = Decimal(rule.factor)
        converted = (quantity * factor).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        return UnitConversionResult(
            original_quantity=quantity,
            original_unit=norm_from,
            normalized_quantity=converted,
            normalized_unit=norm_to,
            factor=factor,
        )

    def search_products(
        self,
        query: str,
        *,
        include_inactive: bool = False,
    ) -> ProductSearchResult:
        """Search products: exact SKU -> exact name -> exact alias -> partial -> fuzzy."""
        normalized_q = normalize_product_text(query)
        if not normalized_q:
            raise ValidationAppError(
                code="EMPTY_SEARCH_QUERY",
                message="Search query cannot be empty",
            )

        candidates = self._repo.search_candidates(query, include_inactive=include_inactive)
        exact_sku_matches: list[ProductSearchMatch] = []
        exact_name_matches: list[ProductSearchMatch] = []
        exact_alias_matches: list[ProductSearchMatch] = []
        partial_matches: list[ProductSearchMatch] = []

        for product in candidates:
            if normalize_product_text(product.sku) == normalized_q:
                exact_sku_matches.append(
                    ProductSearchMatch(
                        product=product,
                        match_type=MatchType.EXACT_SKU,
                        matched_term=product.sku,
                    )
                )
            elif normalize_product_text(product.name) == normalized_q:
                exact_name_matches.append(
                    ProductSearchMatch(
                        product=product,
                        match_type=MatchType.EXACT_NAME,
                        matched_term=product.name,
                    )
                )
            else:
                alias_hit = next(
                    (a for a in product.aliases if a.normalized_alias == normalized_q),
                    None,
                )
                if alias_hit is not None:
                    exact_alias_matches.append(
                        ProductSearchMatch(
                            product=product,
                            match_type=MatchType.EXACT_ALIAS,
                            matched_term=alias_hit.alias,
                        )
                    )
                else:
                    partial_matches.append(
                        ProductSearchMatch(
                            product=product,
                            match_type=MatchType.PARTIAL,
                            matched_term=product.name,
                            score=0.9,
                        )
                    )

        if exact_sku_matches:
            selected = exact_sku_matches
            return ProductSearchResult(
                query=query.strip(),
                is_ambiguous=len(selected) > 1,
                candidates=selected,
            )
        if exact_name_matches:
            selected = exact_name_matches
            return ProductSearchResult(
                query=query.strip(),
                is_ambiguous=len(selected) > 1,
                candidates=selected,
            )
        if exact_alias_matches:
            selected = exact_alias_matches
            return ProductSearchResult(
                query=query.strip(),
                is_ambiguous=len(selected) > 1,
                candidates=selected,
            )
        if partial_matches:
            return ProductSearchResult(
                query=query.strip(),
                is_ambiguous=len(partial_matches) > 1,
                candidates=partial_matches,
            )

        fuzzy_matches = self._fuzzy_fallback(normalized_q, include_inactive=include_inactive)
        if not fuzzy_matches:
            return ProductSearchResult(query=query.strip(), is_ambiguous=False, candidates=[])

        top_score = fuzzy_matches[0].score
        close_candidates = [
            match for match in fuzzy_matches if (top_score - match.score) <= FUZZY_AMBIGUITY_MARGIN
        ]
        # Never hide ambiguity when multiple candidates score within margin or top score is modest.
        is_ambiguous = len(close_candidates) > 1
        return ProductSearchResult(
            query=query.strip(),
            is_ambiguous=is_ambiguous,
            candidates=fuzzy_matches[:5],
        )

    def _fuzzy_fallback(
        self,
        normalized_q: str,
        *,
        include_inactive: bool,
    ) -> list[ProductSearchMatch]:
        all_products = self._repo.list_all_for_fuzzy(include_inactive=include_inactive)
        scored: list[ProductSearchMatch] = []
        for product in all_products:
            terms = [product.name, *(a.alias for a in product.aliases)]
            best_term = product.name
            best_score = 0.0
            for term in terms:
                score = fuzzy_similarity(normalized_q, term)
                if score > best_score:
                    best_score = score
                    best_term = term
            if best_score >= FUZZY_MATCH_THRESHOLD:
                scored.append(
                    ProductSearchMatch(
                        product=product,
                        match_type=MatchType.FUZZY,
                        matched_term=best_term,
                        score=round(best_score, 4),
                    )
                )
        scored.sort(key=lambda item: (-item.score, item.product.sku))
        return scored

    def import_csv(self, content: str) -> ProductImportResult:
        """Import products from CSV, rejecting duplicate SKUs and invalid rows."""
        reader = csv.DictReader(io.StringIO(content))
        headers = {h.strip() for h in (reader.fieldnames or []) if h}
        missing = sorted(REQUIRED_PRODUCT_COLUMNS - headers)
        if missing:
            raise ValidationAppError(
                code="INVALID_CSV_HEADERS",
                message=f"Missing required CSV columns: {', '.join(missing)}",
            )

        created = 0
        errors: list[ProductImportRowError] = []

        for row_num, raw_row in enumerate(reader, start=2):
            row = {k.strip(): (v or "").strip() for k, v in raw_row.items() if k}
            sku = row.get("sku", "")
            name = row.get("product_name", "")
            brand = row.get("brand") or None
            description = row.get("description") or None
            base_unit = row.get("base_unit", "")
            selling_unit = row.get("selling_unit", "")
            raw_status = row.get("product_status", "active").lower() or "active"

            if not sku or not name or not base_unit or not selling_unit:
                errors.append(
                    ProductImportRowError(
                        row_number=row_num,
                        sku=sku or None,
                        reason=(
                            "Missing required field (sku, product_name, base_unit, selling_unit)"
                        ),
                    )
                )
                continue

            try:
                status_val = ProductStatus(raw_status)
            except ValueError as exc:
                errors.append(
                    ProductImportRowError(
                        row_number=row_num,
                        sku=sku,
                        reason=f"Invalid product_status '{raw_status}': {exc}",
                    )
                )
                continue

            if self._repo.get_by_sku(sku) is not None:
                errors.append(
                    ProductImportRowError(
                        row_number=row_num,
                        sku=sku,
                        reason=f"Duplicate SKU '{sku}'",
                    )
                )
                continue

            product = ProductModel(
                tenant_id=self._tenant_id,
                sku=sku,
                name=name,
                brand=brand,
                description=description,
                base_unit=normalize_unit(base_unit),
                selling_unit=normalize_unit(selling_unit),
                status=status_val.value,
            )
            self._repo.create(product)

            raw_aliases = row.get("aliases", "")
            if raw_aliases:
                seen_aliases: set[str] = set()
                for part in raw_aliases.split("|"):
                    cleaned_alias = part.strip()
                    norm = normalize_product_text(cleaned_alias)
                    if norm and norm not in seen_aliases:
                        seen_aliases.add(norm)
                        self._repo.add_alias(
                            ProductAliasModel(
                                product_id=product.id,
                                alias=cleaned_alias,
                                normalized_alias=norm,
                            )
                        )
            created += 1

        self._db.commit()
        return ProductImportResult(created=created, rejected=len(errors), errors=errors)

    def create_product(
        self,
        *,
        sku: str,
        name: str,
        brand: str | None = None,
        description: str | None = None,
        base_unit: str,
        selling_unit: str,
        status: str = "active",
    ) -> ProductModel:
        """Create a single catalog product with normalized units."""
        cleaned_sku = sku.strip()
        cleaned_name = name.strip()
        if not cleaned_sku or not cleaned_name:
            raise ValidationAppError(
                code="INVALID_PRODUCT_INPUT",
                message="sku and name are required",
            )

        if self._repo.get_by_sku(cleaned_sku) is not None:
            raise ConflictError(
                code="DUPLICATE_SKU",
                message=f"SKU '{cleaned_sku}' already exists",
            )

        try:
            status_val = ProductStatus(status)
        except ValueError as exc:
            raise ValidationAppError(
                code="INVALID_PRODUCT_STATUS",
                message=f"Invalid product_status '{status}': {exc}",
            ) from exc

        product = self._repo.create(
            ProductModel(
                tenant_id=self._tenant_id,
                sku=cleaned_sku,
                name=cleaned_name,
                brand=brand.strip() if brand else None,
                description=description.strip() if description else None,
                base_unit=normalize_unit(base_unit),
                selling_unit=normalize_unit(selling_unit),
                status=status_val.value,
            )
        )
        self._db.commit()
        return product

    def update_product(
        self,
        product_id: UUID,
        *,
        name: str | None = None,
        brand: str | None = None,
        description: str | None = None,
        base_unit: str | None = None,
        selling_unit: str | None = None,
        status: str | None = None,
    ) -> ProductModel:
        """Update fields of an existing catalog product."""
        product = self.get_product(str(product_id))

        if name is not None:
            cleaned_name = name.strip()
            if not cleaned_name:
                raise ValidationAppError(
                    code="INVALID_PRODUCT_INPUT",
                    message="Product name cannot be empty",
                )
            product.name = cleaned_name

        if brand is not None:
            product.brand = brand.strip() or None

        if description is not None:
            product.description = description.strip() or None

        if base_unit is not None:
            product.base_unit = normalize_unit(base_unit)

        if selling_unit is not None:
            product.selling_unit = normalize_unit(selling_unit)

        if status is not None:
            try:
                status_val = ProductStatus(status)
            except ValueError as exc:
                raise ValidationAppError(
                    code="INVALID_PRODUCT_STATUS",
                    message=f"Invalid product_status '{status}': {exc}",
                ) from exc
            product.status = status_val.value

        self._db.commit()
        return product
