"""PostgreSQL migration runner for OrderDesk.

The canonical schema lives in ``supabase/migrations/*.sql``. Supabase's hosted
platform applies those files with its own CLI; this runner makes the very same
files usable on a plain PostgreSQL server (for example the free-tier Postgres
container shipped in ``docker-compose.yml``).

Responsibilities
----------------
1. Create the ``public.schema_migrations`` bookkeeping table.
2. Install a small **Supabase compatibility shim** when the target database is
   not a real Supabase project (missing ``auth.users``). The shim provides the
   ``auth`` schema, ``auth.uid()``, ``auth.jwt()`` and the ``anon`` /
   ``authenticated`` / ``service_role`` roles referenced by the migrations.
3. Apply every pending migration file in lexicographic order, each inside its
   own transaction, recording the file name and a checksum.

Usage
-----
    uv run python -m scripts.migrate            # apply pending migrations
    uv run python -m scripts.migrate --status   # show applied/pending files
    uv run python -m scripts.migrate --dry-run  # list pending files only
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from shared.database.session import create_db_engine

DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "supabase" / "migrations"

# Compatibility shim installed on plain PostgreSQL so the Supabase-flavoured
# migrations run unchanged. It is idempotent and never touches a real
# Supabase project (detected through the presence of ``auth.users``).
_SUPABASE_SHIM_SQL = """
create schema if not exists auth;

create table if not exists auth.users (
  id uuid primary key default gen_random_uuid(),
  email text unique,
  raw_user_meta_data jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'anon') then
    create role anon nologin;
  end if;
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then
    create role authenticated nologin;
  end if;
  if not exists (select 1 from pg_roles where rolname = 'service_role') then
    create role service_role nologin bypassrls;
  end if;
end
$$;

grant usage on schema auth to anon, authenticated, service_role;

create or replace function auth.uid()
returns uuid
language sql
stable
as $$
  select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid
$$;

create or replace function auth.jwt()
returns jsonb
language sql
stable
as $$
  select coalesce(nullif(current_setting('request.jwt.claims', true), '')::jsonb, '{}'::jsonb)
$$;

