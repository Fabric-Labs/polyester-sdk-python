"""Remove credentials from URLs the SDK prints, sends or puts in errors."""

from __future__ import annotations

import base64
import contextlib
import dataclasses
import inspect
import os
import threading
from collections import Counter
from collections.abc import Callable, Iterable
from urllib.parse import unquote, urlsplit, urlunsplit

import msgspec

INVALID_URL = "[REDACTED INVALID URL]"


def url_without_userinfo(url: str) -> str:
    """Return ``url`` without its userinfo (user name and password).

    A URL that does not parse, or has an ``@`` but no authority (such as
    ``https:user:password@host``), becomes ``[REDACTED INVALID URL]``, since
    its userinfo cannot be told apart from the rest of it.
    """
    try:
        parts = urlsplit(url)
    except ValueError:
        return INVALID_URL
    if "@" not in parts.netloc:
        return INVALID_URL if not parts.netloc and "@" in url else url
    host = parts.netloc.rpartition("@")[2]
    return urlunsplit((parts.scheme, host, parts.path, parts.query, parts.fragment))


def userinfo_authorization(url: str) -> str | None:
    """The ``Authorization: Basic`` value of ``url``'s userinfo, or ``None``.

    pyqwest neither turns a URL's userinfo into Basic auth nor keeps it out
    of its errors, which print the URL they requested. So the SDK requests
    the URL without its userinfo (:func:`url_without_userinfo`) and sends
    this header instead, the user name and password percent-decoded.
    """
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.username is None and parts.password is None:
        return None
    pair = f"{unquote(parts.username or '')}:{unquote(parts.password or '')}"
    return "Basic " + base64.b64encode(pair.encode()).decode("ascii")


def url_for_error(url: str) -> str:
    """Return ``url`` as the SDK may print it: its scheme, host and port only.

    This is the one form in which an endpoint URL (the API, WebSocket, chain
    RPC, bundler or paymaster URL) appears in an error, a ``repr`` or a log
    line. Its userinfo, path, query and fragment are dropped, as any of them
    can carry a credential: hosted RPC providers put their key in the path
    (``/v2/<key>``). A URL that does not parse, or has no authority, becomes
    ``[REDACTED INVALID URL]``.
    """
    try:
        parts = urlsplit(url)
        parts.port  # noqa: B018 - raises ValueError for a port that is not a number
    except ValueError:
        return INVALID_URL
    if not parts.netloc:
        return INVALID_URL
    host = parts.netloc.rpartition("@")[2]
    return urlunsplit((parts.scheme, host, "", "", ""))


# The proxy settings pyqwest (reqwest) reads from the environment.
_PROXY_ENV = ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy")
PROXY_PLACEHOLDER = "[proxy]"
SECRET_PLACEHOLDER = "[REDACTED]"
# A client-held secret shorter than this is too common to replace in text.
_MIN_SECRET_LENGTH = 4
# Each client-held secret with the number of live registrations holding it: a
# secret two clients share stays redacted until both are closed.
_known_secrets: Counter[str] = Counter()
_known_secrets_lock = threading.Lock()


def register(*secrets: str) -> Callable[[], None]:
    """Remember client-held secrets so :func:`redact_text` removes them anywhere.

    Returns a function that forgets them again: each secret stays registered
    while any other registration holds it. Calling it again does nothing.
    """
    held = [secret for secret in secrets if len(secret) >= _MIN_SECRET_LENGTH]
    with _known_secrets_lock:
        _known_secrets.update(held)
    released = False

    def release() -> None:
        nonlocal released
        with _known_secrets_lock:
            if released:
                return
            released = True
            _known_secrets.subtract(held)
            for secret in held:
                if _known_secrets[secret] <= 0:
                    del _known_secrets[secret]

    return release


def url_secrets(url: str) -> list[str]:
    """The userinfo of a URL the client holds, and its password, raw and decoded.

    Registered, they are removed wherever they appear in error text, however
    the URL around them was quoted or mangled.
    """
    netloc = url.partition("://")[2].split("/", 1)[0]
    userinfo, at, _host = netloc.rpartition("@")
    if not at or not userinfo:
        return []
    # The exact userinfo and the password: a user name alone is not secret
    # and too common to replace in text.
    password = userinfo.partition(":")[2]
    return [form for part in (userinfo, password) for form in (part, unquote(part))]


