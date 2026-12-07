"""Products application services (catalog, CSV import, aliases, and search)."""

import csv
import io
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from modules.products.domain.rules import (
    MatchType,
    ProductStatus,
    normalize_product_text,
)
from modules.products.infrastructure.models import ProductAliasModel, ProductModel
from modules.products.infrastructure.repositories import ProductRepository
from shared.exceptions.errors import ConflictError, NotFoundError, ValidationAppError

REQUIRED_PRODUCT_COLUMNS = frozenset(
    {"sku", "product_name", "base_unit", "selling_unit", "product_status"}
)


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


@dataclass(frozen=True, slots=True)
class ProductSearchResult:
    """Search outcome highlighting ambiguity when multiple SKUs match."""

    query: str
    is_ambiguous: bool
    candidates: list[ProductSearchMatch]


class ProductService:
    """Business operations for the official product catalog and aliases."""

    def __init__(self, db: Session, repo: ProductRepository | None = None) -> None:
        self._db = db
        self._repo = repo or ProductRepository(db)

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

    def search_products(
        self,
        query: str,
        *,
        include_inactive: bool = False,
    ) -> ProductSearchResult:
        """Search products using exact SKU, exact name, alias, and partial matches."""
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
                        )
                    )

        # Tiered resolution: never silently pick one when multiple SKUs match the same tier.
        if exact_sku_matches:
            selected = exact_sku_matches
            is_ambiguous = len(selected) > 1
        elif exact_name_matches:
            selected = exact_name_matches
            is_ambiguous = len(selected) > 1
        elif exact_alias_matches:
            selected = exact_alias_matches
            is_ambiguous = len(selected) > 1
        else:
            selected = partial_matches
            is_ambiguous = len(selected) > 1

        return ProductSearchResult(
            query=query.strip(),
            is_ambiguous=is_ambiguous,
            candidates=selected,
        )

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
                sku=sku,
                name=name,
                brand=brand,
                description=description,
                base_unit=base_unit,
                selling_unit=selling_unit,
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
