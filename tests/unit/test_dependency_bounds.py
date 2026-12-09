"""The SDK carries one HTTP stack: pyqwest, which connectrpc already requires.

Every HTTP request the SDK sends, ConnectRPC calls, realtime token requests and
chain JSON-RPC calls alike, goes through pyqwest, so httpx is no runtime
dependency.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[2]


def _runtime_dependencies() -> set[str]:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    return {Requirement(item).name for item in project["dependencies"]}


def test_pyqwest_is_the_one_http_stack() -> None:
    names = _runtime_dependencies()
    assert "pyqwest" in names
    assert "httpx" not in names
