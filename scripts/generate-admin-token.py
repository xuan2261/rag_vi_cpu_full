"""Generate a strong HVHQ_ADMIN_TOKEN for production deployments.

Usage:
    python scripts/generate-admin-token.py            # 48-byte URL-safe (default)
    python scripts/generate-admin-token.py --bytes 64 # custom entropy
    python scripts/generate-admin-token.py --rotate   # also print rotation note

Why a script and not a manual `secrets.token_urlsafe(48)` snippet:
- Centralises the entropy floor (48 bytes -> 64 chars URL-safe, well above
  the auth.py minimum length check).
- Prints the .env line operators paste, so HVHQ_ADMIN_TOKEN never lives in
  shell history.
- Reminds operators to rotate after staff changes.

Output goes to stdout only; the script never writes a file. Operators paste
into their .env or process-manager secret store.
"""
from __future__ import annotations

import argparse
import secrets
import sys


_DEFAULT_BYTES = 48
_MIN_BYTES = 32


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--bytes",
        type=int,
        default=_DEFAULT_BYTES,
        help=f"Entropy bytes (default {_DEFAULT_BYTES}, minimum {_MIN_BYTES}).",
    )
    parser.add_argument(
        "--rotate",
        action="store_true",
        help="Print rotation note alongside the token.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.bytes < _MIN_BYTES:
        print(
            f"refusing entropy below {_MIN_BYTES} bytes (got {args.bytes})",
            file=sys.stderr,
        )
        return 2

    token = secrets.token_urlsafe(args.bytes)
    print(f"HVHQ_ADMIN_TOKEN={token}")
    print(f"# bytes={args.bytes}  chars={len(token)}", file=sys.stderr)
    if args.rotate:
        print(
            "# Rotation note: replace the token in .env, restart all workers, "
            "and revoke any cached client copies (curl scripts, browser "
            "extensions, ops dashboards).",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