def _secrets_in_effect() -> list[str]:
    """The registered secrets and the userinfo of the proxies the environment sets."""
    with _known_secrets_lock:
        secrets = set(_known_secrets)
    for name in _PROXY_ENV:
        proxy = (os.environ.get(name) or "").strip()
        netloc = proxy.partition("://")[2].split("/", 1)[0]
        userinfo, at, _host = netloc.rpartition("@")
        if at and userinfo:
            password = userinfo.partition(":")[2]
            # Raw and decoded, as url_secrets returns them.
            secrets.update(
                form
                for part in (userinfo, password)
                for form in (part, unquote(part))
                if len(form) >= _MIN_SECRET_LENGTH
            )
    return sorted(secrets, key=len, reverse=True)


# Each endpoint URL the SDK sends requests to, with the number of live
# registrations holding it, as for the secrets above.
_known_endpoints: Counter[str] = Counter()


def register_endpoint(url: str) -> Callable[[], None]:
    """Remember an endpoint URL, so :func:`redact_text` prints any URL at or
    under it with its scheme, host and port only. Returns a function that
    forgets it again, once no other registration holds it."""
    with _known_secrets_lock:
        _known_endpoints[url] += 1
    released = False

    def release() -> None:
        nonlocal released
        with _known_secrets_lock:
            if released:
                return
            released = True
            _known_endpoints[url] -= 1
            if _known_endpoints[url] <= 0:
                del _known_endpoints[url]

    return release


def _endpoint_bases(extra: Iterable[str]) -> list[tuple[str, str, str]]:
    """The scheme, host (with port) and path of each endpoint URL in effect.

    An endpoint with no path still counts: the SDK's own path after it, such
    as a procedure, is not printed either.
    """
    with _known_secrets_lock:
        urls = [*_known_endpoints, *extra]
    bases = []
    for url in urls:
        try:
            parts = urlsplit(url)
        except ValueError:
            continue
        if parts.scheme and parts.netloc:
            host = parts.netloc.rpartition("@")[2]
            bases.append((parts.scheme.lower(), host.lower(), parts.path.rstrip("/")))
    return bases


def _under_endpoint(scheme: str, host: str, path: str, bases: list[tuple[str, str, str]]) -> bool:
    """Whether the URL with this scheme, host and path is at or under an endpoint."""
    for base_scheme, base_host, base_path in bases:
        if scheme.lower() != base_scheme or host.lower() != base_host:
            continue
        if not path.startswith(base_path):
            continue
        # At the endpoint's path or under it, not at a longer name beside it.
        rest = path[len(base_path) :]
        if not rest or not (rest[0].isalnum() or rest[0] in "-._~%!$&'*+,;=:@"):
            return True
        if not base_path:
            return True
    return False


# How deep redaction follows containers and models held by an exception.
_MAX_DEPTH = 6


def redact_text(text: str, endpoints: Iterable[str] = ()) -> str:
    """Return ``text`` with the credentials of every URL in it removed.

    For messages that quote an answer's or a transport's own words, where a
    URL's userinfo or query may hold any character, parentheses and quotes
    included: after each ``://``, up to the next whitespace, everything up to
    the last ``@`` (the userinfo, whatever it holds) and everything from the
    next ``?`` or ``#`` on (the query and fragment) is dropped. The path of a
    URL an answer quotes, such as a problem's type, is kept. A URL at or under
    one of ``endpoints``, or of the endpoint URLs registered with
    :func:`register_endpoint` (the URLs the SDK sends requests to, which a
    transport quotes in its errors), keeps only its scheme, host and port, as
    :func:`url_for_error` prints it: its path can carry a credential. A proxy
    URL from the environment becomes ``[proxy]``, a URL the old parser would
    refuse becomes ``[REDACTED INVALID URL]``, and every client-held secret
    (see :func:`register` and :func:`url_secrets`) and the
    userinfo of the environment's proxies become ``[REDACTED]``.
    """
    for name in _PROXY_ENV:
        proxy = (os.environ.get(name) or "").strip()
        if not proxy:
            continue
        forms = {proxy, proxy.rstrip("/"), url_without_userinfo(proxy)}
        for form in sorted(forms, key=len, reverse=True):
            if form and form != INVALID_URL:
                text = text.replace(form, PROXY_PLACEHOLDER)
    bases = _endpoint_bases(endpoints)
    out: list[str] = []
    position = 0
    while (separator := text.find("://", position)) != -1:
        start = separator + 3
        end = start
        while end < len(text) and not text[end].isspace():
            end += 1
        token = text[start:end]
        scheme = separator
        while scheme > position and (text[scheme - 1].isalnum() or text[scheme - 1] in "+.-"):
            scheme -= 1
        if url_for_error(text[scheme:end]) == INVALID_URL:
            # At least what the URL parser refuses stays refused: a URL that
            # does not parse is dropped whole.
            out.append(text[position:scheme])
            out.append(INVALID_URL)
            position = end
            continue
        # Fail closed: the last "@" anywhere ends a userinfo, even one that
        # holds "?" or "#", or a URL that does not parse.
        at = token.rfind("@")
        if at != -1:
            token = token[at + 1 :]
        cut = min((i for i in (token.find("?"), token.find("#")) if i != -1), default=len(token))
        host_end = min(
            (i for i in (token.find("/"), token.find("?"), token.find("#")) if i != -1),
            default=len(token),
        )
        if _under_endpoint(text[scheme:separator], token[:host_end], token[host_end:cut], bases):
            # An endpoint URL the transport quotes: only its scheme, host and
            # port, as its path can carry a credential.
            cut = host_end
        out.append(text[position:start])
        out.append(token[:cut])
        if cut < len(token):
            # The quote or punctuation that closes a quoted URL stays, as in
            # ``(https://host)`` or ``Post https://host: refused``.
            closing = token[len(token.rstrip("\"'`)]>,;:")) :]
            out.append(closing)
        position = end
    out.append(text[position:])
    # URLs first, so a registered secret inside one can't make it unparsable.
    text = "".join(out)
    for secret in _secrets_in_effect():
        text = text.replace(secret, SECRET_PLACEHOLDER)
    return text


