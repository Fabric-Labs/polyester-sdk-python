from __future__ import annotations

from polyester.codecs.decode.common import require_id
from polyester.codecs.proto_helpers import (
    has_field,
    optional_timestamp,
    proto_enum_name,
)
from polyester.codecs.public_id import id_text
from polyester.errors import PolyesterResponseContractError
from polyester.gen.system.v1 import system_pb2
from polyester.models.system import ServerTime, StatusEvent, StatusEventsPage, StatusEventUpdate


def _labels(enum_type, values) -> list[str]:
    return [label for value in values if (label := proto_enum_name(enum_type, int(value)))]


def status_event_from_proto(msg: system_pb2.StatusEvent) -> StatusEvent:
    """Decode one status event. The id becomes base58; enum values newer than
    this SDK read as their number. Optional times and ``details_url`` stay
    ``None`` when the server omits them."""
    return StatusEvent(
        id=id_text(msg, "id"),
        kind=proto_enum_name(system_pb2.StatusEventKind, int(msg.kind)),
        state=proto_enum_name(system_pb2.StatusEventState, int(msg.state)),
        title=msg.title,
        message=msg.message,
        start_time=optional_timestamp(msg, "start_time"),
        end_time=optional_timestamp(msg, "end_time"),
        services=_labels(system_pb2.AffectedService, msg.services),
        markets=list(msg.markets),
        updated_at=optional_timestamp(msg, "updated_at"),
        impact=proto_enum_name(system_pb2.StatusEventImpact, int(msg.impact)),
        assets=list(msg.assets),
        cancelled_at=optional_timestamp(msg, "cancelled_at"),
        updates=[
            StatusEventUpdate(
                id=int(update.id),
                message=update.message,
                created_at=optional_timestamp(update, "created_at"),
            )
            for update in msg.updates
        ],
        details_url=msg.details_url if has_field(msg, "details_url") else None,
    )


def status_events_page_from_proto(msg: system_pb2.ListStatusEventsResponse) -> StatusEventsPage:
    for event in msg.events:
        require_id("ListStatusEvents", "id", event.id)
        for update in event.updates:
            require_id("ListStatusEvents", "update id", update.id)
    return StatusEventsPage(
        events=[status_event_from_proto(event) for event in msg.events],
        next_page_token=msg.next_page_token,
    )


def server_time_from_proto(msg: system_pb2.GetTimeResponse) -> ServerTime:
    """Decode ``GetTime``; a time at or before the Unix epoch names no time."""
    if int(msg.server_time_ms) <= 0:
        raise PolyesterResponseContractError("GetTime", "missing server_time_ms")
    return ServerTime(server_time_ms=int(msg.server_time_ms))