grant execute on function auth.uid() to anon, authenticated, service_role;
grant execute on function auth.jwt() to anon, authenticated, service_role;
"""

_BOOKKEEPING_SQL = """
create table if not exists public.schema_migrations (
  id serial primary key,
  filename text not null unique,
  checksum text not null,
  applied_at timestamptz not null default now()
);
"""


@dataclass(frozen=True, slots=True)
class MigrationFile:
    """A single migration file on disk."""

    path: Path
    sql: str

    @property
    def filename(self) -> str:
        """Return the file name used as the migration identifier."""
        return self.path.name

    @property
    def checksum(self) -> str:
        """Return the SHA-256 checksum of the migration body."""
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class MigrationResult:
    """Summary of a migration run."""

    applied: tuple[str, ...]
    skipped: tuple[str, ...]
    shim_installed: bool

    @property
    def applied_count(self) -> int:
        """Number of migrations applied during this run."""
        return len(self.applied)


def discover_migrations(directory: Path) -> list[MigrationFile]:
    """Return all ``*.sql`` migrations sorted by file name."""
    if not directory.exists():
        return []
    files = [
        MigrationFile(path=path, sql=path.read_text(encoding="utf-8"))
        for path in sorted(directory.glob("*.sql"))
    ]
    return files


def is_supabase_project(engine: Engine) -> bool:
    """Whether the target database already provides the Supabase ``auth`` schema."""
    query = text(
        "select exists (select 1 from pg_tables "
        "where schemaname = 'auth' and tablename = 'users')"
    )
    with engine.connect() as conn:
        return bool(conn.execute(query).scalar())


def ensure_bookkeeping(engine: Engine) -> None:
    """Create the ``schema_migrations`` table when missing."""
    with engine.begin() as conn:
        conn.execute(text(_BOOKKEEPING_SQL))


def applied_migrations(engine: Engine) -> dict[str, str]:
    """Return a mapping of already applied file names to their checksums."""
    with engine.connect() as conn:
        rows = conn.execute(text("select filename, checksum from public.schema_migrations")).all()
    return {str(row[0]): str(row[1]) for row in rows}


def install_supabase_shim(engine: Engine) -> bool:
    """Install the Supabase compatibility shim on plain PostgreSQL.

    Returns ``True`` when the shim was installed, ``False`` when the target is
    already a Supabase project (or the shim could not be installed, which is
    logged by the caller).
    """
    if is_supabase_project(engine):
        return False
    with engine.begin() as conn:
        conn.execute(text(_SUPABASE_SHIM_SQL))
    return True


def apply_migrations(
    engine: Engine,
    migrations: list[MigrationFile],
    *,
    dry_run: bool = False,
) -> MigrationResult:
    """Apply every migration that has not been applied yet."""
    ensure_bookkeeping(engine)
    done = applied_migrations(engine)
    shim_installed = False

    applied: list[str] = []
    skipped: list[str] = []

    for migration in migrations:
        recorded = done.get(migration.filename)
        if recorded is not None:
            if recorded != migration.checksum:
                print(
                    f"  ! {migration.filename} changed after it was applied "
                    f"(recorded {recorded[:8]}, current {migration.checksum[:8]})",
                    file=sys.stderr,
                )
            skipped.append(migration.filename)
            continue

        if dry_run:
            applied.append(migration.filename)
            continue

        if not shim_installed:
            shim_installed = install_supabase_shim(engine)

        with engine.begin() as conn:
            conn.exec_driver_sql(migration.sql)
            conn.execute(
                text(
                    "insert into public.schema_migrations (filename, checksum) "
                    "values (:filename, :checksum)"
                ),
                {"filename": migration.filename, "checksum": migration.checksum},
            )
        applied.append(migration.filename)

    return MigrationResult(
        applied=tuple(applied),
        skipped=tuple(skipped),
        shim_installed=shim_installed,
    )


def print_status(engine: Engine, migrations: list[MigrationFile]) -> None:
    """Print applied and pending migrations."""
    ensure_bookkeeping(engine)
    done = applied_migrations(engine)
    print(f"Migrations directory: {len(migrations)} file(s)")
    for migration in migrations:
        state = "applied" if migration.filename in done else "pending"
        marker = "x" if state == "applied" else " "
        print(f"  [{marker}] {migration.filename} ({state})")
    unknown = sorted(set(done) - {m.filename for m in migrations})
    for filename in unknown:
        print(f"  [?] {filename} (applied but missing from disk)")


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for the migration runner."""
    parser = argparse.ArgumentParser(description="Apply OrderDesk PostgreSQL migrations.")
    parser.add_argument(
        "--migrations-dir",
        default=str(DEFAULT_MIGRATIONS_DIR),
        help="Directory containing the *.sql migration files.",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Show applied and pending migrations without applying anything.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List the migrations that would be applied without applying them.",
    )
    args = parser.parse_args(argv)

    directory = Path(args.migrations_dir).resolve()
    migrations = discover_migrations(directory)
    if not migrations:
        print(f"No migration files found in {directory}", file=sys.stderr)
        return 1

    engine = create_db_engine()
    try:
        if args.status:
            print_status(engine, migrations)
            return 0

        result = apply_migrations(engine, migrations, dry_run=args.dry_run)
    except SQLAlchemyError as exc:
        print(f"Migration failed: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()

    prefix = "Would apply" if args.dry_run else "Applied"
    print(f"{prefix} {result.applied_count} migration(s):")
    for filename in result.applied:
        print(f"  + {filename}")
    if result.skipped:
        print(f"Skipped {len(result.skipped)} already-applied migration(s).")
    if result.shim_installed:
        print("Installed the Supabase compatibility shim on this PostgreSQL server.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
