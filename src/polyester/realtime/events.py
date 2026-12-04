"""The items of a Centrifugo subscription: publications, and the state of the
connection carrying them, in stream order.

A dropped connection yields :class:`Disconnected` right after the last
publication received before the drop. The subscription reconnects by itself
and asks the server for every publication it missed, then yields one
:class:`Resumed`. With ``recovered`` true, the missed publications came first,
in order, so the stream has no gap. With ``recovered`` false, publications may
have been missed: reload any state built from the stream.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Generic, TypeAlias, TypeVar

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Publication(Generic[T]):
    """One decoded publication."""

    value: T


@dataclass(frozen=True, slots=True)
class Disconnected:
    """The connection dropped. The subscription stays open and reconnects; a
    refused token, channel or connection ends it instead, with that error."""

    # Why the connection dropped; also passed to ``set_on_error``.
    error: BaseException | None = field(default=None, compare=False)


@dataclass(frozen=True, slots=True)
class Resumed:
    """The subscription is back after a :class:`Disconnected`, or after a
    subscription the server ended and the SDK resumed."""

    # Every publication missed meanwhile was delivered before this, and none
    # twice. False when the server could not return them (its history
    # expired, or the stream restarted with a new epoch) or the channel keeps
    # no history: a gap.
    recovered: bool


SubscriptionEvent: TypeAlias = Publication[T] | Disconnected | Resumed
