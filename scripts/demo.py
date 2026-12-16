"""One-command demo runner for OrderDesk.

``python -m scripts.demo up`` prepares a deterministic demo environment, seeds
the dataset, starts the API and the dashboard, waits until both answer, and
prints the URLs and credentials a presenter needs.

Everything runs locally with zero external services: SQLite for the database,
the deterministic AI interpreter, and the offline WhatsApp mock. Add
``--bridge`` to use the zero-cost WhatsApp Web bridge instead of the mock.

Commands
--------
    python -m scripts.demo up          # start the demo stack
    python -m scripts.demo down        # stop the demo stack
    python -m scripts.demo status      # report the health of the demo stack
    python -m scripts.demo seed        # (re)seed the demo dataset only
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = REPO_ROOT / "frontend"
STATE_DIR = REPO_ROOT / ".demo"
PID_FILE = STATE_DIR / "processes.json"
LOG_DIR = STATE_DIR / "logs"

DEMO_EMAIL = "owner@orderdesk.demo"
DEMO_PASSWORD = "demo123"

DEFAULT_API_PORT = 8000
DEFAULT_FRONTEND_PORT = 3000


@dataclass(frozen=True, slots=True)
class DemoSettings:
    """Ports and database used by the local demo stack."""

    api_port: int = DEFAULT_API_PORT
    frontend_port: int = DEFAULT_FRONTEND_PORT
    database_path: str = "orderdesk_demo.db"
    use_bridge: bool = False


def demo_environment(settings: DemoSettings) -> dict[str, str]:
    """Build the environment overrides used by the demo processes."""
    env = dict(os.environ)
    env.update(
        {
            "APP_ENV": "demo",
            "APP_DEBUG": "false",
            "AUTH_MODE": "local_demo",
            "LOCAL_DEMO_PASSWORD": DEMO_PASSWORD,
            "AI_PROVIDER": "mock",
            "STT_PROVIDER": "mock",
            "WHATSAPP_MODE": "web_bridge" if settings.use_bridge else "mock",
            "WHATSAPP_BRIDGE_URL": "http://127.0.0.1:8787",
            "WHATSAPP_BRIDGE_SECRET": env.get("BRIDGE_SECRET", "orderdesk-demo-bridge-secret"),
            "BRIDGE_SECRET": env.get("BRIDGE_SECRET", "orderdesk-demo-bridge-secret"),
            "DATABASE_URL": f"sqlite:///{settings.database_path}",
            "CORS_ORIGINS": (
                f"http://localhost:{settings.frontend_port},"
                f"http://127.0.0.1:{settings.frontend_port}"
            ),
            "NEXT_PUBLIC_API_BASE_URL": f"http://127.0.0.1:{settings.api_port}/api/v1",
            "PYTHONPATH": str(REPO_ROOT),
        }
    )
    return env


def seed_demo_database(settings: DemoSettings) -> None:
    """Create and seed the demo SQLite database."""
    from scripts.seed_demo import seed_demo_data
    from shared.database.schema import create_all_tables
    from shared.database.session import create_db_engine, create_session_factory

    env = demo_environment(settings)
    os.environ.update(env)
    engine = create_db_engine(env["DATABASE_URL"])
    try:
        create_all_tables(engine)
        factory = create_session_factory(engine)
        with factory() as db:
            summary = seed_demo_data(db)
        print(f"Demo data seeded: {summary}")
    finally:
        engine.dispose()


def _wait_for_http(
    url: str,
    *,
    timeout: float = 90.0,
    interval: float = 1.0,
    request_timeout: float = 10.0,
) -> bool:
    """Poll an HTTP URL until it answers or the timeout expires.

    The per-request timeout has to be generous: the first request to a Next.js
    dev server triggers a page compilation that easily takes longer than a few
    seconds, and aborting it would restart the compilation forever.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=request_timeout) as response:  # noqa: S310
                if response.status < 500:
                    return True
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(interval)
    return False


def _spawn(
    name: str,
    command: list[str],
    *,
    env: dict[str, str],
    cwd: Path,
) -> int:
    """Start a background process and remember its PID."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOG_DIR / f"{name}.log"
    log_file = log_path.open("w", encoding="utf-8")
    creation_flags = 0
    if os.name == "nt":  # pragma: no cover - Windows specific
        creation_flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    process = subprocess.Popen(  # noqa: S603
        command,
        cwd=str(cwd),
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        creationflags=creation_flags,
    )
    return process.pid


def _read_state() -> dict[str, int]:
    """Read the recorded demo process IDs."""
    if not PID_FILE.exists():
        return {}
    try:
        data = json.loads(PID_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return {str(key): int(value) for key, value in data.items()}


def _write_state(processes: dict[str, int]) -> None:
    """Persist the demo process IDs."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(json.dumps(processes, indent=2), encoding="utf-8")


def _process_alive(pid: int) -> bool:
    """Whether the process with the given PID is still running."""
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, PermissionError):
        return False
    except OSError:
        return False
    return True


