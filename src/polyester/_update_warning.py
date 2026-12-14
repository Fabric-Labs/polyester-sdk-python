"""The once-per-process warning that a newer SDK release is out.

An answer from the API or the realtime server carries ``Polyester-SDK-Latest``
only when this SDK is older than the latest release the environment offers. The
first such answer issues one :class:`~polyester.errors.PolyesterOutdatedSDKWarning`
for the whole process; nothing ever warns again. Reading the header never
changes an answer and never raises.

A client built with ``update_warning=False`` neither warns nor uses up the one
warning, and ``POLYESTER_SDK_NO_UPDATE_WARNING=1`` (or ``true``) turns it off
for the process.
"""

from __future__ import annotations

import os
import threading
import warnings
from typing import Any

from polyester._version import __version__
from polyester.errors import PolyesterOutdatedSDKWarning

LATEST_HEADER = "Polyester-SDK-Latest"
DISABLE_ENV = "POLYESTER_SDK_NO_UPDATE_WARNING"
INSTALL_COMMAND = "pip install -U polyester-sdk"
# A version longer than this, or with anything but printable ASCII, is not one.
_MAX_VERSION_LENGTH = 64

_lock = threading.Lock()
_warned = False


def disabled_by_environment() -> bool:
    return os.environ.get(DISABLE_ENV, "").strip().lower() in ("1", "true")


def _header(headers: Any, name: str) -> Any:
    value = headers.get(name)
    if value is None:
        value = headers.get(name.lower())
    return value


def latest_version(value: Any) -> str | None:
    """The newer version a ``Polyester-SDK-Latest`` value names, or ``None``."""
    if not isinstance(value, str):
        return None
    version = value.strip()
    if not version or len(version) > _MAX_VERSION_LENGTH or version == __version__:
        return None
    if not all("!" <= char <= "~" for char in version):
        return None
    return version


def note_response(headers: Any, *, enabled: bool = True) -> None:
    """Warn once per process when ``headers`` say a newer SDK is out."""
    global _warned
    if _warned or not enabled:
        return
    try:
        latest = latest_version(_header(headers, LATEST_HEADER))
        if latest is None or disabled_by_environment():
            return
        with _lock:
            if _warned:
                return
            _warned = True
        warnings.warn(
            f"polyester-sdk {__version__} is outdated: {latest} is available. "
            f"Update with: {INSTALL_COMMAND}",
            PolyesterOutdatedSDKWarning,
            stacklevel=2,
        )
    except Exception:
        # Reading the header never fails an answer, a warning made an error
        # by the caller's filters included.
        return
