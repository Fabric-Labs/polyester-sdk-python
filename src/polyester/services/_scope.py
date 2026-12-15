from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, cast

from polyester.codecs.public_id import PUBLIC_ID_PREFIXES, format_public_id
from polyester.codecs.pure_bridge import call, pure
from polyester.codecs.refusal_codes import handler_refusal
from polyester.codecs.scalars import REST_ACCOUNT_ID_PREFIX, parse_account_id
from polyester.errors import PolyesterValidationError

# The account a call acts on:
#
# - ``None`` (unset) or ``"active"``: the client's ``default_sub_account_id``,
#   or the main account when none is configured;
# - ``"main"``: always the main account, whatever the default is;
# - any other string: that sub-account's public ID as REST and the app show
#   it, ``acc_`` and base58;
# - a dict naming the sub-account under ``"subaccountId"`` or
#   ``"sub_account_id"``, as an ``acc_`` public ID string or the numeric ID. A
#   dict with both must name one sub-account under them (compared as decoded
#   IDs); a key set to ``None`` is no key.
#
# Only ``None`` means no sub-account. A supplied ID that is not one, ``""`` or
# whitespace included, raises ``PolyesterValidationError``: it is never read as
# the main account or the default. Pass ``account`` or ``sub_account_id``, not
# both.
AccountScope = (
    Literal["main", "active"] | str | dict[str, str] | dict[str, int] | dict[str, str | int]
)


def _public_id(value: str | int, label: str) -> str:
    """A supplied account or sub-account ID as its public ID (``acc_`` and
    base58), or refused.

    An ``int`` is the numeric ID, returned as its public ID. A string must be
    the account's public ID, as :func:`parse_account_id` reads it, and is
    returned as given; a bare base58 ID, ``""`` and whitespace are refused. An
    ID that decodes to 0, which the wire reads as unset (the main account), is
    refused, as is ``bool``.
    """
    if isinstance(value, bool):
        raise PolyesterValidationError(
            f"{label} must be a public ID string ({REST_ACCOUNT_ID_PREFIX} and base58) "
            "or an integer ID"
        )
    if isinstance(value, int):
        if value == 0:
            raise PolyesterValidationError(f"{label} must be a non-zero ID, not 0")
        try:
            return format_public_id("account", value)
        except PolyesterValidationError as exc:
            raise PolyesterValidationError(f"{label} must be a uint64") from exc
    parse_account_id(value, label)
    return value


def _held_public_id(value: str | int, label: str) -> str | int:
    """A supplied sub-account ID as :func:`_public_id` reads it, except that a
    string and an ``int`` 0 are returned as given, for :func:`read_held_id` to
    read and refuse where the server does."""
    if isinstance(value, str):
        return value
    if isinstance(value, int) and not isinstance(value, bool) and value == 0:
        return value
    return _public_id(value, label)


def _id_fault(value: object) -> Literal["zero", "malformed", "unsendable"]:
    """Why :func:`parse_account_id` refused ``value``: it decodes to 0
    (``0``, or ``acc_`` and base58 zero digits, ``"acc_1"``), which the wire
    reads as unset; it is a string that is no public ID; or it can't be sent
    at all (another type, or an ``int`` outside uint64)."""
    if isinstance(value, str):
        if not value.startswith(REST_ACCOUNT_ID_PREFIX):
            return "malformed"
        digits = value.removeprefix(REST_ACCOUNT_ID_PREFIX)
        return "zero" if digits and not digits.strip("1") else "malformed"
    if isinstance(value, int) and not isinstance(value, bool) and value == 0:
        return "zero"
    return "unsendable"


def read_held_id(
    value: str | int, label: str
) -> tuple[int, PolyesterValidationError | None, Literal["zero", "malformed", "unsendable"] | None]:
    """``value`` read as a public ID: the ID and no refusal, or 0, the refusal
    and its fault (see :func:`_id_fault`), for the caller to rank where the
    server meets the mistake."""
    try:
        return parse_account_id(value, label), None, None
    except PolyesterValidationError as exc:
        return 0, exc, _id_fault(value)


def default_sub_account_scope(value: str | int | None) -> str | None:
    """Check a client's ``default_sub_account_id`` and return it as a string.

    ``None`` means no default. A string must be a sub-account's public ID,
    ``acc_`` and base58, and is kept as given; an ``int`` is the numeric ID,
    as its public ID. A bare base58 ID, ``""``,
    whitespace, an ID that decodes to 0 (the main account on the wire) and
    any other type, ``bool`` included, are refused, so a default that is not
    an ID can't silently address the main account.
    """
    if value is None:
        return None
    if isinstance(value, str) or (isinstance(value, int) and not isinstance(value, bool)):
        return _public_id(value, "default_sub_account_id")
    raise PolyesterValidationError(
        "default_sub_account_id must be a sub-account ID as a str or int, "
        f"not {type(value).__name__}"
    )


def scoped_sub_account_id(
    *,
    account: AccountScope | None = None,
    sub_account_id: str | int | None = None,
    default: str | None = None,
) -> str | None:
    """Resolve the sub-account of a call from ``account`` (see ``AccountScope``)
    or the legacy ``sub_account_id``. ``None`` means the main account; the
    default applies only when both are unset or ``account`` is ``"active"``."""
    resolved = resolve_sub_account_from_scope(
        account=account,
        sub_account_id=sub_account_id,
        default=default,
    )
    # _public_id, the default reader, returns the public ID string.
    return cast("str | None", resolved)