def _redacted(value: object, depth: int = 0, endpoints: Iterable[str] = ()) -> object:
    """``value`` with every string it holds passed through :func:`redact_text`.

    Strings, lists, tuples, dicts, dataclasses and msgspec structs are copied
    redacted; anything else, or anything deeper than ``_MAX_DEPTH``, is kept.
    """
    if isinstance(value, str):
        return redact_text(value, endpoints)
    if depth >= _MAX_DEPTH:
        return value
    if isinstance(value, list):
        return [_redacted(item, depth + 1, endpoints) for item in value]
    if isinstance(value, tuple) and not hasattr(value, "_fields"):
        return tuple(_redacted(item, depth + 1, endpoints) for item in value)
    if isinstance(value, dict):
        return {key: _redacted(item, depth + 1, endpoints) for key, item in value.items()}
    if isinstance(value, msgspec.Struct):
        with contextlib.suppress(Exception):
            return msgspec.structs.replace(
                value,
                **{
                    name: _redacted(getattr(value, name), depth + 1, endpoints)
                    for name in value.__struct_fields__
                },
            )
        return value
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        with contextlib.suppress(Exception):
            return dataclasses.replace(
                value,
                **{
                    field.name: _redacted(getattr(value, field.name), depth + 1, endpoints)
                    for field in dataclasses.fields(value)
                    if field.init
                },
            )
        return value
    return value


def redact_exception_chain(error: BaseException, endpoints: Iterable[str] = ()) -> None:
    """Redact, in place, what every exception in ``error``'s chain prints.

    Each exception keeps its class, its ``__cause__`` and its ``__context__``.
    Its ``args``, its notes, the string fields the exception type defines in
    C (such as ``OSError.strerror`` and ``filename``) and every attribute it
    holds, structured diagnostics included, are redacted, so ``str``,
    ``repr``, ``traceback.format_exception`` and those attributes print no
    credential. A URL at or under one of ``endpoints``, the URLs the failed
    request was sent to, keeps only its scheme, host and port (see
    :func:`redact_text`).
    """
    endpoints = tuple(endpoints)
    seen: set[int] = set()
    pending: list[BaseException | None] = [error]
    while pending:
        current = pending.pop()
        if current is None or id(current) in seen:
            continue
        seen.add(id(current))
        for cls in type(current).__mro__:
            for name, member in vars(cls).items():
                if name.startswith("__") or not (
                    inspect.isgetsetdescriptor(member) or inspect.ismemberdescriptor(member)
                ):
                    continue
                with contextlib.suppress(Exception):
                    value = getattr(current, name)
                    if isinstance(value, str):
                        setattr(current, name, redact_text(value, endpoints))
        with contextlib.suppress(AttributeError, TypeError):
            current.args = tuple(_redacted(arg, 0, endpoints) for arg in current.args)
        notes = getattr(current, "__notes__", None)
        if isinstance(notes, list):
            notes[:] = [_redacted(note, 0, endpoints) for note in notes]
        for name, value in list(getattr(current, "__dict__", {}).items()):
            if isinstance(value, BaseException):
                continue
            redacted = _redacted(value, 0, endpoints)
            if redacted is not value:
                with contextlib.suppress(AttributeError, TypeError):
                    setattr(current, name, redacted)
        pending.extend((current.__cause__, current.__context__))
