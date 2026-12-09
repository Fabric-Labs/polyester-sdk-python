#!/usr/bin/env python3
"""Check that an installed polyester-sdk imports and builds a client, offline.

Run it with the interpreter of a clean environment that installed the
package from the index, isolated (``-I``) so that neither this checkout nor
``PYTHONPATH`` can stand in for the installed package::

    python -I scripts/check_installed_package.py --version 0.35.0.dev20261209120000

It imports ``polyester``, checks that it is the version asked for and that it
was not loaded from this checkout, and builds the synchronous and the async
client with a throwaway API key and without loading the catalogs, so nothing
is sent. It exits non-zero on the first failure.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

CHECKOUT = Path(__file__).resolve().parent.parent


def check(version: str | None) -> list[str]:
    import polyester
    from polyester.auth import generate_ed25519_keypair

    location = Path(polyester.__file__).resolve()
    if location.is_relative_to(CHECKOUT):
        raise SystemExit(f"polyester was imported from the checkout ({location}), not an install")
    if version is not None and polyester.__version__ != version:
        raise SystemExit(f"installed polyester {polyester.__version__}, expected {version}")

    _, secret = generate_ed25519_keypair()
    key = {"api_key_id": "ak_install_check", "api_private_key": secret}
    with polyester.Polyester(**key, hydrate_catalogs=False):
        pass

    async def build_async() -> str:
        async with polyester.AsyncPolyester(**key, hydrate_catalogs=False) as client:
            return client.api_url

    api_url = asyncio.run(build_async())
    return [
        f"polyester {polyester.__version__} from {location.parent}",
        f"Polyester and AsyncPolyester built for {api_url}, nothing sent",
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", help="the version the install must report")
    args = parser.parse_args(argv)
    for line in check(args.version):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
