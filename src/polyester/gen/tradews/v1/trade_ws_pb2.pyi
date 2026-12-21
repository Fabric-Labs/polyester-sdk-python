from polyester.gen.lending.v1 import lending_pb2 as _lending_pb2
from polyester.gen.lending.v1 import lending_service_pb2 as _lending_service_pb2
from polyester.gen.orders.v1 import orders_pb2 as _orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2 as _triggers_pb2
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class ClientFrame(_message.Message):
    __slots__ = ("seq", "correlation_id", "timestamp_ms", "recv_window_ms", "ping", "create_order", "cancel_order", "modify_order", "cancel_all_orders", "batch_create_orders", "batch_replace_orders", "batch_cancel_orders", "cancel_all_after", "create_oco", "cancel_oco", "supply", "withdraw", "create_order_list", "cancel_order_list", "create_trigger", "cancel_trigger", "batch_cancel_triggers", "pause_trigger", "resume_trigger", "modify_trigger", "cancel_all_triggers")
    SEQ_FIELD_NUMBER: _ClassVar[int]
    CORRELATION_ID_FIELD_NUMBER: _ClassVar[int]
    TIMESTAMP_MS_FIELD_NUMBER: _ClassVar[int]
    RECV_WINDOW_MS_FIELD_NUMBER: _ClassVar[int]
    PING_FIELD_NUMBER: _ClassVar[int]
    CREATE_ORDER_FIELD_NUMBER: _ClassVar[int]
    CANCEL_ORDER_FIELD_NUMBER: _ClassVar[int]
    MODIFY_ORDER_FIELD_NUMBER: _ClassVar[int]
    CANCEL_ALL_ORDERS_FIELD_NUMBER: _ClassVar[int]
    BATCH_CREATE_ORDERS_FIELD_NUMBER: _ClassVar[int]
    BATCH_REPLACE_ORDERS_FIELD_NUMBER: _ClassVar[int]
    BATCH_CANCEL_ORDERS_FIELD_NUMBER: _ClassVar[int]
    CANCEL_ALL_AFTER_FIELD_NUMBER: _ClassVar[int]
    CREATE_OCO_FIELD_NUMBER: _ClassVar[int]
    CANCEL_OCO_FIELD_NUMBER: _ClassVar[int]
    SUPPLY_FIELD_NUMBER: _ClassVar[int]
    WITHDRAW_FIELD_NUMBER: _ClassVar[int]
    CREATE_ORDER_LIST_FIELD_NUMBER: _ClassVar[int]
    CANCEL_ORDER_LIST_FIELD_NUMBER: _ClassVar[int]
    CREATE_TRIGGER_FIELD_NUMBER: _ClassVar[int]
    CANCEL_TRIGGER_FIELD_NUMBER: _ClassVar[int]
    BATCH_CANCEL_TRIGGERS_FIELD_NUMBER: _ClassVar[int]
    PAUSE_TRIGGER_FIELD_NUMBER: _ClassVar[int]
    RESUME_TRIGGER_FIELD_NUMBER: _ClassVar[int]
    MODIFY_TRIGGER_FIELD_NUMBER: _ClassVar[int]
    CANCEL_ALL_TRIGGERS_FIELD_NUMBER: _ClassVar[int]
    seq: int
    correlation_id: str
    timestamp_ms: int
    recv_window_ms: int
    ping: PingRequest
    create_order: _orders_pb2.CreateOrderRequest
    cancel_order: _orders_pb2.CancelOrderRequest
    modify_order: _orders_pb2.ModifyOrderRequest
    cancel_all_orders: _orders_pb2.CancelAllOrdersRequest
    batch_create_orders: _orders_pb2.BatchCreateOrdersRequest
    batch_replace_orders: _orders_pb2.BatchReplaceOrdersRequest
    batch_cancel_orders: _orders_pb2.BatchCancelOrdersRequest
    cancel_all_after: _orders_pb2.CancelAllAfterRequest
    create_oco: _triggers_pb2.CreateOcoRequest
    cancel_oco: _triggers_pb2.CancelOcoRequest
    supply: _lending_service_pb2.SupplyRequest
    withdraw: _lending_service_pb2.WithdrawRequest
    create_order_list: _orders_pb2.CreateOrderListRequest
    cancel_order_list: _orders_pb2.CancelOrderListRequest
    create_trigger: _triggers_pb2.CreateTriggerRequest
    cancel_trigger: _triggers_pb2.CancelTriggerRequest
    batch_cancel_triggers: _triggers_pb2.BatchCancelTriggersRequest
    pause_trigger: _triggers_pb2.PauseTriggerRequest
    resume_trigger: _triggers_pb2.ResumeTriggerRequest
    modify_trigger: _triggers_pb2.ModifyTriggerRequest
    cancel_all_triggers: _triggers_pb2.CancelAllTriggersRequest
    def __init__(self, seq: _Optional[int] = ..., correlation_id: _Optional[str] = ..., timestamp_ms: _Optional[int] = ..., recv_window_ms: _Optional[int] = ..., ping: _Optional[_Union[PingRequest, _Mapping]] = ..., create_order: _Optional[_Union[_orders_pb2.CreateOrderRequest, _Mapping]] = ..., cancel_order: _Optional[_Union[_orders_pb2.CancelOrderRequest, _Mapping]] = ..., modify_order: _Optional[_Union[_orders_pb2.ModifyOrderRequest, _Mapping]] = ..., cancel_all_orders: _Optional[_Union[_orders_pb2.CancelAllOrdersRequest, _Mapping]] = ..., batch_create_orders: _Optional[_Union[_orders_pb2.BatchCreateOrdersRequest, _Mapping]] = ..., batch_replace_orders: _Optional[_Union[_orders_pb2.BatchReplaceOrdersRequest, _Mapping]] = ..., batch_cancel_orders: _Optional[_Union[_orders_pb2.BatchCancelOrdersRequest, _Mapping]] = ..., cancel_all_after: _Optional[_Union[_orders_pb2.CancelAllAfterRequest, _Mapping]] = ..., create_oco: _Optional[_Union[_triggers_pb2.CreateOcoRequest, _Mapping]] = ..., cancel_oco: _Optional[_Union[_triggers_pb2.CancelOcoRequest, _Mapping]] = ..., supply: _Optional[_Union[_lending_service_pb2.SupplyRequest, _Mapping]] = ..., withdraw: _Optional[_Union[_lending_service_pb2.WithdrawRequest, _Mapping]] = ..., create_order_list: _Optional[_Union[_orders_pb2.CreateOrderListRequest, _Mapping]] = ..., cancel_order_list: _Optional[_Union[_orders_pb2.CancelOrderListRequest, _Mapping]] = ..., create_trigger: _Optional[_Union[_triggers_pb2.CreateTriggerRequest, _Mapping]] = ..., cancel_trigger: _Optional[_Union[_triggers_pb2.CancelTriggerRequest, _Mapping]] = ..., batch_cancel_triggers: _Optional[_Union[_triggers_pb2.BatchCancelTriggersRequest, _Mapping]] = ..., pause_trigger: _Optional[_Union[_triggers_pb2.PauseTriggerRequest, _Mapping]] = ..., resume_trigger: _Optional[_Union[_triggers_pb2.ResumeTriggerRequest, _Mapping]] = ..., modify_trigger: _Optional[_Union[_triggers_pb2.ModifyTriggerRequest, _Mapping]] = ..., cancel_all_triggers: _Optional[_Union[_triggers_pb2.CancelAllTriggersRequest, _Mapping]] = ...) -> None: ...

