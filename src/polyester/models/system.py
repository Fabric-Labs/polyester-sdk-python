from __future__ import annotations

from datetime import UTC, datetime

import msgspec


class ServerTime(msgspec.Struct, kw_only=True, frozen=True):
    """The API's clock (``system.v1.SystemService/GetTime``) and the window a
    signed request's timestamp must fall in.

    ``server_time_ms`` is the server time in milliseconds since the Unix
    epoch, the clock that checks the ``X-API-TIMESTAMP`` of API-key requests.
    On a ``TIMESTAMP_SKEW`` refusal (:attr:`PolyesterTimestampSkewError.timestamp_window
    <polyester.errors.PolyesterTimestampSkewError.timestamp_window>`) the
    server also names the window it applied: a timestamp is accepted while it
    is at most ``max_future_ms`` ahead of ``server_time_ms`` and at most
    ``recv_window_ms`` behind it, ``server_time_ms`` being the reading the
    timestamp was checked against. Both are ``None`` from
    ``client.get_time()``.
    """

    server_time_ms: int
    recv_window_ms: int | None = None
    max_future_ms: int | None = None

    @property
    def server_time(self) -> datetime:
        """``server_time_ms`` as an aware UTC datetime."""
        return datetime.fromtimestamp(self.server_time_ms / 1000, tz=UTC)


class DeadlineHorizon(msgspec.Struct, kw_only=True, frozen=True):
    """What decided an ``ERROR_CODE_REQUEST_TIMESTAMP_AHEAD`` refusal
    (:attr:`PolyesterApiError.deadline_horizon
    <polyester.errors.PolyesterApiError.deadline_horizon>`).

    The exchange refuses a write whose deadline, its signed timestamp plus its
    receive window plus 1 ms, lies more than ``max_deadline_ahead_ms`` (61001)
    ahead of ``server_time_ms``, the exchange clock reading it would have
    recorded the write at. ``deadline_ms`` is that deadline, in milliseconds
    since the Unix epoch like ``server_time_ms``. ``server_time_ms`` is not
    the clock :meth:`~polyester.AsyncPolyester.get_time` reads: never correct
    a clock with it.
    """

    server_time_ms: int
    deadline_ms: int
    max_deadline_ahead_ms: int


class SdkVersion(msgspec.Struct, kw_only=True, frozen=True):
    """How an environment treats the versions of one official SDK, an entry of
    :attr:`ServerVersion.sdks`.

    ``language`` is the SDK language as the SDK names it in its
    ``Polyester-SDK`` request header, such as ``go``, ``python`` or ``rust``.
    ``minimum`` is the oldest version the environment accepts, and ``latest``
    the version SDK users should be on, both in the version scheme of that
    language. ``minimum`` is empty when every version is accepted, and
    ``latest`` is empty when the environment does not know it. A request from a
    version below ``minimum`` is refused with ``SDK_VERSION_UNSUPPORTED``, and
    an answer to a version below ``latest`` carries ``latest`` in the
    ``Polyester-SDK-Latest`` header. The contract does not define how versions
    order, so this SDK does not compare them.
    """

    language: str = ""
    minimum: str = ""
    latest: str = ""