# The refusal of an account dict whose two keys name different sub-accounts.
DICT_ALIAS_CONFLICT = (
    "account subaccountId and sub_account_id name different sub-accounts; pass one"
)


def _alias_key(value: object) -> object:
    """What a dict key names, for comparing its two aliases: the decoded ID,
    so a public ID string and its numeric ID agree, or the value itself when
    it is no ID."""
    if isinstance(value, (str, int)) and not isinstance(value, bool):
        try:
            return (
                "id",
                call(pure._parse_id, value, "sub_account_id", PUBLIC_ID_PREFIXES["account"]),
            )
        except PolyesterValidationError:
            pass
    return ("value", type(value).__name__, value)


def account_dict_selector(account: dict[str, Any]) -> tuple[object, bool]:
    """The sub-account an account dict names, and whether its two keys,
    ``"subaccountId"`` and ``"sub_account_id"``, name different ones. A key
    set to ``None`` is no key; with both set to the same sub-account, the
    ``"subaccountId"`` value is the one read."""
    camel = account.get("subaccountId")
    snake = account.get("sub_account_id")
    if camel is None:
        return snake, False
    if snake is None:
        return camel, False
    return camel, _alias_key(camel) != _alias_key(snake)


def resolve_sub_account_from_scope(
    *,
    account: AccountScope | None = None,
    sub_account_id: str | int | None = None,
    default: str | None = None,
    read_id: Callable[[str | int, str], str | int] = _public_id,
) -> str | int | None:
    if sub_account_id is not None and account is not None:
        raise PolyesterValidationError("Pass account or sub_account_id, not both")
    if sub_account_id is not None:
        return read_id(sub_account_id, "sub_account_id")
    if account is None or account == "active":
        return default
    if account == "main":
        return None
    if isinstance(account, dict):
        scoped, conflict = account_dict_selector(account)
        if conflict:
            raise PolyesterValidationError(DICT_ALIAS_CONFLICT)
        if scoped is None:
            raise PolyesterValidationError("account dict requires subaccountId or sub_account_id")
        if not isinstance(scoped, (str, int)):
            raise PolyesterValidationError(
                "account subaccountId must be a public ID string or an integer ID"
            )
        return read_id(scoped, "sub_account_id")
    if isinstance(account, str):
        return read_id(account, "sub_account_id")
    raise PolyesterValidationError("account must be 'main', 'active', a subaccount id, or a dict")


def resolve_account_id(value: str | int | None, default: str | int | None) -> str:
    """Resolve the public account ID (``acc_`` and base58) from ``value``,
    or, when it is ``None``, from ``default``.

    A supplied ID is used or refused, never replaced by the default: a bare
    base58 ID, ``""``, whitespace and an ID that decodes to 0, such as
    ``"acc_1"``, are refused (0 would name the channel of account 0).
    """
    candidate = value if value is not None else default
    if candidate is None:
        raise PolyesterValidationError(
            "account_id is required; set POLYESTER_ACCOUNT_ID or pass account_id explicitly"
        )
    return _public_id(candidate, "account_id")


def lifecycle_account_fields(msg: Any) -> dict[str, str]:
    fields: dict[str, str] = {}
    smart_account_address = str(getattr(msg, "smart_account_address", "") or "")
    if smart_account_address:
        fields["smart_account_address"] = smart_account_address
    return fields


class ScopedSubAccountMixin:
    """Shared ``account`` / ``sub_account_id`` resolution for trading services."""

    _default_sub_account_id: str | None

    def _resolve_sub_account_id(
        self,
        sub_account_id: str | int | None = None,
        *,
        account: AccountScope | None = None,
    ) -> str | None:
        return scoped_sub_account_id(
            account=account,
            sub_account_id=sub_account_id,
            default=self._default_sub_account_id,
        )

    def _held_sub_account_id(
        self,
        sub_account_id: str | int | None = None,
        *,
        account: AccountScope | None = None,
    ) -> tuple[str | None, PolyesterValidationError | None]:
        """The call's sub-account, or ``None`` and its refusal, held to be
        raised after the request's own refusals (see
        :func:`~polyester.codecs.refusal_codes.validation_order`): the server
        authorises a sub-account in its handler, after request validation."""
        try:
            return self._resolve_sub_account_id(sub_account_id, account=account), None
        except PolyesterValidationError as exc:
            return None, exc

    def _handler_sub_account(
        self,
        sub_account_id: str | int | None,
        *,
        account: AccountScope | None,
        malformed_code: str,
    ) -> tuple[int, PolyesterValidationError | None, PolyesterValidationError | None]:
        """The call's sub-account for a withdraw or internal transfer, whose
        server decodes it in its handler, after request validation: its wire
        ID (0 for none), the refusal of a selection that names no ID (both
        ``account`` and ``sub_account_id``, say), which can't be sent, and the
        refusal of the ID itself, a handler check. An ID that is no public ID
        carries ``malformed_code``, as the server answers it; one that decodes
        to 0, which the wire can't tell from no sub-account, carries no code.
        """
        try:
            value = resolve_sub_account_from_scope(
                account=account,
                sub_account_id=sub_account_id,
                default=self._default_sub_account_id,
                read_id=_held_public_id,
            )
        except PolyesterValidationError as exc:
            return 0, exc, None
        if value is None:
            return 0, None, None
        parsed, refusal, fault = read_held_id(value, "sub_account_id")
        if refusal is None:
            return parsed, None, None
        if fault == "unsendable":
            return 0, refusal, None
        return 0, None, handler_refusal(refusal, malformed_code if fault == "malformed" else None)