class PingRequest(_message.Message):
    __slots__ = ("payload",)
    PAYLOAD_FIELD_NUMBER: _ClassVar[int]
    payload: bytes
    def __init__(self, payload: _Optional[bytes] = ...) -> None: ...

class ServerFrame(_message.Message):
    __slots__ = ("seq", "correlation_id", "pong", "ack", "reject", "overload", "terminal")
    SEQ_FIELD_NUMBER: _ClassVar[int]
    CORRELATION_ID_FIELD_NUMBER: _ClassVar[int]
    PONG_FIELD_NUMBER: _ClassVar[int]
    ACK_FIELD_NUMBER: _ClassVar[int]
    REJECT_FIELD_NUMBER: _ClassVar[int]
    OVERLOAD_FIELD_NUMBER: _ClassVar[int]
    TERMINAL_FIELD_NUMBER: _ClassVar[int]
    seq: int
    correlation_id: str
    pong: PongResponse
    ack: AckResponse
    reject: CommandReject
    overload: OverloadResponse
    terminal: TerminalSessionEvent
    def __init__(self, seq: _Optional[int] = ..., correlation_id: _Optional[str] = ..., pong: _Optional[_Union[PongResponse, _Mapping]] = ..., ack: _Optional[_Union[AckResponse, _Mapping]] = ..., reject: _Optional[_Union[CommandReject, _Mapping]] = ..., overload: _Optional[_Union[OverloadResponse, _Mapping]] = ..., terminal: _Optional[_Union[TerminalSessionEvent, _Mapping]] = ...) -> None: ...

