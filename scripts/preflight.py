"""CLI that validates the OrderDesk configuration before a deployment starts.

Usage
-----
    uv run python -m scripts.preflight              # validate and exit non-zero on errors
    uv run python -m scripts.preflight --strict     # also fail on warnings
    uv run python -m scripts.preflight --json       # machine-readable output
"""

from __future__ import annotations

import argparse
import json
import sys

from shared.config import get_settings
from shared.preflight import SEVERITY_ERROR, format_issues, validate_config


def main(argv: list[str] | None = None) -> int:
    """Validate the current configuration and report the outcome."""
    parser = argparse.ArgumentParser(description="Validate the OrderDesk deployment configuration.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as failures.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the result as JSON.",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    issues = validate_config(settings)
    errors = [issue for issue in issues if issue.severity == SEVERITY_ERROR]
    warnings = [issue for issue in issues if issue.severity != SEVERITY_ERROR]

    if args.json:
        print(
            json.dumps(
                {
                    "app_env": settings.app_env,
                    "ok": not errors and not (args.strict and warnings),
                    "errors": [
                        {"code": issue.code, "message": issue.message, "hint": issue.hint}
                        for issue in errors
                    ],
                    "warnings": [
                        {"code": issue.code, "message": issue.message, "hint": issue.hint}
                        for issue in warnings
                    ],
                },
                indent=2,
            )
        )
    else:
        if issues:
            print(format_issues(issues))
        else:
            print("Configuration looks good.")
        print(f"Environment: {settings.app_env}")

    if errors:
        return 1
    if args.strict and warnings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