def start_demo(settings: DemoSettings, *, with_frontend: bool = True) -> int:
    """Seed the database and start the API and dashboard."""
    env = demo_environment(settings)
    os.environ.update(env)

    print("Preparing the demo database…")
    seed_demo_database(settings)

    processes = _read_state()
    for name, pid in list(processes.items()):
        if _process_alive(pid):
            print(f"  stopping previous {name} (pid {pid})")
            _terminate(pid)

    processes = {}
    print("Starting the OrderDesk API…")
    processes["api"] = _spawn(
        "api",
        [
            sys.executable,
            "-m",
            "uvicorn",
            "apps.api.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(settings.api_port),
        ],
        env=env,
        cwd=REPO_ROOT,
    )

    if with_frontend:
        npm = shutil.which("npm")
        if npm is None:
            print("  npm was not found — skipping the dashboard (API only).")
        elif not (FRONTEND_DIR / "node_modules").exists():
            print("  frontend/node_modules is missing — run 'npm install' in frontend/.")
        else:
            print("Starting the dashboard…")
            processes["frontend"] = _spawn(
                "frontend",
                [npm, "run", "dev"],
                env=env,
                cwd=FRONTEND_DIR,
            )

    _write_state(processes)

    api_url = f"http://127.0.0.1:{settings.api_port}/health/ready"
    print("Waiting for the API…")
    if not _wait_for_http(api_url, request_timeout=15):
        print(f"The API did not become ready. See {LOG_DIR / 'api.log'}", file=sys.stderr)
        return 1

    frontend_url = f"http://127.0.0.1:{settings.frontend_port}"
    if "frontend" in processes:
        print("Waiting for the dashboard…")
        if not _wait_for_http(frontend_url, timeout=300, request_timeout=60):
            print(f"The dashboard did not answer. See {LOG_DIR / 'frontend.log'}", file=sys.stderr)
            return 1

    print("")
    print("  OrderDesk demo is running")
    print("  ---------------------------")
    print(f"  Dashboard : {frontend_url}")
    print(f"  API       : http://127.0.0.1:{settings.api_port}/api/v1")
    print(f"  Health    : {api_url}")
    print(f"  Login     : {DEMO_EMAIL} / {DEMO_PASSWORD}")
    if settings.use_bridge:
        print("  WhatsApp  : bridge mode — open http://127.0.0.1:8787/qr to pair a phone")
    else:
        print("  WhatsApp  : mock mode — use the dashboard's simulated conversation panel")
    print("")
    print("  Stop the demo with: python -m scripts.demo down")
    print("")
    return 0


def _terminate(pid: int) -> None:
    """Stop a process, escalating to a kill when it ignores the signal."""
    try:
        os.kill(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError, OSError):
        return
    for _ in range(20):
        if not _process_alive(pid):
            return
        time.sleep(0.25)
    kill_signal = getattr(signal, "SIGKILL", signal.SIGTERM)
    try:
        os.kill(pid, kill_signal)
    except (ProcessLookupError, PermissionError, OSError):
        return


def stop_demo() -> int:
    """Stop every process started by the demo runner."""
    processes = _read_state()
    if not processes:
        print("No demo processes are recorded.")
        return 0
    for name, pid in processes.items():
        if _process_alive(pid):
            print(f"  stopping {name} (pid {pid})")
            _terminate(pid)
        else:
            print(f"  {name} was already stopped")
    PID_FILE.unlink(missing_ok=True)
    print("Demo stopped.")
    return 0


def demo_status(settings: DemoSettings) -> int:
    """Report the health of the demo stack."""
    checks = {
        "API": f"http://127.0.0.1:{settings.api_port}/health/ready",
        "Dashboard": f"http://127.0.0.1:{settings.frontend_port}/",
        "WhatsApp bridge": "http://127.0.0.1:8787/health",
    }
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    healthy = True
    for label, url in checks.items():
        try:
            with opener.open(url, timeout=3) as response:
                state = "ok" if response.status < 400 else f"HTTP {response.status}"
                if response.status >= 400:
                    healthy = False
        except urllib.error.HTTPError as exc:
            state = f"HTTP {exc.code}"
            healthy = False
        except (urllib.error.URLError, OSError):
            state = "not reachable"
            healthy = False
        print(f"  {label:<18} {state}  ({url})")
    return 0 if healthy else 1


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint of the demo runner."""
    parser = argparse.ArgumentParser(description="Run the OrderDesk demo locally.")
    parser.add_argument(
        "command",
        choices=("up", "down", "status", "seed"),
        help="Demo lifecycle command.",
    )
    parser.add_argument("--api-port", type=int, default=DEFAULT_API_PORT)
    parser.add_argument("--frontend-port", type=int, default=DEFAULT_FRONTEND_PORT)
    parser.add_argument(
        "--database",
        default="orderdesk_demo.db",
        help="SQLite file used for the demo data.",
    )
    parser.add_argument(
        "--bridge",
        action="store_true",
        help="Use the WhatsApp Web bridge instead of the offline mock.",
    )
    parser.add_argument(
        "--no-frontend",
        action="store_true",
        help="Start only the API (useful for headless environments).",
    )
    args = parser.parse_args(argv)

    settings = DemoSettings(
        api_port=args.api_port,
        frontend_port=args.frontend_port,
        database_path=args.database,
        use_bridge=args.bridge,
    )

    if args.command == "up":
        return start_demo(settings, with_frontend=not args.no_frontend)
    if args.command == "down":
        return stop_demo()
    if args.command == "status":
        return demo_status(settings)
    seed_demo_database(settings)
    return 0


if __name__ == "__main__":
    sys.exit(main())