class PongResponse(_message.Message):
    __slots__ = ("payload",)
    PAYLOAD_FIELD_NUMBER: _ClassVar[int]
    payload: bytes
    def __init__(self, payload: _Optional[bytes] = ...) -> None: ...

class AckResponse(_message.Message):
    __slots__ = ("create_order", "cancel_order", "modify_order", "cancel_all_orders", "batch_create_orders", "batch_replace_orders", "batch_cancel_orders", "cancel_all_after", "create_oco", "cancel_oco", "supply", "withdraw", "create_order_list", "cancel_order_list", "create_trigger", "cancel_trigger", "batch_cancel_triggers", "pause_trigger", "resume_trigger", "modify_trigger", "cancel_all_triggers")
    CREATE_ORDER_FIELD_NUMBER: _ClassVar[int]
    CANCEL_ORDER_FIELD_NUMBER: _ClassVar[int]
    MODIFY_ORDER_FIELD_NUMBER: _ClassVar[int]
    CANCEL_ALL_ORDERS_FIELD_NUMBER: _ClassVar[int]
    BATCH_CREATE_ORDERS_FIELD_NUMBER: _ClassVar[int]
    BATCH_REPLACE_ORDERS_FIELD_NUMBER: _ClassVar[int]
    BATCH_CANCEL_ORDERS_FIELD_NUMBER: _ClassVar[int]
    CANCEL_ALL_AFTER_FIELD_NUMBER: _ClassVar[int]
    CREATE_OCO_FIELD_NUMBER: _ClassVar[int]
    CANCEL_OCO_FIELD_NUMBER: _ClassVar[int]
    SUPPLY_FIELD_NUMBER: _ClassVar[int]
    WITHDRAW_FIELD_NUMBER: _ClassVar[int]
    CREATE_ORDER_LIST_FIELD_NUMBER: _ClassVar[int]
    CANCEL_ORDER_LIST_FIELD_NUMBER: _ClassVar[int]
    CREATE_TRIGGER_FIELD_NUMBER: _ClassVar[int]
    CANCEL_TRIGGER_FIELD_NUMBER: _ClassVar[int]
    BATCH_CANCEL_TRIGGERS_FIELD_NUMBER: _ClassVar[int]
    PAUSE_TRIGGER_FIELD_NUMBER: _ClassVar[int]
    RESUME_TRIGGER_FIELD_NUMBER: _ClassVar[int]
    MODIFY_TRIGGER_FIELD_NUMBER: _ClassVar[int]
    CANCEL_ALL_TRIGGERS_FIELD_NUMBER: _ClassVar[int]
    create_order: _orders_pb2.CreateOrderResponse
    cancel_order: _orders_pb2.CancelOrderResponse
    modify_order: _orders_pb2.ModifyOrderResponse
    cancel_all_orders: _orders_pb2.CancelAllOrdersResponse
    batch_create_orders: _orders_pb2.BatchCreateOrdersResponse
    batch_replace_orders: _orders_pb2.BatchReplaceOrdersResponse
    batch_cancel_orders: _orders_pb2.BatchCancelOrdersResponse
    cancel_all_after: _orders_pb2.CancelAllAfterResponse
    create_oco: _triggers_pb2.CreateOcoResponse
    cancel_oco: _triggers_pb2.CancelOcoResponse
    supply: _lending_service_pb2.SupplyResponse
    withdraw: _lending_service_pb2.WithdrawResponse
    create_order_list: _orders_pb2.CreateOrderListResponse
    cancel_order_list: _orders_pb2.CancelOrderListResponse
    create_trigger: _triggers_pb2.CreateTriggerResponse
    cancel_trigger: _triggers_pb2.CancelTriggerResponse
    batch_cancel_triggers: _triggers_pb2.BatchCancelTriggersResponse
    pause_trigger: _triggers_pb2.PauseTriggerResponse
    resume_trigger: _triggers_pb2.ResumeTriggerResponse
    modify_trigger: _triggers_pb2.ModifyTriggerResponse
    cancel_all_triggers: _triggers_pb2.CancelAllTriggersResponse
    def __init__(self, create_order: _Optional[_Union[_orders_pb2.CreateOrderResponse, _Mapping]] = ..., cancel_order: _Optional[_Union[_orders_pb2.CancelOrderResponse, _Mapping]] = ..., modify_order: _Optional[_Union[_orders_pb2.ModifyOrderResponse, _Mapping]] = ..., cancel_all_orders: _Optional[_Union[_orders_pb2.CancelAllOrdersResponse, _Mapping]] = ..., batch_create_orders: _Optional[_Union[_orders_pb2.BatchCreateOrdersResponse, _Mapping]] = ..., batch_replace_orders: _Optional[_Union[_orders_pb2.BatchReplaceOrdersResponse, _Mapping]] = ..., batch_cancel_orders: _Optional[_Union[_orders_pb2.BatchCancelOrdersResponse, _Mapping]] = ..., cancel_all_after: _Optional[_Union[_orders_pb2.CancelAllAfterResponse, _Mapping]] = ..., create_oco: _Optional[_Union[_triggers_pb2.CreateOcoResponse, _Mapping]] = ..., cancel_oco: _Optional[_Union[_triggers_pb2.CancelOcoResponse, _Mapping]] = ..., supply: _Optional[_Union[_lending_service_pb2.SupplyResponse, _Mapping]] = ..., withdraw: _Optional[_Union[_lending_service_pb2.WithdrawResponse, _Mapping]] = ..., create_order_list: _Optional[_Union[_orders_pb2.CreateOrderListResponse, _Mapping]] = ..., cancel_order_list: _Optional[_Union[_orders_pb2.CancelOrderListResponse, _Mapping]] = ..., create_trigger: _Optional[_Union[_triggers_pb2.CreateTriggerResponse, _Mapping]] = ..., cancel_trigger: _Optional[_Union[_triggers_pb2.CancelTriggerResponse, _Mapping]] = ..., batch_cancel_triggers: _Optional[_Union[_triggers_pb2.BatchCancelTriggersResponse, _Mapping]] = ..., pause_trigger: _Optional[_Union[_triggers_pb2.PauseTriggerResponse, _Mapping]] = ..., resume_trigger: _Optional[_Union[_triggers_pb2.ResumeTriggerResponse, _Mapping]] = ..., modify_trigger: _Optional[_Union[_triggers_pb2.ModifyTriggerResponse, _Mapping]] = ..., cancel_all_triggers: _Optional[_Union[_triggers_pb2.CancelAllTriggersResponse, _Mapping]] = ...) -> None: ...

