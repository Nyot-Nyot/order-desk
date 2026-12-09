"""Static security checks for the Supabase SQL migrations.

These checks act as an offline proxy for the Supabase Security Advisor. They
assert the invariants that the advisor flags as lints:

* every ``public`` table has Row Level Security enabled,
* policies are declared per operation (no ``for all`` policies, which would
  trigger ``multiple_permissive_policies``),
* functions used inside RLS expressions are wrapped in ``(select ...)`` so the
  policy expression is evaluated once per query instead of once per row,
* ``security definer`` functions pin ``search_path``.
"""

import re
from pathlib import Path

import pytest

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "supabase" / "migrations"
MIGRATION_FILES = sorted(MIGRATIONS_DIR.glob("*.sql"))

CREATE_TABLE_RE = re.compile(
    r"create\s+table\s+(?:if\s+not\s+exists\s+)?public\.(\w+)",
    re.IGNORECASE,
)
RLS_ENABLE_RE = re.compile(
    r"alter\s+table\s+public\.(\w+)\s+enable\s+row\s+level\s+security",
    re.IGNORECASE,
)
FOR_ALL_RE = re.compile(r"\bfor\s+all\b", re.IGNORECASE)


def _all_sql() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in MIGRATION_FILES)


def test_migrations_exist() -> None:
    """The repository ships the expected set of ordered SQL migrations."""
    assert MIGRATION_FILES, "no Supabase migrations found"
    assert len(MIGRATION_FILES) >= 6


def test_every_public_table_enables_row_level_security() -> None:
    """Each created ``public`` table must have RLS switched on."""
    sql = _all_sql()
    created = {name.lower() for name in CREATE_TABLE_RE.findall(sql)}
    protected = {name.lower() for name in RLS_ENABLE_RE.findall(sql)}
    assert created, "no public tables detected in migrations"
    assert created <= protected, f"tables without RLS: {sorted(created - protected)}"


def test_policies_avoid_permissive_for_all() -> None:
    """``for all`` policies produce multiple-permissive-policy advisor lints."""
    offenders = [
        path.name for path in MIGRATION_FILES if FOR_ALL_RE.search(path.read_text(encoding="utf-8"))
    ]
    assert not offenders, f"permissive policies found in: {offenders}"


def test_rls_helper_functions_are_wrapped_in_select() -> None:
    """``auth.jwt()``/``auth.uid()`` calls inside policies must use ``(select ...)``."""
    offenders: list[str] = []
    pattern = re.compile(r"(?<!\(select\s)\bauth\.(jwt|uid)\(\)")
    for path in MIGRATION_FILES:
        for line in path.read_text(encoding="utf-8").splitlines():
            is_policy_expression = (
                "using (" in line.lower() or "with check (" in line.lower()
            )
            if is_policy_expression and pattern.search(line):
                offenders.append(f"{path.name}: {line.strip()}")
    assert not offenders, "unwrapped auth helper calls:\n" + "\n".join(offenders)


@pytest.mark.parametrize("path", MIGRATION_FILES, ids=lambda p: p.name)
def test_trigger_functions_pin_search_path(path: Path) -> None:
    """Every ``security definer``/trigger function must pin ``search_path``."""
    sql = path.read_text(encoding="utf-8")
    for match in re.finditer(
        r"create\s+(?:or\s+replace\s+)?function\b.*?\$\$;",
        sql,
        re.IGNORECASE | re.DOTALL,
    ):
        definition = match.group(0)
        assert "search_path" in definition.lower(), (
            f"{path.name}: function without a pinned search_path:\n{definition[:200]}"
        )