class ServerVersion(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The build an environment serves (``system.v1.SystemService/GetVersion``).

    ``version`` is ``MAJOR.MINOR.PATCH`` for a release, such as ``0.10.0``. A
    build made after a release, which devnet may run, appends the number of
    source revisions since that release and ``g`` with the first 12 hexadecimal
    digits of its own revision: ``0.10.0-12-g4e21a2f09670``. It is not a
    semantic version: compare :attr:`release` to tell which release a build
    follows. ``commit`` is the full source revision of the build.
    ``environment`` names the environment that answered, such as ``devnet``,
    ``testnet``, ``mainnet`` or ``local``; it is a plain string, so a name this
    SDK does not know yet still reads. ``sdks`` lists the official SDKs the
    environment checks, one :class:`SdkVersion` per language in ascending
    order of ``language``. It is empty when the environment checks none or
    cannot read them at the moment. :meth:`this_sdk` picks this SDK's entry.
    """

    version: str = ""
    commit: str = ""
    environment: str = ""
    sdks: list[SdkVersion] = msgspec.field(default_factory=list)

    @property
    def release(self) -> str:
        """The release a build follows: ``version`` up to its first ``-``."""
        return self.version.split("-", 1)[0]

    def this_sdk(self) -> SdkVersion | None:
        """The entry of :attr:`sdks` for this SDK, the ``python`` language its
        ``Polyester-SDK`` header names, or ``None`` when the list has none."""
        return next((sdk for sdk in self.sdks if sdk.language == "python"), None)


# Status event kind labels.
STATUS_EVENT_KIND_MAINTENANCE = "maintenance"
STATUS_EVENT_KIND_INCIDENT = "incident"

# Status event state labels, as the window stands at the time of the response.
STATUS_EVENT_STATE_SCHEDULED = "scheduled"
STATUS_EVENT_STATE_IN_PROGRESS = "in_progress"
STATUS_EVENT_STATE_COMPLETED = "completed"
STATUS_EVENT_STATE_CANCELLED = "cancelled"

# Incident impact labels; "" for a maintenance and an incident not yet assessed.
STATUS_EVENT_IMPACT_DEGRADED = "degraded"
STATUS_EVENT_IMPACT_PARTIAL_OUTAGE = "partial_outage"
STATUS_EVENT_IMPACT_MAJOR_OUTAGE = "major_outage"

# Affected service labels: "trading", "market_data", "deposits",
# "withdrawals", "transfers", "accounts", "api", "quickswap", "app". A kind,
# state, impact or service newer than this SDK reads as its number, such as
# "10".


class StatusEventUpdate(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One progress note on a status event. Notes are never edited or removed;
    ``id`` is the note's position on its event, from 1."""

    id: int = 0
    message: str = ""
    created_at: datetime | None = None


class StatusEvent(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One scheduled maintenance or incident
    (``system.v1.SystemService/ListStatusEvents``).

    ``id`` is the event's stable public ID (``sev_`` and base58). ``kind``, ``state``,
    ``impact`` and ``services`` are lowercase labels (``"maintenance"``,
    ``"in_progress"``, ``"degraded"``, ``"deposits"``); ``impact`` is "" for a
    maintenance and an incident not yet assessed. ``start_time`` and
    ``end_time`` bound the window: a maintenance always has an end, an
    incident without an expected end has ``end_time`` ``None``.
    ``cancelled_at`` is set only for a cancelled event, and ``details_url`` is
    ``None`` when the event links no announcement. ``markets`` (pair symbols)
    and ``assets`` (asset codes) are empty when the event is not limited to
    particular ones. ``updated_at`` moves with every change, a new note
    included, but not when ``state`` moves only with the clock, from
    ``"scheduled"`` to ``"in_progress"`` at ``start_time`` and to
    ``"completed"`` at ``end_time``. To refresh a banner, compare both
    ``updated_at`` and ``state`` per ``id``.
    """

    id: str = ""
    kind: str = ""
    state: str = ""
    title: str = ""
    message: str = ""
    start_time: datetime | None = None
    end_time: datetime | None = None
    services: list[str] = msgspec.field(default_factory=list)
    markets: list[str] = msgspec.field(default_factory=list)
    updated_at: datetime | None = None
    impact: str = ""
    assets: list[str] = msgspec.field(default_factory=list)
    cancelled_at: datetime | None = None
    updates: list[StatusEventUpdate] = msgspec.field(default_factory=list)
    details_url: str | None = None


class StatusEventsPage(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One page of status events, the latest start first. ``next_page_token``
    is "" on the last page."""

    events: list[StatusEvent] = msgspec.field(default_factory=list)
    next_page_token: str = ""