class CommandReject(_message.Message):
    __slots__ = ("code", "detail", "error", "ts_ns", "lending_error")
    CODE_FIELD_NUMBER: _ClassVar[int]
    DETAIL_FIELD_NUMBER: _ClassVar[int]
    ERROR_FIELD_NUMBER: _ClassVar[int]
    TS_NS_FIELD_NUMBER: _ClassVar[int]
    LENDING_ERROR_FIELD_NUMBER: _ClassVar[int]
    code: str
    detail: str
    error: _orders_pb2.ErrorDetail
    ts_ns: int
    lending_error: _lending_pb2.ErrorDetail
    def __init__(self, code: _Optional[str] = ..., detail: _Optional[str] = ..., error: _Optional[_Union[_orders_pb2.ErrorDetail, _Mapping]] = ..., ts_ns: _Optional[int] = ..., lending_error: _Optional[_Union[_lending_pb2.ErrorDetail, _Mapping]] = ...) -> None: ...

class OverloadResponse(_message.Message):
    __slots__ = ("code", "detail")
    CODE_FIELD_NUMBER: _ClassVar[int]
    DETAIL_FIELD_NUMBER: _ClassVar[int]
    code: str
    detail: str
    def __init__(self, code: _Optional[str] = ..., detail: _Optional[str] = ...) -> None: ...

class TerminalSessionEvent(_message.Message):
    __slots__ = ("code", "detail")
    CODE_FIELD_NUMBER: _ClassVar[int]
    DETAIL_FIELD_NUMBER: _ClassVar[int]
    code: str
    detail: str
    def __init__(self, code: _Optional[str] = ..., detail: _Optional[str] = ...) -> None: ...
