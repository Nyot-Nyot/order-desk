"""Tests for the PostgreSQL migration runner (``scripts/migrate.py``).

The runner is exercised against an in-memory fake engine so the ordering,
bookkeeping, and idempotency rules can be verified without a live PostgreSQL
server. The real SQL statements are asserted statically.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts import migrate as migrate_module  # noqa: E402

DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "supabase" / "migrations"


class _FakeResult:
    """Minimal stand-in for a SQLAlchemy result object."""

    def __init__(self, scalar_value: object = None, rows: list[tuple[object, ...]] | None = None):
        self._scalar = scalar_value
        self._rows = rows or []

    def scalar(self) -> object:
        return self._scalar

    def all(self) -> list[tuple[object, ...]]:
        return self._rows


class _FakeConnection:
    """Connection double that records the statements issued by the runner."""

    def __init__(self, engine: _FakeEngine) -> None:
        self._engine = engine

    def execute(self, statement: object, params: dict[str, object] | None = None):
        text = str(statement)
        if "select exists" in text:
            return _FakeResult(scalar_value=self._engine.is_supabase)
        if "select filename, checksum" in text:
            return _FakeResult(rows=list(self._engine.applied_rows))
        if "insert into public.schema_migrations" in text:
            assert params is not None
            self._engine.applied_rows.append((params["filename"], params["checksum"]))
            return _FakeResult()
        if "create table if not exists public.schema_migrations" in text:
            self._engine.bookkeeping += 1
            return _FakeResult()
        self._engine.statements.append(text)
        return _FakeResult()

    def exec_driver_sql(self, sql: str) -> None:
        self._engine.statements.append(sql)

    def __enter__(self) -> _FakeConnection:
        self._engine.transactions += 1
        return self

    def __exit__(self, *_exc: object) -> bool:
        return False


class _FakeEngine:
    """Engine double exposing just enough surface for the migration runner."""

    def __init__(self, *, is_supabase: bool = False) -> None:
        self.is_supabase = is_supabase
        self.applied_rows: list[tuple[object, ...]] = []
        self.statements: list[str] = []
        self.transactions = 0
        self.bookkeeping = 0

    def connect(self) -> _FakeConnection:
        return _FakeConnection(self)

    def begin(self) -> _FakeConnection:
        return _FakeConnection(self)

    def dispose(self) -> None:
        return None


def _migration(tmp_path: Path, name: str, body: str) -> migrate_module.MigrationFile:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return migrate_module.MigrationFile(path=path, sql=body)


def test_discover_migrations_returns_files_in_order(tmp_path: Path) -> None:
    """Migrations are applied in lexicographic file-name order."""
    _migration(tmp_path, "20260101000000_b.sql", "select 2;")
    _migration(tmp_path, "20260101000000_a.sql", "select 1;")
    (tmp_path / "notes.txt").write_text("ignored", encoding="utf-8")

    found = migrate_module.discover_migrations(tmp_path)
    assert [m.filename for m in found] == [
        "20260101000000_a.sql",
        "20260101000000_b.sql",
    ]


def test_checksum_changes_with_content(tmp_path: Path) -> None:
    """The checksum is content derived so edited migrations are detected."""
    first = _migration(tmp_path, "a.sql", "select 1;")
    second = _migration(tmp_path, "b.sql", "select 2;")
    assert first.checksum != second.checksum
    assert len(first.checksum) == 64


def test_apply_migrations_records_and_executes_each_file(tmp_path: Path) -> None:
    """Pending migrations run once and are recorded in ``schema_migrations``."""
    engine = _FakeEngine()
    migrations = [
        _migration(tmp_path, "001_a.sql", "create table a (id int);"),
        _migration(tmp_path, "002_b.sql", "create table b (id int);"),
    ]

    result = migrate_module.apply_migrations(engine, migrations)

    assert result.applied == ("001_a.sql", "002_b.sql")
    assert result.skipped == ()
    assert "create table a (id int);" in engine.statements
    assert "create table b (id int);" in engine.statements
    assert engine.applied_rows[0][0] == "001_a.sql"


def test_apply_migrations_is_idempotent(tmp_path: Path) -> None:
    """Re-running the runner does not re-apply an existing migration."""
    engine = _FakeEngine()
    migrations = [_migration(tmp_path, "001_a.sql", "create table a (id int);")]

    first = migrate_module.apply_migrations(engine, migrations)
    statements_after_first = len(engine.statements)
    second = migrate_module.apply_migrations(engine, migrations)

    assert first.applied == ("001_a.sql",)
    assert second.applied == ()
    assert second.skipped == ("001_a.sql",)
    assert len(engine.statements) == statements_after_first


def test_dry_run_does_not_execute_sql(tmp_path: Path) -> None:
    """``--dry-run`` reports pending work without touching the database."""
    engine = _FakeEngine()
    migrations = [_migration(tmp_path, "001_a.sql", "create table a (id int);")]

    result = migrate_module.apply_migrations(engine, migrations, dry_run=True)

    assert result.applied == ("001_a.sql",)
    assert engine.statements == []
    assert engine.applied_rows == []


def test_supabase_shim_is_skipped_on_a_real_supabase_project(tmp_path: Path) -> None:
    """A real Supabase project already provides ``auth.users``."""
    engine = _FakeEngine(is_supabase=True)
    migrations = [_migration(tmp_path, "001_a.sql", "create table a (id int);")]

    result = migrate_module.apply_migrations(engine, migrations)

    assert result.shim_installed is False
    assert not any("create schema if not exists auth" in stmt for stmt in engine.statements)


def test_supabase_shim_is_installed_on_plain_postgres(tmp_path: Path) -> None:
    """Plain PostgreSQL receives the compatibility shim before the first migration."""
    engine = _FakeEngine(is_supabase=False)
    migrations = [_migration(tmp_path, "001_a.sql", "create table a (id int);")]

    result = migrate_module.apply_migrations(engine, migrations)

    assert result.shim_installed is True
    shim_statements = [s for s in engine.statements if "create schema if not exists auth" in s]
    assert shim_statements


def test_shim_provides_the_helpers_referenced_by_the_migrations() -> None:
    """The shim must define everything the Supabase-flavoured SQL relies on."""
    shim = migrate_module._SUPABASE_SHIM_SQL
    assert "create table if not exists auth.users" in shim
    assert "create or replace function auth.uid()" in shim
    assert "create or replace function auth.jwt()" in shim
    for role in ("anon", "authenticated", "service_role"):
        assert f"rolname = '{role}'" in shim


def test_repository_migrations_are_discoverable() -> None:
    """Every shipped migration file is visible to the runner."""
    found = migrate_module.discover_migrations(DEFAULT_MIGRATIONS_DIR)
    assert found, "supabase/migrations must contain SQL files"
    assert all(m.filename.endswith(".sql") for m in found)
    assert all(m.sql.strip() for m in found)


def test_cli_status_does_not_apply_migrations(monkeypatch: pytest.MonkeyPatch) -> None:
    """``--status`` only reports, it never executes migration SQL."""
    engine = _FakeEngine()
    monkeypatch.setattr(migrate_module, "create_db_engine", lambda *a, **k: engine)

    exit_code = migrate_module.main(["--status", "--migrations-dir", str(DEFAULT_MIGRATIONS_DIR)])

    assert exit_code == 0
    assert engine.statements == []
    assert engine.applied_rows == []
    assert engine.bookkeeping == 1


def test_cli_reports_missing_migration_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A missing directory is a hard error rather than a silent no-op."""
    monkeypatch.setattr(migrate_module, "create_db_engine", lambda *a, **k: _FakeEngine())
    exit_code = migrate_module.main(["--migrations-dir", str(tmp_path / "nope")])
    assert exit_code == 1


def test_module_is_importable_as_a_script() -> None:
    """The runner is usable both as a module and as a console entrypoint."""
    assert isinstance(migrate_module, ModuleType)
    assert callable(migrate_module.main)
