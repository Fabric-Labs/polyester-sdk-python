"""Polyester request builders for a restricted Python runtime with no C extensions.

The SDK builds its order, trigger and OCO requests with this file; its README
("Request builders for restricted runtimes") documents it. Its one top-level
name is ``polyester``. Formatted with
``ruff format --config indent-width=2 --line-length 120``.
"""


# Builtins bound at load: code loaded later into the same namespace can't rebind them.
def polyester(
  AttributeError=AttributeError,
  OverflowError=OverflowError,
  ValueError=ValueError,
  abs=abs,
  all=all,
  bool=bool,
  dict=dict,
  divmod=divmod,
  float=float,
  format=format,
  getattr=getattr,
  int=int,
  isinstance=isinstance,
  len=len,
  list=list,
  locals=locals,
  range=range,
  repr=repr,
  setattr=setattr,
  sorted=sorted,
  str=str,
  tuple=tuple,
  type=type,
):
  import re as _re
  from dataclasses import dataclass as _dataclass
  from datetime import datetime as _datetime
  from datetime import timedelta as _timedelta
  from datetime import timezone as _timezone
  from decimal import Decimal as _Decimal
  from decimal import InvalidOperation as _InvalidOperation

  _VERSION = "0.35.0"

  _UINT64_MAX = 18446744073709551615
  _UINT32_MAX = 4294967295
  _INT64_MAX = 9223372036854775807
  _INT64_MIN = -9223372036854775808
  _PRICE_SCALE = 9
  _MAX_SCALE = 36
  _MAX_SCALED_DIGITS = 75  # digits of 2**128 - 1 (39) plus the largest scale
  _MAX_SHOWN = 64
  _HUGE = 1 << 512
  _MAX_BPS = 10000
  _MAX_SELL_BPS = 9999  # 100% leaves no price to sell at
  _UNRESOLVED = "orders.create requires a resolved symbol_id; pass symbol_id or wait for catalogs"
  _CLIENT_ID_MAX_LEN = 36
  _REQUEST_ID_MAX_LEN = 64
  # The server's text for the contract rules these builders refuse.
  _SCHEMA_TEXT = {
    "fixed64.gt": "must be greater than 0",
    "int64.gt": "must be greater than 0",
    "int64.gte": "must be greater than or equal to 0",
    "int32.gte": "must be greater than or equal to 0",
    "int32.gte_lte": "must be greater than or equal to 1 and less than or equal to 10000",
    "uint32.gt": "must be greater than 0",
    "uint32.gt_lte": "must be greater than 0 and less than or equal to 10000",
    "uint32.gte_lte": "must be greater than or equal to 1000 and less than or equal to 100000",
    "uint32.not_in": "must not be in list [10000]",
    "enum.defined_only": "value must be one of the defined enum values",
    "repeated.min_items": "must contain at least 2 item(s)",
    "repeated.max_items": "must contain no more than 100 item(s)",
    "string.min_len": "must be at least 1 characters",
    "string.max_len": "must be at most 36 characters",
    "string.pattern": "does not match regex pattern `^[A-Za-z0-9._:/-]+$`",
    "modify_order.patch_required": "at least one of new_price_ticks, new_qty_scaled, or new_attached_risk must be set",
    "cancel_order.key_required": "exactly one of order_id or client_order_id must be set",
    "batch_cancel_item.key_required": "exactly one of order_id or client_order_id must be set",
  }
  # The contract's buf.validate limits; a test holds them to the contract.
  _CLIENT_TRIGGER_ID_MAX_BYTES = 36
  _CLIENT_LIST_ID_MAX_LEN = 36
  _TWAP_DURATION_MS = (1000, _INT64_MAX)
  _TWAP_SLICE_INTERVAL_MS = (100, _INT64_MAX)
  _TWAP_VARIANCE_BPS = (0, 2000)
  _LADDER_LEVELS = (2, 100)
  _POV_RATE_BPS = (100, 5000)
  _POV_DURATION_MS = (60000, 86400000)

  _STRICT_DECIMAL = _re.compile(r"^[0-9]+(?:\.[0-9]+)?$")
  _DECIMAL_INTEGER = _re.compile(r"[0-9]+")
  _B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
  _UTC = _timezone.utc

  _BAD_PRICE = "ERROR_CODE_BAD_PRICE"
  _CLIENT_LIST_ID_INVALID = "ERROR_CODE_CLIENT_LIST_ID_INVALID"
  _CLIENT_TRIGGER_ID_INVALID = "ERROR_CODE_CLIENT_TRIGGER_ID_INVALID"
  _FEE_ASSET_NOT_ALLOWED = "ERROR_CODE_FEE_ASSET_NOT_ALLOWED"
  _LADDER_LEVELS_INVALID = "ERROR_CODE_LADDER_LEVELS_INVALID"
  _MAX_SLIPPAGE_INVALID = "ERROR_CODE_MAX_SLIPPAGE_INVALID"
  _SLIPPAGE_BPS_INVALID = "ERROR_CODE_SLIPPAGE_BPS_INVALID"
  _SLIPPAGE_TICKS_INVALID = "ERROR_CODE_SLIPPAGE_TICKS_INVALID"
  _TRAILING_DISTANCE_INVALID = "ERROR_CODE_TRAILING_DISTANCE_INVALID"
  _TRIGGER_PATCH_EMPTY = "ERROR_CODE_TRIGGER_PATCH_EMPTY"
  _ACTIVATION_PRICE_INVALID = "ERROR_CODE_TRIGGER_ACTIVATION_PRICE_INVALID"
  _TRIGGER_PRICE_INVALID = "ERROR_CODE_TRIGGER_PRICE_INVALID"
  _TRIGGER_QTY_INVALID = "ERROR_CODE_TRIGGER_QTY_INVALID"
  _TWAP_DURATION_INVALID = "ERROR_CODE_TWAP_DURATION_INVALID"
  _TWAP_INTERVAL_INVALID = "ERROR_CODE_TWAP_INTERVAL_INVALID"
  _TWAP_VARIANCE_INVALID = "ERROR_CODE_TWAP_SIZE_VARIANCE_INVALID"
  _POV_RATE_INVALID = "ERROR_CODE_POV_RATE_INVALID"
  _POV_DURATION_INVALID = "ERROR_CODE_POV_DURATION_INVALID"
  _POV_PRICE_REQUIRED = "ERROR_CODE_POV_LIMIT_PRICE_REQUIRED"
  _BUY_REQUIRES_LIMIT = "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT"
  _SELL_TAKES_NO_LIMIT = "ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY"
  _QTY_STEP_SIZE = "ERROR_CODE_QTY_STEP_SIZE"
  _PRICE_TICK_SIZE = "ERROR_CODE_PRICE_TICK_SIZE"
  _BAD_QTY = "ERROR_CODE_BAD_QTY"
  _INVALID_CLIENT_ORDER_ID = "ERROR_CODE_INVALID_CLIENT_ORDER_ID"
  _INVALID_ORDER_ID = "ERROR_CODE_INVALID_ORDER_ID"
  _INVALID_SIDE = "ERROR_CODE_INVALID_SIDE"
  _INVALID_ORDER_TYPE = "ERROR_CODE_INVALID_ORDER_TYPE"
  _INVALID_TIF = "ERROR_CODE_INVALID_TIME_IN_FORCE"
  _INVALID_STP_MODE = "ERROR_CODE_INVALID_STP_MODE"
  _STP_MODE_NOT_ALLOWED = "ERROR_CODE_STP_MODE_NOT_ALLOWED"
  _INVALID_MODIFY_BEHAVIOR = "ERROR_CODE_INVALID_MODIFY_BEHAVIOR"
  _INVALID_TRIGGER_TYPE = "ERROR_CODE_INVALID_TRIGGER_TYPE"
  _FEE_ASSET_INVALID = "ERROR_CODE_FEE_ASSET_INVALID"
  _INVALID_FEE_ASSET = "ERROR_CODE_INVALID_FEE_ASSET"
  _SYMBOL_REQUIRED = "ERROR_CODE_SYMBOL_REQUIRED"
  _POST_ONLY_LIMIT_ONLY = "ERROR_CODE_POST_ONLY_LIMIT_ONLY"
  _INVALID_ORDER_FLAGS = "ERROR_CODE_INVALID_ORDER_FLAGS"
  _UNKNOWN_SYMBOL = "ERROR_CODE_UNKNOWN_SYMBOL"
  _SOURCE_UNSUPPORTED = "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED"
  _SLIPPAGE_BOUNDS_CONFLICT = "ERROR_CODE_SLIPPAGE_BOUNDS_CONFLICT"
  _LIMIT_CHILD_SLIPPAGE_SET = "ERROR_CODE_LIMIT_CHILD_SLIPPAGE_SET"
  _TRAILING_CHILD_NOT_MARKET = "ERROR_CODE_TRAILING_CHILD_NOT_MARKET"
  _ICEBERG_NOT_ALLOWED = "ERROR_CODE_ICEBERG_NOT_ALLOWED"
  _ICEBERG_DISPLAY_INVALID = "ERROR_CODE_ICEBERG_DISPLAY_INVALID"
  _INVALID_PEG = "ERROR_CODE_INVALID_PEG"
  _INVALID_ARGUMENT = "ERROR_CODE_INVALID_ARGUMENT"
  _VALIDATION_ERROR = "ERROR_CODE_VALIDATION_ERROR"
  _GRID_RULES = {
    _QTY_STEP_SIZE: ("step_size", "quantity does not align with the pair step size"),
    _PRICE_TICK_SIZE: ("tick_size", "price does not align with the pair tick size"),
  }

  _SIDES = {"buy": "BUY", "sell": "SELL"}
  _ORDER_TYPES = {"limit": "LIMIT", "market": "MARKET"}
  _TIFS = {"gtc": "GTC", "ioc": "IOC", "fok": "FOK", "gtd": "GTD"}
  _TIF_VALUES = "gtc', 'ioc', 'fok', 'gtd"
  _FEE_ASSETS = {"quote": "QUOTE", "base": "BASE"}
  _PEG_REFERENCES = {"best_bid": "BEST_BID", "best_ask": "BEST_ASK"}
  _MODIFY_BEHAVIORS = {
    "amend_or_replace": "AMEND_OR_REPLACE",
    "amend_only": "AMEND_ONLY",
    "replace_only": "REPLACE_ONLY",
  }
  _LADDER_SIZES = {
    "even": "EVEN",
    "linear_increasing": "LINEAR_INCREASING",
    "linear_decreasing": "LINEAR_DECREASING",
    "exponential": "EXPONENTIAL",
    "custom": "CUSTOM",
  }
  _STP_MODES = {
    "expire_taker": "EXPIRE_TAKER",
    "expire_maker": "EXPIRE_MAKER",
    "expire_both": "EXPIRE_BOTH",
    "decrement": "DECREMENT",
  }
  _PRICE_SOURCES = {
    "last": "LAST_PRICE",
    "last_price": "LAST_PRICE",
    "index": "INDEX_PRICE",
    "index_price": "INDEX_PRICE",
  }
  _TRIGGER_TYPES = {
    "stop_loss": "STOP_LOSS",
    "take_profit": "TAKE_PROFIT",
    "trailing_stop": "TRAILING_STOP",
    "twap": "TWAP",
    "ladder": "LADDER",
    "pov": "POV",
  }

  # bound: a value outside the range its field takes, which a field rule may code.
  def _err(message, code=None, violations=None, fractional=False, bound=False):
    exc = ValueError(message)
    _tag(exc, code, violations, fractional, bound=bound)
    return exc

  def _tag(exc, code=None, violations=None, fractional=False, handler=False, bound=False):
    # CPython keeps the server's code, the field violations, whether a digit
    # fell past the scale, whether the server's handler refuses it and whether
    # the value is out of bounds; a runtime whose exceptions take no
    # attributes keeps the message only.
    try:
      if code is not None:
        setattr(exc, "code", code)  # noqa: B010
      if violations is not None:
        setattr(exc, "violations", violations)  # noqa: B010
      if fractional:
        setattr(exc, "fractional", True)  # noqa: B010
      if handler:
        setattr(exc, "handler", True)  # noqa: B010
      if bound:
        setattr(exc, "bound", bound)  # noqa: B010
    except AttributeError:
      pass

  def _coded(code, fn, *args, fine=None):
    try:
      return fn(*args)
    except ValueError as exc:
      if getattr(exc, "code", None) is None:
        # A digit past the scale is off the pair's step or tick, as for an
        # order, unless fine names the code for it.
        if getattr(exc, "fractional", False):
          code = fine or _FINE.get(fn, code)
        _tag(exc, code)
      raise

  # _coded; a digit past the scale also names path and its grid rule, with the message.
  def _fine(code, path, fn, *args):
    try:
      return _coded(code, fn, *args)
    except ValueError as exc:
      rule = path and getattr(exc, "fractional", False) and _GRID_RULES.get(getattr(exc, "code", None))
      if rule:
        _tag(exc, violations=[_violation(path, rule[0], str(exc))])
      raise

  # fn(*args), with code and path's rule on a refusal of a value out of its
  # field's bounds (marked bound) that has no code; any other is raised as it is.
  # fn(*args); for a batch create item (s 1), a value out of its field's
  # bounds is sent as given, and the API rejects the item alone.
  def _sv(s, fn, *args):
    try:
      return fn(*args)
    except ValueError as exc:
      # A bound that carries its value; True (or 1) carries none.
      if s == 1 and getattr(exc, "bound", 1) != 1:
        return exc.bound[0]
      raise

  def _when(code, path, rule, fn, *args):
    try:
      return fn(*args)
    except ValueError as exc:
      if not getattr(exc, "bound", False) or getattr(exc, "code", None) is not None:
        raise
      raise _verr(str(exc), code, path, rule) from None

  # fn(*args), whose refusal of a value out of its field's bounds (marked bound)
  # carries the field's violation: path, and its rule in request validation; no path, none.
  def _ruled(path, rule, fn, *args):
    try:
      return fn(*args)
    except ValueError as exc:
      if path and getattr(exc, "bound", 0) and not getattr(exc, "violations", None):
        _tag(exc, violations=[_violation(path, rule, str(exc))])
      raise

  # fn(*args), after held: the refusal of a field rule of request validation that
  # answers VALIDATION_ERROR. The API answers the first precise code of the fields
  # it validates, so fn's refusal answers instead only when it is another field's
  # by request validation (a code with the field's violation, not the handler's,
  # not a digit past the scale); otherwise held does.
  def _after(held, fn, *args):
    try:
      out = fn(*args)
    except ValueError as exc:
      code = getattr(exc, "code", None)
      if held is None or code not in (None, _VALIDATION_ERROR) and getattr(exc, "violations", None) and not (
        getattr(exc, "handler", 0) or getattr(exc, "fractional", 0)
      ):
        raise
      raise held from None
    if held is not None:
      raise held
    return out

  # A finite negative Decimal, or a string that, trimmed, is "-" and a decimal.
  def _negative(value):
    text = isinstance(value, str) and value.strip() or ""
    if text[:1] == "-" and _STRICT_DECIMAL.match(text[1:]):
      return True
    return isinstance(value, _Decimal) and value.is_finite() and value < 0

  # An order's amount, value, as fn(*args) gives it, at path: one not positive,
  # a negative decimal too, is code with the field's positive rule.
  def _order_size(code, path, field, value, fn, *args):
    if _negative(value):
      raise _verr(f"{field} must be positive", code, path, "positive")
    return _when(code, path, "positive", fn, *args)

  # An order's price or quantity, field, at path: off the pair's grid is grid,
  # not positive is code.
  def _order_amount(grid, code, path, field, value, fn, *args):
    return _order_size(code, path, field, value, _grid, grid, path, fn, *args)

  # A refusal of a label: one that is a string naming nothing carries code and,
  # when path is given, its rule there; a value of another type carries none.
  def _label_err(value, message, code, path=None, rule=None):
    return _verr(message, code, path, rule) if isinstance(value, str) else _err(message)

  # A refusal with code and, when path is given, its one field violation.
  def _verr(message, code, path=None, rule=None):
    return _err(message, code, path and [_violation(path, rule, message)])

  # Marks the server handler's refusal, made after request validation and the sub-account.
  def _handler(exc):
    _tag(exc, handler=True)
    return exc

  # VALIDATION_ERROR and path's rule ("" is the request); path None: uncoded.
  def _rule_err(message, path, rule):
    return _err(message) if path is None else _err(message, _VALIDATION_ERROR, [_violation(path, rule, message)])

  def _grid(code, path, fn, *args):
    try:
      return fn(*args)
    except ValueError as exc:
      if not getattr(exc, "fractional", False):
        raise
      rule, message = _GRID_RULES[code]
      raise _err(str(exc), code, [_violation(path, rule, message)]) from None

  # A contract rule carries the server's text; a handler's, message.
  def _violation(path, rule, message):
    return {"field_path": path, "rule_id": rule, "message": _SCHEMA_TEXT.get(rule, message)}

  def _type_name(value):
    return type(value).__name__

  def _int(value):
    # A plain int of the true value, as operator.index gives it: range()
    # reads an int subclass's own value, whatever it overrides.
    return value if type(value) is int else range(value).stop

  def _shown(text):
    return text if len(text) <= _MAX_SHOWN else f"{text[:_MAX_SHOWN]}... ({len(text)} characters)"

  def _scale(scale, field="scale"):
    if isinstance(scale, bool) or not isinstance(scale, int):
      raise _err(f"{field} must be an int")
    scale = _int(scale)
    if scale < 0:
      raise _err(f"{field} must be non-negative")
    if scale > _MAX_SCALE:
      raise _err(f"{field} {scale} exceeds maximum protocol scale {_MAX_SCALE}")
    return scale

  def _trim_zeros(text):
    if "." not in text:
      return text
    whole, _, frac = text.partition(".")
    frac = frac.rstrip("0")
    return f"{whole}.{frac}" if frac else whole or "0"

  def _check_decimal_size(raw, scale, field):
    # Before format(raw, "f"), which writes every digit an exponent implies.
    _, digits, exponent = raw.as_tuple()
    significant = len(digits)
    while significant > 1 and digits[significant - 1] == 0 and exponent < 0:
      significant -= 1
      exponent += 1
    shown = str(raw)
    if significant + abs(exponent) <= _MAX_SHOWN:
      shown = _trim_zeros(format(raw, "f"))
    if -exponent > scale:
      raise _err(f"{field} supports at most {scale} decimal places: {_shown(shown)}", fractional=True)
    if significant + exponent + scale > _MAX_SCALED_DIGITS:
      raise _err(f"{field} is too large: {_shown(shown)}")

  def _decimal_text(raw, field, scale):
    if isinstance(raw, (bool, float)):
      raise _err(f"{field} must be a decimal string or Decimal")
    if isinstance(raw, _Decimal):
      if not raw.is_finite():
        raise _err(f"{field} must be a finite decimal")
      if raw < 0:
        raise _err(f"{field} must be non-negative")
      if raw.is_zero():
        return "0"
      _check_decimal_size(raw, scale, field)
      text = format(raw, "f")
      if "." in text:
        text = text.rstrip("0").rstrip(".")
      return text or "0"
    if not isinstance(raw, str):
      raise _err(f"{field} must be a decimal string or Decimal")
    # Checked before trimming: str.strip() also strips non-ASCII spaces.
    if not raw.isascii():
      raise _err(f"{field} must be a valid decimal string")
    text = raw.strip()
    if not text or not _STRICT_DECIMAL.match(text):
      raise _err(f"{field} must be a valid decimal string")
    return text

  def _try_scaled(decimal, scale):
    if scale < 0 or scale > _MAX_SCALE:
      return False, None, "scale"
    raw = decimal.strip()
    if not decimal.isascii() or not _STRICT_DECIMAL.match(raw):
      return False, None, "invalid"
    whole, _, frac = _trim_zeros(raw).partition(".")
    if len(frac) > scale:
      return False, None, "precision"
    try:
      return True, int(whole + frac + "0" * (scale - len(frac)) or "0"), None
    except ValueError:  # more digits than int() reads
      return False, None, "invalid"

  def _to_scaled(raw, scale, field):
    _scale(scale, f"{field} scale")
    text = _decimal_text(raw, field, scale)
    ok, scaled, reason = _try_scaled(text, scale)
    if ok:
      return scaled
    if reason == "precision":
      raise _err(f"{field} supports at most {scale} decimal places: {_shown(text)}", fractional=True)
    raise _err(f"{field} must be a valid decimal string")

  def _parse_price_ticks(raw, field="price"):
    scaled = _to_scaled(raw, _PRICE_SCALE, field)
    if scaled > _INT64_MAX:
      raise _err(f"{field} exceeds int64 range")
    return scaled

  def _parse_qty_scaled(raw, scale, field="qty"):
    scaled = _to_scaled(raw, scale, field)
    if scaled <= 0:
      raise _err(f"{field} must be positive", bound=(scaled,))
    # Scale 18 is a ledger amount, which may exceed int64 (U128 on the wire).
    if scale != 18 and scaled > _INT64_MAX:
      raise _err(f"{field} exceeds int64 range")
    return scaled

  def _format_scaled(value, scale):
    if scale < 0:
      raise _err("scale must be non-negative")
    if scale == 0:
      return str(int(value))
    digits = str(abs(int(value))).zfill(scale + 1)
    text = f"{digits[:-scale]}.{digits[-scale:]}".rstrip("0").rstrip(".") or "0"
    return f"-{text}" if value < 0 else text

  def _format_qty_scaled(scaled, scale):
    return _format_scaled(scaled, _scale(scale))

  def _ascii_int(value):
    if not value.isascii():
      raise ValueError("not an ASCII integer")
    return int(value)

  def _exact_integer(value, field, min_value, max_value, allow_str=False):
    expected = "an integer or a decimal-integer string" if allow_str else "an integer"
    if isinstance(value, bool):
      raise _err(f"{field} must be {expected}, not bool")
    if isinstance(value, str):
      if not allow_str or _DECIMAL_INTEGER.fullmatch(value) is None:
        raise _err(f"{field} must be {expected}, not {_shown(repr(value))}")
      digits = value.lstrip("0") or "0"
      if len(digits) > len(str(max_value)):
        raise _err(f"{field} {_shown(digits)} is outside {min_value}..{max_value}", bound=1)
      parsed = int(digits)
    elif isinstance(value, int):
      parsed = _int(value)
    else:
      raise _err(f"{field} must be {expected}, not {_type_name(value)}")
    if parsed < min_value or parsed > max_value:
      # str() of a huge int is slow or refused, so it is not repeated.
      shown = f" {_shown(str(parsed))}" if -_HUGE < parsed < _HUGE else ""
      raise _err(f"{field}{shown} is outside {min_value}..{max_value}", bound=1)
    return parsed

  def _small_int(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, str)):
      raise _err(f"{field} must be an integer")
    try:
      return _int(value) if isinstance(value, int) else _ascii_int(value)
    except ValueError:
      raise _err(f"{field} must be an integer") from None

  def _tick_count(value, field, allow_zero=False):
    parsed = _small_int(value, field)
    if parsed < 0 or (parsed == 0 and not allow_zero):
      raise _err(
        f"{field} must be {'non-negative' if allow_zero else 'positive'}",
        bound=(parsed,) if parsed >= _INT64_MIN else 1,
      )
    if parsed > _INT64_MAX:
      raise _err(f"{field} exceeds int64 range")
    return parsed

  def _bps(value, field, allow_clear=False, max_value=_MAX_BPS):
    parsed = _small_int(value, field)
    if allow_clear and parsed == 0:
      return parsed
    if parsed < 1 or parsed > max_value:
      exc = _err(f"{field} must be between 1 and {max_value}", bound=(parsed,) if -(2**31) <= parsed < 2**31 else 1)
      raise _handler(exc) if parsed == _MAX_BPS else exc
    return parsed

  def _int32_from_zero(value, field):
    parsed = _small_int(value, field)
    if parsed < 0 or parsed >= 2**31:
      bound = (parsed,) if -(2**31) <= parsed < 0 else 0
      raise _err(f"{field} must be between 0 and {2**31 - 1}", bound=bound)
    return parsed

  def _max_slippage_bps_for_side(side):
    return _MAX_SELL_BPS if side == "sell" else _MAX_BPS

  def _slippage_bps(value, max_value, allow_clear=False, trailing=False, s=0, path=None):
    # Outside 1 to 10000 is SLIPPAGE_BPS_INVALID; 10000 where only 9999
    # applies (a sell's, named at path), or above 10000 on a trailing stop, is MAX_SLIPPAGE_INVALID.
    parsed = _coded(_SLIPPAGE_BPS_INVALID, _small_int, value, "max_slippage_bps")
    code = _MAX_SLIPPAGE_INVALID if trailing and parsed > _MAX_BPS else _SLIPPAGE_BPS_INVALID
    parsed = _coded(code, _sv, s, _bps, parsed, "max_slippage_bps", allow_clear)
    if parsed > max_value and not s:
      message = f"max_slippage_bps must be between 1 and {max_value}"
      raise _handler(_verr(message, _MAX_SLIPPAGE_INVALID, path, "sell_below_10000"))
    return parsed

  def _market_id(value, label):
    if isinstance(value, bool):
      raise _err(f"{label} must be an integer market ID, not bool")
    if not isinstance(value, int):
      raise _err(f"{label} must be an integer market ID, not {_type_name(value)}")
    parsed = _int(value)
    if parsed < 0 or parsed > _UINT32_MAX:
      raise _err(f"{label} {parsed} is outside 0..{_UINT32_MAX}")
    return parsed

  def _encode_id(value):
    text = ""
    while value:
      value, digit = divmod(value, 58)
      text = _B58[digit] + text
    return text or "1"

  # A public ID: its kind's prefix (the contract's IdKind id_prefix; the SDK's
  # tests hold these to it), "_" and base58.
  _ID_PREFIXES = {
    "account": "acc",
    "order": "ord",
    "trigger": "trg",
    "order_list": "ol",
    "batch_request": "bat",
    "swap": "swp",
  }
  _UINT128_MAX = (1 << 128) - 1

  # prefix: the kind's ("ord"); zero: the code an ID of 0 is refused with.
  def _parse_id(value, label, prefix, zero=None, wide=False):
    top = _UINT128_MAX if wide else _UINT64_MAX
    big = f" exceeds uint{128 if wide else 64} range"
    want = f"{label} must be a public ID, {prefix}_ and base58"
    if isinstance(value, bool) or not isinstance(value, (int, str)):
      raise _err(want + ", or an int")
    if isinstance(value, int):
      value = _int(value)
      if value < 0 or value > top:
        raise _err(label + big)
      return value
    sep = value.find("_")
    head = value[:sep] if sep > 0 else ""
    digits = value[sep + 1 :]
    if head != prefix or not digits:
      raise _err(f"{want}, not {_shown(repr(value))}")
    parsed = 0
    for char in digits:
      digit = _B58.find(char)
      if digit < 0:
        raise _err(f"{want}: {char!r} is not base58")
      parsed = parsed * 58 + digit
      if parsed > top:
        raise _err(f"{label} {_shown(repr(value))}{big}")
    if _encode_id(parsed) != digits:
      if not parsed:
        raise _zero_id(label, zero, prefix)
      raise _err(want + ", in canonical form (no leading 1)")
    return parsed

  # zero: an ID of 0's code; VALIDATION_ERROR names label's fixed64.gt.
  def _zero_id(label, zero, prefix=None):
    message = f"{label} must be a non-zero ID, not 0" + (f" ({prefix}_1)" if prefix else "")
    return _rule_err(message, label, "fixed64.gt") if zero == _VALIDATION_ERROR else _err(message, zero)

  def _id_to_int(value, label, prefix, zero=None, wide=False):
    parsed = _parse_id(value, label, prefix, zero, wide)
    if parsed == 0:
      raise _zero_id(label, zero, prefix if isinstance(value, str) else None)
    return parsed

  # The public ID of value, a positive ID of kind's (the SDK's spelling).
  def _format_id(kind, value):
    return _ID_PREFIXES[kind] + "_" + _encode_id(value)

  _ACCOUNT = _ID_PREFIXES["account"]
  _ORDER = _ID_PREFIXES["order"]
  _TRIGGER = _ID_PREFIXES["trigger"]

  # A batch trigger cancel's explicit sub-account: one that decodes to 0 names
  # no account there, and is INVALID_ARGUMENT.
  def _batch_cancel_subaccount_id(value):
    return _id_to_int(value, "sub_account_id", _ACCOUNT, _INVALID_ARGUMENT)

  def _str(value, field):
    if not isinstance(value, str):
      raise _err(f"{field} must be a string")
    return value

  # code, path: a client order ID's; rule: the create handler's, else request
  # validation's (a blank ID breaks the pattern).
  def _check_correlation_id(value, field, max_len, code=None, path=None, rule=None):
    if not _str(value, field) or len(value) > max_len:
      long = rule or ("string.max_len" if value else "string.pattern")
      raise _verr(f"{field} must be 1 to {max_len} characters", code, path, long)
    for char in value:
      if not (char.isascii() and (char.isalnum() or char in "._:/-")):
        message = f"{field} contains invalid characters; allowed: A-Z a-z 0-9 . _ : / -"
        raise _verr(message, code, path, rule or "string.pattern")
    return value

  # Checked and sent as given, never trimmed. path: where the request carries it.
  def _required_client_id(value, field, path=None, rule=None):
    value = _str(value, field)
    return _check_correlation_id(value, field, _CLIENT_ID_MAX_LEN, _INVALID_CLIENT_ORDER_ID, path or field, rule)

  def _optional_client_id(value, field="client_order_id", path=None, rule=None):
    # Type before value, never ==: None or "" sends no ID; a blank one is refused.
    if value is None or isinstance(value, str) and not value:
      return None
    if isinstance(value, str) and not value.strip():
      raise _err(f"{field} must not be blank; leave it None or empty for no client order ID")
    return _required_client_id(value, field, path, rule)

  def _request_id(value):
    # Sent exactly as given or refused, never trimmed; None sends none.
    return None if value is None else _check_correlation_id(value, "request_id", _REQUEST_ID_MAX_LEN)

  def _client_trigger_id(value):
    message = f"client_trigger_id must be 1 to {_CLIENT_TRIGGER_ID_MAX_BYTES} bytes of UTF-8"
    if not isinstance(value, str) or not value or "\0" in value:
      raise _err(message, _CLIENT_TRIGGER_ID_INVALID)
    try:
      size = len(value.encode("utf-8"))
    except ValueError:
      raise _err(message, _CLIENT_TRIGGER_ID_INVALID) from None
    if size > _CLIENT_TRIGGER_ID_MAX_BYTES:
      raise _err(message, _CLIENT_TRIGGER_ID_INVALID)
    return value

  def _client_list_id(value, field="client_list_id", path=None, rule=None):
    limit = _CLIENT_LIST_ID_MAX_LEN
    return _coded(_CLIENT_LIST_ID_INVALID, _check_correlation_id, value, field, limit, None, path, rule)

  def _aware(value, field):
    if isinstance(value, _datetime):
      if value.tzinfo is not None and value.utcoffset() is not None:
        try:
          value.astimezone(_UTC)
        except OverflowError:
          raise _err(f"{field} is outside the supported range (years 1 to 9999 in UTC)") from None
        return value
      received = "a naive datetime"
    else:
      received = "None" if value is None else _type_name(value)
    raise _err(f"{field} must be a timezone-aware datetime, not {received}")

  def _gtd_text(value):
    if value is None or isinstance(value, str):
      return value
    raise _err(f"expires_at must be an RFC3339 UTC timestamp string, not {_type_name(value)}")

  def _rfc3339(value):
    text = f"{value.year:04d}-{value.month:02d}-{value.day:02d}T{value.hour:02d}:{value.minute:02d}:{value.second:02d}"
    micros = value.microsecond
    if micros % 1000:
      text += f".{micros:06d}"
    elif micros:
      text += f".{micros // 1000:03d}"
    return text + "Z"

  def _gtd_expire_at(value, now, s=0):
    text = (_gtd_text(value) or "").strip()
    path = "order.limit_gtd.expire_at"
    if not text:
      if s:
        return ""
      raise _verr("tif='gtd' requires expires_at", _INVALID_TIF, path, "timestamp")
    if text.endswith("Z"):
      text = text[:-1] + "+00:00"
    # The fraction as written: a datetime keeps 6 digits, a Timestamp 9.
    frac = text[20:] if text[19:20] == "." else ""
    n = len(frac) - len(frac.lstrip("0123456789"))
    try:
      parsed = _datetime.fromisoformat(text)
      if n > 9:
        raise ValueError
    except ValueError:
      raise _err("expires_at must be an RFC3339 UTC timestamp") from None
    if parsed.tzinfo is None:
      raise _err("expires_at must be timezone-aware UTC")
    parsed = _aware(parsed, "expires_at").astimezone(_UTC)
    if now is None:
      raise _err("tif='gtd' requires now, the current time, to check expires_at")
    delta = parsed - _aware(now, "now").astimezone(_UTC)
    if not s and (delta < _timedelta(seconds=1) or delta > _timedelta(days=30)):
      raise _verr("expires_at must be between 1 second and 30 days after validation", _INVALID_TIF, path, "range")
    if n > 6 and int(frac[:6]) == parsed.microsecond:
      return _rfc3339(parsed.replace(microsecond=0))[:-1] + "." + frac[:n] + "Z"
    return _rfc3339(parsed)

  def _is(value, kind):
    # A price, quantity or transfer amount names its kind, so the SDK's slotted
    # types are read as this file's own.
    return getattr(value, "_polyester_kind", None) == kind

  def _require_scaled_int(value, field, allow_u128=False):
    if isinstance(value, bool):
      raise _err(f"{field} must not be a boolean")
    if not isinstance(value, int):
      raise _err(f"{field} must be an int")
    value = _int(value)
    if value < 0:
      raise _err(f"{field} must be non-negative")
    if not allow_u128 and value > _INT64_MAX:
      raise _err(f"{field} exceeds int64 range")
    return value

  def _typed_int(value, field):
    # A Price or Quantity built directly is unchecked: its value must be the int
    # the wire field takes; the field's own checks follow.
    if isinstance(value, bool) or not isinstance(value, int):
      raise _err(f"{field} must be an int")
    if value > _INT64_MAX:
      raise _err(f"{field} exceeds int64 range")
    return _int(value)

  def _price_from_ticks(ticks, *, symbol=None):
    return Price(_require_scaled_int(ticks, "ticks"), symbol)

  @_dataclass(frozen=True)
  class Price:
    """A price in ticks (1e-9 quote units); ``symbol`` binds it to a market."""

    ticks: int
    symbol: str | None = None
    _polyester_kind = "price"
    from_ticks = _price_from_ticks

    def as_decimal(self):
      return _Decimal(_format_scaled(self.ticks, _PRICE_SCALE))

    def format(self):
      return _format_scaled(self.ticks, _PRICE_SCALE)

    def compatible_with(self, *, symbol=None):
      _price_compatible(self, symbol)

  def _price_compatible(price, symbol):
    if price.symbol is not None and symbol is not None and price.symbol != symbol:
      raise _err(f"price symbol mismatch: value is for {price.symbol}, destination is {symbol}")

  def _quantity_from_scaled(scaled, *, scale=None, domain="order_base", symbol=None, symbol_id=None):
    value = _require_scaled_int(scaled, "scaled")
    if domain not in ("order_base", "order_quote"):
      raise _err("Quantity domain must be order_base or order_quote")
    if scale is not None:
      _scale(scale)
    return Quantity(value, scale, domain, symbol, symbol_id)

  def _quote_quantity_from_scaled(scaled, scale, *, symbol=None, symbol_id=None):
    return _quantity_from_scaled(scaled, scale=scale, domain="order_quote", symbol=symbol, symbol_id=symbol_id)

  def _quote_quantity_from_decimal(raw, scale, *, symbol=None, symbol_id=None):
    scaled = _parse_qty_scaled(raw, scale, "quote amount")
    return _quote_quantity_from_scaled(scaled, scale, symbol=symbol, symbol_id=symbol_id)

  @_dataclass(frozen=True)
  class Quantity:
    """An order or trigger quantity in scaled units (proto ``*_qty_scaled``)."""

    scaled: int
    scale: int | None = None
    domain: str = "order_base"
    symbol: str | None = None
    symbol_id: int | None = None
    _polyester_kind = "quantity"
    from_scaled = _quantity_from_scaled
    from_quote_scaled = _quote_quantity_from_scaled
    from_quote_decimal = _quote_quantity_from_decimal
    from_quote_decimal_str = _quote_quantity_from_decimal

    def as_decimal(self, scale=None):
      return _Decimal(_quantity_text(self, scale, "as_decimal"))

    def format(self, scale=None):
      return _quantity_text(self, scale, "format")

    def compatible_with(self, *, domain="order_base", scale=None, symbol=None, symbol_id=None):
      _quantity_compatible(self, domain, scale, symbol, symbol_id)

  def _quantity_text(qty, scale, name):
    resolved = scale if scale is not None else qty.scale
    if resolved is None:
      raise _err(f"{name} requires a known scale; pass scale= or construct with scale=")
    return _format_qty_scaled(qty.scaled, resolved)

  def _quantity_compatible(qty, domain, scale, symbol, symbol_id):
    if qty.domain != domain:
      raise _err(f"quantity domain mismatch: value is {qty.domain}, destination is {domain}")
    if qty.scale is not None and scale is not None and qty.scale != scale:
      raise _err(f"quantity scale mismatch: value scale is {qty.scale}, destination is {scale}")
    if qty.symbol is not None and symbol is not None and qty.symbol != symbol:
      raise _err(f"quantity symbol mismatch: value is for {qty.symbol}, destination is {symbol}")
    if qty.symbol_id is not None and symbol_id is not None and qty.symbol_id != symbol_id:
      raise _err(f"quantity symbol_id mismatch: value is for {qty.symbol_id}, destination is {symbol_id}")

  def _resolve_price_ticks(value, field="price", symbol=None, positive=False):
    if _is(value, "price"):
      _price_compatible(value, symbol)
      ticks = _typed_int(value.ticks, f"{field}.ticks")
    elif isinstance(value, (int, float, bool)):
      raise _err(f"{field} must be a decimal string, Decimal, or Price (use Price.from_ticks for scaled ints)")
    else:
      ticks = _parse_price_ticks(value, field)
    if positive and ticks <= 0:
      raise _err(f"{field} must be positive", bound=(ticks,))
    return ticks

  def _resolve_qty(value, scale, field, symbol, symbol_id, quote):
    if _is(value, "quantity"):
      if quote and value.scale is None:
        raise _err("quote amount scale is required; use Quantity.from_quote_scaled/from_quote_decimal")
      domain = "order_quote" if quote else "order_base"
      _quantity_compatible(value, domain, scale, symbol, symbol_id)
      scaled = _typed_int(value.scaled, f"{field}.scaled")
      if scaled <= 0:
        raise _err(f"{field} must be positive", bound=(scaled,))
      return scaled
    if _is(value, "asset_amount"):
      target = "order quote" if quote else "order/trigger"
      raise _err(f"{field} expects Quantity ({target}), not AssetAmount")
    if isinstance(value, (int, float, bool)):
      hint = "from_quote_scaled" if quote else "from_scaled"
      raise _err(f"{field} must be a decimal string, Decimal, or Quantity (use Quantity.{hint} for scaled ints)")
    scaled = _parse_qty_scaled(value, scale, field)
    if scaled > _INT64_MAX:
      raise _err(f"{field} exceeds int64 range")
    return scaled

  def _resolve_qty_scaled(value, scale, field="qty", symbol=None, symbol_id=None):
    return _resolve_qty(value, scale, field, symbol, symbol_id, False)

  def _resolve_quote_qty_scaled(value, scale, field="max_quote_debit", symbol=None, symbol_id=None):
    return _resolve_qty(value, scale, field, symbol, symbol_id, True)

  _FINE = {_resolve_qty_scaled: _QTY_STEP_SIZE, _resolve_price_ticks: _PRICE_TICK_SIZE}

  def _value_scale(scale, *values):
    for value in values:
      if _is(value, "quantity") and value.scale is not None and value.scale != scale:
        raise _err(f"quantity scale mismatch: value scale is {value.scale}, destination is {scale}")
    return scale

  def _quote_value_scale(scale, *values):
    present = [value for value in values if value is not None]
    for value in present:
      if _is(value, "quantity"):
        if value.scale is None:
          raise _err("quote amount scale is required; use Quantity.from_quote_scaled/from_quote_decimal")
        if value.scale != scale:
          raise _err(f"quantity scale mismatch: value scale is {value.scale}, destination is {scale}")
    return scale if present else 0

  def _codec_scale(value, quantity_scale):
    if quantity_scale is not None:
      return quantity_scale
    if _is(value, "quantity"):
      return value.scale if value.scale is not None else 0
    raise _err("decimal quantity encoding requires an explicit quantity_scale resolved from catalogs")

  def _spec_field(spec, snake, camel):
    value = spec.get(snake)
    return spec.get(camel) if value is None else value

  def _spec_int(spec, snake, camel, low, high, default=None):
    value = _spec_field(spec, snake, camel)
    if value is None:
      # Proto-JSON leaves a 0 out: a scale left out is 0.
      if default is None:
        raise _err(f"market {snake} is required")
      return default
    if isinstance(value, str) and _DECIMAL_INTEGER.fullmatch(value) is not None:
      if len(value) > 20:
        raise _err(f"market {snake} {_shown(value)} is outside {low}..{high}")
      value = int(value)
    if isinstance(value, bool) or not isinstance(value, int):
      raise _err(f"market {snake} must be an integer")
    value = _int(value)
    if value < low or value > high:
      raise _err(f"market {snake} {value} is outside {low}..{high}")
    return value

  @_dataclass(frozen=True)
  class Market:
    """A GetSpotConfig pair (other fields are ignored: the server enforces tick, step and
    minimums); binds prices and quantities to it."""

    symbol: str
    symbol_id: int
    base_quantity_scale: int
    quote_quantity_scale: int

    def price(self, value):
      return Price(_resolve_price_ticks(value, "price", self.symbol), self.symbol)

    def qty(self, value):
      scale = self.base_quantity_scale
      scaled = _resolve_qty_scaled(value, scale, "qty", self.symbol, self.symbol_id)
      return Quantity(scaled, scale, "order_base", self.symbol, self.symbol_id)

    def quote_qty(self, value):
      scale = self.quote_quantity_scale
      scaled = _resolve_quote_qty_scaled(value, scale, "quote_qty", self.symbol, self.symbol_id)
      return Quantity(scaled, scale, "order_quote", self.symbol, self.symbol_id)

  def _market(spec):
    if isinstance(spec, Market):
      return spec
    if not isinstance(spec, dict):
      raise _err(f"market must be a GetSpotConfig pair dict, not {_type_name(spec)}")
    symbol = spec.get("symbol")
    if not isinstance(symbol, str) or not symbol.strip():
      raise _err("market symbol must be a non-empty string")
    return Market(
      symbol,
      _spec_int(spec, "symbol_id", "symbolId", 1, _UINT32_MAX),
      _spec_int(spec, "base_quantity_scale", "baseQuantityScale", 0, _MAX_SCALE, 0),
      _spec_int(spec, "quote_quantity_scale", "quoteQuantityScale", 0, _MAX_SCALE, 0),
    )

  def _lookup(market):
    # (id of a name, name of an ID): the SDK's catalogs, or one market.
    return (
      lambda symbol: market.symbol_id if symbol == market.symbol else None,
      lambda symbol_id: market.symbol if symbol_id == market.symbol_id else None,
    )

  # path: a create's market field, which its handler requires.
  def _resolve_symbol_id(symbol, symbol_id, label, lookup, path=None):
    if symbol_id is not None:
      explicit = _market_id(symbol_id, f"{label} symbol_id")
      if explicit == 0:
        # 0 is a missing symbol_id on the wire: a create's market field answers it.
        message = f"{label} symbol_id must be non-zero when explicitly supplied"
        raise _verr(message, path and _SYMBOL_REQUIRED, path, "required")
      if symbol and lookup is None:
        raise _err(
          f"{label} cannot check {symbol!r} against symbol_id {explicit} without a market; pass one of them, or pass market to check both"
        )
      if symbol:
        canonical, named = lookup[1](explicit), lookup[0](symbol)
        if (canonical is not None and symbol != canonical) or (named is not None and named != explicit):
          raise _err(
            f"{label} symbol mismatch: {symbol!r} does not match symbol_id {explicit}"
            + (f" ({canonical})" if canonical else "")
          )
      return explicit
    if symbol and lookup is not None:
      resolved = lookup[0](symbol)
      if resolved is not None:
        return resolved
    if symbol is None:
      raise _verr(f"{label} requires symbol or symbol_id", path and _SYMBOL_REQUIRED, path, "required")
    # UNKNOWN_SYMBOL only when a catalog was read and has no such pair.
    code = _UNKNOWN_SYMBOL if lookup is not None else None
    raise _err(f"Unknown symbol {symbol!r}; call get_spot_config first or pass symbol_id", code)

  def _symbol_id_for(market, symbol, symbol_id, label, path=None):
    if symbol is None and symbol_id is None:
      return market.symbol_id
    return _resolve_symbol_id(symbol, symbol_id, label, _lookup(market), path)

  def _optional_symbol(symbol, label):
    if symbol is None:
      return None
    if not isinstance(symbol, str):
      raise _err(f"{label} must be a symbol string")
    if not symbol.strip():
      raise _err(f"{label} must not be blank; leave it out to match every market")
    return symbol.strip()

  def _control_symbol_id(symbol, symbol_id, label, lookup):
    symbol = _optional_symbol(symbol, f"{label} symbol")
    if symbol is None and symbol_id is None:
      return 0
    return _resolve_symbol_id(symbol, symbol_id, label, lookup)

  def _bound_market(symbol_id, prices, lookup, label):
    bound = [price for price in prices if _is(price, "price") and price.symbol is not None]
    if not symbol_id or not bound:
      return None
    name = lookup[1](symbol_id) if lookup is not None else None
    if name is None:
      raise _err(
        f"{label} cannot check a price bound to {bound[0].symbol} against symbol_id "
        f"{symbol_id}: the market is not in the catalogs; hydrate catalogs or pass an "
        "unbound price"
      )
    return name

  def _account(request, sub_account_id):
    if sub_account_id is not None:
      request["subaccountId"] = str(_id_to_int(sub_account_id, "sub_account_id", _ACCOUNT))
    return request

  def _host_owned(**values):
    for name in values:
      if values[name] is not None:
        raise _err(f"{name} is assigned by the host; leave it out")

  # A field given in snake_case, camelCase or both, as enc encodes it: each
  # spelling is checked as it would be alone, and two must encode alike. A
  # key set to None counts as absent.
  def _first(data, enc, *names):
    keys = [key for name in names for key in (name, _camel(name)) if data.get(key) is not None]
    values = [enc(data[key]) for key in keys]
    for i in range(1, len(keys)):
      if values[i] != values[0]:
        raise _err(f"{keys[0]} and {keys[i]} differ; pass one")
    return values[0] if keys else None

  # Whether a field is given in either spelling; like _first, a key set to None
  # counts as absent.
  def _has(data, *names):
    return len([key for name in names for key in (name, _camel(name)) if data.get(key) is not None]) > 0

  def _spellings(names):
    return [key for name in names.split() for key in (name, _camel(name))]

  def _reject_unknown(data, allowed, field):
    unknown = [str(key) for key in data if key not in allowed]
    if unknown:
      raise _err(f"{field} has unsupported fields: {', '.join(sorted(unknown))}")

  def _put(target, key, value):
    if value:
      target[key] = value
    return target

  def _camel(name):
    head, *rest = name.split("_")
    return head + "".join([part.capitalize() for part in rest])

  def _price_source(value, field, path, s=0):
    if value is None or value == "":
      return ""
    key = value.strip().lower() if isinstance(value, str) else ""
    if key in ("mark", "mark_price"):
      if s:
        return "MARK_PRICE"
      # MARK_PRICE is a defined value: no field rule names this, so no violation.
      raise _handler(_err(f"{field} mark is not supported on spot markets; use last or index", _SOURCE_UNSUPPORTED))
    if key not in _PRICE_SOURCES:
      message = f"{field} must be last or index"
      raise _verr(message, _SOURCE_UNSUPPORTED, path, "defined_only") if isinstance(value, str) else _err(message)
    return _PRICE_SOURCES[key]

  def _stp_mode(value, path=None, rule=None):
    key = value.lower() if isinstance(value, str) else ""
    if key not in _STP_MODES:
      message = "self_trade_prevention_mode must be expire_taker, expire_maker, expire_both, or decrement"
      raise _label_err(value, message, _INVALID_STP_MODE, path, rule)
    return _STP_MODES[key]

  _CREATE_ORDER_FIELDS = (
    "symbol symbol_id side order_type tif qty max_quote_debit quote_proceeds price sub_account_id "
    "client_order_id post_only expires_at attached_risk market_client_ref_price fee_asset "
    "max_slippage_ticks max_slippage_bps self_trade_prevention_mode display_qty peg"
  ).split()
  _DECIMAL_FIELDS = "qty max_quote_debit quote_proceeds display_qty price market_client_ref_price"

  def _wire_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and (_INT64_MIN <= value <= _UINT64_MAX)

  # The first field of a wrong type, or None.
  def _create_type_error(data):
    for name in ("side", "order_type"):
      if data.get(name) is not None and not isinstance(data[name], str):
        return name
    for name in "symbol tif client_order_id expires_at fee_asset self_trade_prevention_mode".split():
      if data.get(name) is not None and not isinstance(data[name], str):
        return name
    for name in ("symbol_id", "max_slippage_ticks", "max_slippage_bps"):
      if data.get(name) is not None and not _wire_int(data[name]):
        return name
    account = data.get("sub_account_id")
    if account is not None and not isinstance(account, str) and not _wire_int(account):
      return "sub_account_id"
    return None if "post_only" not in data or isinstance(data["post_only"], bool) else "post_only"

  def _normalize_create(data, s=0):
    unknown = sorted([str(key) for key in data if key not in _CREATE_ORDER_FIELDS])
    if unknown:
      raise _err("unsupported create order argument(s): " + ", ".join(unknown))
    _gtd_text(data.get("expires_at"))
    name = _create_type_error(data)
    if name:
      raise _err(f"Invalid orders.create request: {name}")
    if data.get("side") is None:
      _create_head(data, s)
    request = {name: data.get(name) for name in _CREATE_ORDER_FIELDS}
    request["post_only"] = bool(data.get("post_only", False))
    return _refuse_float_amounts(request)

  def _refuse_float_amounts(request):
    for name in _DECIMAL_FIELDS.split():
      if isinstance(request.get(name), float):
        raise _err(f"{name} must be a decimal string, Decimal, or typed scaled value (floats are not allowed)")
    return request

  # The create handler's first checks: the market, the side, the sizing.
  def _create_head(request, s=0):
    symbol, symbol_id, side = request.get("symbol"), request.get("symbol_id"), request.get("side")
    # A batch item without a market is refused too, before its side.
    if symbol is None and symbol_id is None:
      raise _verr("orders.create requires symbol or symbol_id", _SYMBOL_REQUIRED, "order.symbol_id", "required")
    elif s:
      pass
    elif symbol_id is not None and int(symbol_id) == 0:
      raise _verr(_UNRESOLVED, _SYMBOL_REQUIRED, "order.symbol_id", "required")
    elif side is None:
      raise _verr("Invalid orders.create request: side", _INVALID_SIDE, "order.side", "required")
    if side is not None and side not in _SIDES:
      raise _label_err(side, "side must be 'buy' or 'sell'", _INVALID_SIDE, "order.side", "defined")
    sizes = [request[k] for k in ("qty", "max_quote_debit", "quote_proceeds") if request.get(k) is not None]
    if len(sizes) > 1 or not (s or sizes):
      sizing = "orders.create requires exactly one of qty, max_quote_debit or quote_proceeds"
      raise _rule_err(sizing, None if sizes else "order.sizing", "required")
    return sizes

  # s 1: a batch create item, sent as given where the API rejects it alone.
  # A create's OrderIntent. The API answers a batch create item as it answers a
  # create: an item (s 1) sends a mistake the API rejects in it alone, so one it
  # cannot send is refused as the create is, at the create's first mistake. A
  # sizing kind the side cannot take answers only when no later field breaks a
  # rule with a precise code (_after), as the API answers the first precise one.
  def _order_intent(request, quantity_scale=None, quote_quantity_scale=None, now=None, s=0):
    args = request, quantity_scale, quote_quantity_scale, now
    try:
      return _order_build(*args, s)
    except ValueError as exc:
      if s:
        _order_intent(*args)
        raise
      rule = (getattr(exc, "violations", None) or [{}])[0].get("rule_id")
      if getattr(exc, "code", None) != _VALIDATION_ERROR or rule not in ("buy_only", "sell_only"):
        raise
      return _after(exc, _order_build, *args, 0, True)

  # lax: the sizing's side is not checked (_order_intent).
  def _order_build(request, quantity_scale=None, quote_quantity_scale=None, now=None, s=0, lax=False):
    given, request = request, dict(request)
    for k in "side", "order_type", "tif":
      if isinstance(given.get(k), str):
        request[k] = given[k].lower()
    symbol, symbol_id = request.get("symbol"), request.get("symbol_id")
    side, order_type, tif = request.get("side"), request.get("order_type"), request.get("tif")
    # The create handler's order: the market, the side, the sizing, the IDs and labels, the execution, then the
    # price. A label naming nothing (any case, untrimmed) has no wire form: it is refused where it is read.
    sizes = _create_head(request, s)
    if order_type is not None and order_type not in _ORDER_TYPES:
      raise _label_err(order_type, "order_type must be 'limit' or 'market'", _INVALID_ORDER_TYPE)
    if tif is not None and tif not in _TIFS:
      raise _label_err(tif, f"tif must be one of '{_TIF_VALUES}'", _INVALID_TIF)
    qty, debit, proceeds = [request.get(k) for k in ("qty", "max_quote_debit", "quote_proceeds")]
    is_ioc = order_type == "market" or (tif or "gtc") == "ioc"
    intent = {"side": _SIDES.get(side, 0)}
    # Without a market, an item is sent only as symbol_id 0, its base amounts
    # given scaled: a symbol name, a quote amount or a decimal is refused.
    if s and not symbol_id:
      shown = [v for v in (qty, request.get("display_qty")) if v is not None and not _is(v, "quantity")]
      if symbol or symbol_id is None or debit is not None or proceeds is not None or shown:
        _create_head(request)
        raise _err(_UNRESOLVED)
    if qty is not None:
      scale = _codec_scale(qty, quantity_scale)
      path = "order.base_qty_scaled"
      intent["baseQtyScaled"] = str(
        _order_amount(
          _QTY_STEP_SIZE, _BAD_QTY, path, "qty", qty, _sv, s, _resolve_qty_scaled, qty, scale, "qty", symbol, symbol_id
        )
      )
    elif sizes:
      field = "max_quote_debit" if debit is not None else "quote_proceeds"
      if quote_quantity_scale is None:
        raise _err(
          f"quote quantity scale is required for {field}; await client.wait_for_catalogs() or pass quote_quantity_scale"
        )
      amount = debit if debit is not None else proceeds
      scaled = _order_size(
        _BAD_QTY,
        f"order.{field}_scaled",
        field,
        amount,
        _sv,
        s,
        _resolve_quote_qty_scaled,
        amount,
        quote_quantity_scale,
        field,
        symbol,
        symbol_id,
      )
      intent["maxQuoteDebitScaled" if debit is not None else "quoteProceedsScaled"] = str(scaled)
      # A positive amount, then its side.
      want = "buy" if debit is not None else "sell"
      eligible = f"{field} is only valid for {want} market or limit IOC orders"
      if side != want and not (s or lax):
        raise _rule_err(eligible, f"order.{field}_scaled", want + "_only")
    if symbol_id is None:
      raise _err(_UNRESOLVED)
    intent["symbolId"] = int(symbol_id or 0)
    client_id = request.get("client_order_id")
    # A batch item sends a non-blank ID as given, for the API to answer.
    if not (s and isinstance(client_id, str) and client_id.strip()):
      client_id = _optional_client_id(client_id, path="order.client_order_id", rule="format")
      for prefix, orders in {"trg:": "a trigger places", "liq:": "the exchange places to liquidate an account"}.items():
        if client_id and client_id.startswith(prefix):
          message = f"client_order_id must not start with '{prefix}': the API reserves it for the orders {orders}"
          raise _verr(message, _INVALID_CLIENT_ORDER_ID, "order.client_order_id", "reserved_prefix")
    _put(intent, "clientOrderId", client_id)
    fee_asset = request.get("fee_asset")
    if fee_asset is not None:
      fee_asset = fee_asset.lower()
      if fee_asset not in _FEE_ASSETS:
        raise _verr("fee_asset must be quote or base", _INVALID_FEE_ASSET, "order.fee_asset", "defined")
      if side == "sell" and fee_asset != "quote" and not s:
        message = "sell orders must use fee_asset=quote"
        raise _verr(message, _FEE_ASSET_NOT_ALLOWED, "order.fee_asset", "sell_quote_only")
      intent["feeAsset"] = _FEE_ASSETS[fee_asset]
    if request.get("self_trade_prevention_mode") is not None:
      stp = request["self_trade_prevention_mode"]
      intent["selfTradePreventionMode"] = _stp_mode(stp, "order.self_trade_prevention_mode", "defined")
    # After the precise codes above: the API only falls back to no_attached_risk.
    if proceeds is not None and request.get("attached_risk") is not None and not s:
      raise _rule_err("quote proceeds sizing cannot carry attached risk", f"order.{field}_scaled", "no_attached_risk")
    # The execution, a missing one first, its expiry and display, then quote sizing's time in force, before the price.
    if order_type is None:
      held = [k for k in "price tif display_qty market_client_ref_price max_slippage_ticks max_slippage_bps".split()]
      if (
        not s
        or request.get("post_only")
        or (request.get("expires_at") or "").strip()
        or [k for k in held if request.get(k) is not None]
      ):
        raise _rule_err("Invalid orders.create request: order_type", "order.execution", "required")
      # Sent without an execution, which the API rejects before the rest.
      _put(intent, "peg", _static_peg(request.get("peg"), s))
      return _put(intent, "attachedRisk", _risk_policy(request.get("attached_risk"), symbol, side, s=s))
    value, limit_tif = request.get("display_qty"), order_type == "limit" and (tif or "gtc")
    if limit_tif == "gtd":
      _gtd_expire_at(request.get("expires_at"), now, s)
    # The API only falls back to it: a precise refusal after it answers instead.
    shown = limit_tif in ("gtc", "gtd") and _below_zero(value)
    shown = shown and _rule_err(
      "display_qty must be non-negative", f"order.limit_{limit_tif}.display_qty_scaled", "non_negative"
    )
    if qty is None and not (is_ioc or s):
      raise shown or _rule_err(eligible, f"order.{field}_scaled", "ioc_only")
    price, price_ticks = request.get("price"), None
    if price is not None:
      # A market order takes no price, whatever its value: refused before it is read.
      if order_type == "market":
        raise _err("price is not valid for market orders; use market_client_ref_price for a reservation reference")
      execution = {"gtd": "limit_gtd", "ioc": "limit_ioc", "fok": "limit_fok"}.get(tif, "limit_gtc")
      path = f"order.{execution}.price_ticks"
      price_ticks = _order_amount(
        _PRICE_TICK_SIZE, _BAD_PRICE, path, "price", price, _resolve_price_ticks, price, "price", symbol, not s
      )
    tif = tif or "gtc"
    expires_at = request.get("expires_at")
    _gtd_text(expires_at)
    if expires_at and tif != "gtd":
      raise _err("expires_at is only valid for limit GTD orders", _INVALID_TIF)
    display = 0 if shown else _display_qty_scaled(request, tif, quantity_scale)
    peg = _static_peg(request.get("peg"), s)
    if peg is not None:
      if order_type == "market" and not s:
        raise _peg_err("peg is only valid for limit orders: a market order cannot carry a peg")
      if (debit is not None or proceeds is not None) and not s:
        raise _peg_err(
          "peg is only valid with qty: quote sizing (max_quote_debit or quote_proceeds) cannot carry a peg"
        )
      intent["peg"] = peg
    post_only = request.get("post_only")
    slip_ticks, slip_bps = request.get("max_slippage_ticks"), request.get("max_slippage_bps")
    name = "market_client_ref_price"
    ref = request.get(name)
    if order_type == "market":
      # The only market execution is market_ioc; another tif is refused.
      if request.get("tif") not in (None, "ioc"):
        raise _err(f"tif='{given['tif']}' is only valid for limit orders", _INVALID_TIF)
      if post_only:
        raise _err("post_only is only valid for limit GTC or GTD orders", _POST_ONLY_LIMIT_ONLY)
      market = {}
      if ref is not None:
        ticks = 0 if _negative(ref) else _resolve_price_ticks(ref, name, symbol)
        if ticks < 1:
          raise _verr(f"{name} must be positive", _BAD_PRICE, "order.market_ioc.client_ref_price_ticks", "positive")
        market["clientRefPriceTicks"] = str(ticks)
      if slip_ticks is not None and slip_bps is not None:
        raise _err("market_ioc allows at most one of max_slippage_ticks or max_slippage_bps", _SLIPPAGE_BOUNDS_CONFLICT)
      # Out of range, either is MAX_SLIPPAGE_INVALID; one that is not an integer is refused as such.
      path = "order.market_ioc.max_slippage_"
      if slip_ticks is not None:
        slip = "max_slippage_ticks"
        ticks = _when(_MAX_SLIPPAGE_INVALID, path + "ticks", "positive", _sv, s, _tick_count, slip_ticks, slip)
        market["maxSlippageTicks"] = str(ticks)
      elif slip_bps is not None:
        most = _max_slippage_bps_for_side(side)
        market["maxSlippageBps"] = _when(
          _MAX_SLIPPAGE_INVALID, path + "bps", "range", _sv, s, _bps, slip_bps, "max_slippage_bps", False, most
        )
      intent["marketIoc"] = market
    else:
      if slip_ticks is not None or slip_bps is not None:
        raise _err("max_slippage_ticks and max_slippage_bps are only valid for market orders")
      if ref is not None:
        raise _err(f"{name} is only valid for market orders")
      if price_ticks is None and not s:
        raise _verr("limit orders require price", _BAD_PRICE, f"order.limit_{tif}.price_ticks", "positive")
      body = {"priceTicks": str(price_ticks or 0)}
      if tif in ("gtc", "gtd"):
        _put(body, "postOnly", bool(post_only))
        if tif == "gtd":
          _put(body, "expireAt", _gtd_expire_at(expires_at, now, s))
        _put(body, "displayQtyScaled", str(display) if display else "")
      elif post_only:
        raise _err("post_only is only valid for limit GTC or GTD orders", _INVALID_ORDER_FLAGS)
      intent["limit" + tif.capitalize()] = body
    risk = _risk_policy(request.get("attached_risk"), symbol, side, s=s)
    if risk is not None:
      if peg is not None and not s:
        raise _peg_err("peg cannot be combined with attached_risk")
      intent["attachedRisk"] = risk
    if shown:
      raise shown
    return intent

  # A Decimal or decimal string below zero ("-0" is zero).
  def _below_zero(v):
    v = format(v, "f") if isinstance(v, _Decimal) else isinstance(v, str) and v.isascii() and v.strip()
    return bool(v and _re.match(r"-(?=[0-9.]*[1-9])[0-9]+(\.[0-9]+)?$", v))

  def _display_qty_scaled(request, tif, quantity_scale):
    value = request.get("display_qty")
    if value is None:
      return 0
    if request.get("order_type") != "limit" or tif not in ("gtc", "gtd"):
      raise _err(
        "display_qty is only valid for limit GTC or GTD orders: market, IOC and FOK orders have no display",
        _ICEBERG_NOT_ALLOWED,
      )
    scale = _codec_scale(value, quantity_scale)
    symbol, symbol_id = request.get("symbol"), request.get("symbol_id")
    return _coded(
      None, _resolve_qty_scaled, value, scale, "display_qty", symbol, symbol_id, fine=_ICEBERG_DISPLAY_INVALID
    )

  def _static_peg(value, s=0):
    if value is None:
      return None
    if not isinstance(value, dict):
      raise _err("peg must be an OrderPeg or a dict")
    _reject_unknown(value, _spellings("reference offset_increments"), "peg")
    if "reference" not in value:
      raise _peg_err("peg requires reference ('best_bid' or 'best_ask')")
    reference = value["reference"]
    key = reference.strip().lower() if isinstance(reference, str) else ""
    if key not in _PEG_REFERENCES:
      message = f"peg reference must be 'best_bid' or 'best_ask' (got {reference!r})"
      raise _peg_err(message) if isinstance(reference, str) else _err(message)
    offset = _first(value, _peg_offset, "offset_increments")
    return _put({"reference": _PEG_REFERENCES[key]}, "offsetIncrements", str(offset) if offset else "")

  def _peg_err(message):
    return _verr(message, _INVALID_PEG, "order.peg", "combination")

  def _peg_offset(offset):
    if isinstance(offset, bool) or not isinstance(offset, int):
      raise _err("peg offset_increments must be an integer")
    if not _INT64_MIN <= offset <= _INT64_MAX:
      raise _err("peg offset_increments is outside int64 range")
    return _int(offset)

  _RISK_POLICY_KEYS = "take_profit stop_loss trailing_stop oco"
  _RISK_LEG_KEYS = "trigger_price order_type limit_price trigger_price_source trigger_price_ticks child"
  # distance_ticks and distance_bps have no camelCase spelling.
  _TRAILING_STOP_KEYS = (
    "trailing_distance_ticks trailing_distance_bps max_slippage_ticks max_slippage_bps activation_price "
    "activation_price_ticks limit_price limit_price_ticks order_type trigger_price_source"
  )

  def _exit_price(value, field, symbol, path, positive=True):
    return _grid(_PRICE_TICK_SIZE, path, _resolve_price_ticks, value, field, symbol, positive)

  # The ticks of a price given as name (a decimal) or name_ticks, not both; None
  # when neither is given.
  # The rule a leg's price not positive breaks at path: the create handler's on a
  # create's leg, request validation's on a modify's or an OCO's.
  def _leg_rule(path):
    return "int64.gt" if "new_" in path or path[:4] == "oco." else "positive"

  # One not positive names its field (_leg_rule).
  def _price_ticks(data, name, field, symbol, path, code, s=0):
    if _has(data, name) and _has(data, name + "_ticks"):
      raise _err(f"{field} accepts {name} or {name}_ticks, not both")
    at, rule = f"{path}.{name}_ticks", _leg_rule(path)
    ticks = _first(
      data, lambda v: _ruled(at, rule, _coded, code, _exit_price, v, f"{field}.{name}", symbol, at, s != 1), name
    )
    if ticks is None:
      ticks = _first(
        data, lambda v: _ruled(at, rule, _coded, code, _sv, s, _tick_count, v, f"{field}.{name}_ticks"), name + "_ticks"
      )
    return ticks

  def _child_kind(order_type, field):
    label = str(order_type).strip().lower()
    if label in ("market", "market_ioc", "limit", "limit_gtc"):
      return "market" if label[0] == "m" else "limit"
    raise _label_err(
      order_type, f"{field} order_type must be 'market' or 'limit' (got {order_type!r})", _INVALID_ORDER_TYPE
    )

  def _risk_child_friendly(data, field, symbol, path, price_code, s=0):
    if (_first(data, lambda v: _child_kind(v, field), "order_type") or "market") == "market":
      if _has(data, "limit_price"):
        raise _err(f"{field} MARKET child must not set limit_price")
      return {"marketIoc": {}}
    rule, path = _leg_rule(path), f"{path}.child.limit_gtc.price_ticks"
    ticks = _first(
      data,
      lambda v: _ruled(path, rule, _coded, price_code, _exit_price, v, f"{field}.limit_price", symbol, path, s != 1),
      "limit_price",
    )
    if ticks is None:
      # Sent as 0, which the API refuses at the child's price.
      raise _verr(f"{field} LIMIT child requires limit_price", price_code, path, rule)
    return {"limitGtc": {"priceTicks": str(ticks)}}

  def _risk_child(child, field, symbol, path, price_code, s=0):
    if not isinstance(child, dict):
      raise _err(f"{field}.child must be an object")
    if "execution" in child:
      raise _err(
        f"{field}.child.execution is not a wire field; set child.market_ioc "
        "or child.limit_gtc (limit_ioc and limit_fok are not attached-risk children)"
      )
    _reject_unknown(child, _spellings("market_ioc limit_gtc"), f"{field}.child")
    has_market, has_limit = _has(child, "market_ioc"), _has(child, "limit_gtc")
    if has_market == has_limit:
      message = f"{field}.child must set exactly one of market_ioc or limit_gtc"
      raise _err(message) if has_market else _rule_err(message, f"{path}.child.execution", "required")

    def limit_gtc(limit):
      if not isinstance(limit, dict):
        raise _err(f"{field}.child.limit_gtc must be an object")
      _reject_unknown(limit, _spellings("price_ticks price"), f"{field}.child.limit_gtc")
      ticks = _price_ticks(limit, "price", f"{field}.child.limit_gtc", symbol, f"{path}.child.limit_gtc", price_code, s)
      if ticks is None:
        at = f"{path}.child.limit_gtc.price_ticks"
        raise _verr(f"{field} LIMIT child requires limit_price", price_code, at, _leg_rule(path))
      return {"limitGtc": {"priceTicks": str(ticks)}}

    def market_ioc(market):
      if market != {}:
        if not isinstance(market, dict):
          raise _err(f"{field}.child.market_ioc must be an object")
        raise _err(f"{field}.child.market_ioc does not accept extra fields")
      return {"marketIoc": {}}

    return _first(child, limit_gtc, "limit_gtc") if has_limit else _first(child, market_ioc, "market_ioc")

  # path: the leg's, which carries the source.
  def _source(data, field, path, s=0):
    name = ".trigger_price_source"
    return _first(data, lambda v: _price_source(v, field + name, path + name, s), "trigger_price_source")

  def _risk_leg(data, field, symbol, risk_field, trigger_code, limit_code, s=0):
    if not isinstance(data, dict):
      raise _err(f"{field} must be an object")
    _reject_unknown(data, _spellings(_RISK_LEG_KEYS), field)
    path = f"{risk_field}.{field}"
    ticks = _price_ticks(data, "trigger_price", field, symbol, path, trigger_code, s)
    if ticks is None:
      # Left out, it is 0 on the wire, which its field refuses.
      raise _verr(f"{field} requires trigger_price", trigger_code, f"{path}.trigger_price_ticks", _leg_rule(path))
    child = data.get("child")
    if child is not None and _has(data, "order_type", "limit_price"):
      raise _err(f"{field} accepts friendly order_type/limit_price or child, not both")
    if child is not None:
      child = _risk_child(child, field, symbol, path, limit_code, s)
    else:
      child = _risk_child_friendly(data, field, symbol, path, limit_code, s)
    # The source, the leg's last field, after its child.
    source = _source(data, field, path, s)
    return _put({"triggerPriceTicks": str(ticks), "child": child}, "triggerPriceSource", source)

  def _trailing_stop(data, symbol, risk_field, side, s=0):
    field = "attached_risk.trailing_stop"
    if not isinstance(data, dict):
      raise _err(f"{field} must be an object")
    _reject_unknown(data, _spellings(_TRAILING_STOP_KEYS) + ["distance_ticks", "distance_bps"], field)
    if _has(data, "order_type"):
      raise _err(
        "attached trailing_stop takes no order_type: its child is a limit IOC at "
        "limit_price when the order sells, and a market order when it buys"
      )
    by_ticks = _has(data, "trailing_distance_ticks", "distance_ticks")
    by_bps = _has(data, "trailing_distance_bps", "distance_bps")
    # A create's field, whose violation names the create handler's rule; a modify's, none.
    def at(name):
      return None if "new_" in risk_field else f"{risk_field}.trailing_stop.{name}"

    if by_ticks == by_bps:
      if by_ticks:
        raise _err("trailing_stop requires exactly one of trailing_distance_ticks or trailing_distance_bps")
      if not s:
        message = "trailing_stop requires trailing_distance_ticks or trailing_distance_bps"
        raise _verr(message, _TRAILING_DISTANCE_INVALID, at("trailing_distance"), "required")
    stop = {}
    # A refused value carries the code a standalone trailing stop answers.
    if by_ticks:
      name = "trailing_distance_ticks"
      stop["trailingDistanceTicks"] = _first(
        data,
        lambda v: str(_ruled(at(name), "positive", _coded, _TRAILING_DISTANCE_INVALID, _sv, s, _tick_count, v, name)),
        name,
        "distance_ticks",
      )
    elif by_bps:
      name = "trailing_distance_bps"
      stop["trailingDistanceBps"] = _first(
        data,
        lambda v: _ruled(at(name), "range", _coded, _TRAILING_DISTANCE_INVALID, _sv, s, _bps, v, name),
        name,
        "distance_bps",
      )
    if _has(data, "max_slippage_ticks") and _has(data, "max_slippage_bps"):
      raise _err(
        "trailing_stop allows at most one of max_slippage_ticks or max_slippage_bps", _SLIPPAGE_BOUNDS_CONFLICT
      )
    name = "max_slippage_ticks"
    slip = _first(
      data,
      lambda v: str(_ruled(at(name), "positive", _coded, _SLIPPAGE_TICKS_INVALID, _sv, s, _tick_count, v, name)),
      name,
    )
    _put(stop, "maxSlippageTicks", slip)
    name = "max_slippage_bps"
    bps = _first(data, lambda v: _ruled(at(name), "range", _slippage_bps, v, _MAX_SELL_BPS, False, True, s), name)
    if bps is not None:
      stop["maxSlippageBps"] = bps
    if _has(data, "activation_price") and _has(data, "activation_price_ticks"):
      raise _err("trailing_stop accepts activation_price or activation_price_ticks, not both")
    path = f"{risk_field}.trailing_stop.activation_price_ticks"

    # A negative activation price, in name's spelling, which the create handler names non_negative.
    def floor(v, name="activation_price"):
      if _negative(v) or type(v) is int and v < 0:
        message = f"{field}.{name} must be non-negative"
        raise _verr(message, _ACTIVATION_PRICE_INVALID, at("activation_price_ticks"), "non_negative")
      return v

    def activation(t):
      a = _first(
        data,
        lambda v: _coded(
          _ACTIVATION_PRICE_INVALID, _sv, t, _exit_price, floor(v), f"{field}.activation_price", symbol, path
        ),
        "activation_price",
      )
      if a is None:
        a = _first(
          data,
          lambda v: _coded(
            _ACTIVATION_PRICE_INVALID,
            _sv,
            t,
            _tick_count,
            v if t else floor(v, "activation_price_ticks"),
            "activation_price_ticks",
          ),
          "activation_price_ticks",
        )
      return a

    # A batch create item's negative one is sent; 0 on the wire is none, so refused.
    active = activation(s)
    if active == 0:
      activation(0)
    active = active or 0
    _put(stop, "activationPriceTicks", str(active) if active else "")
    # The source, in field order: after the activation price, before the limit price.
    _put(stop, "triggerPriceSource", _source(data, field, f"{risk_field}.trailing_stop", s))
    # The most a buy-back exit pays per unit. One that parses is refused on a
    # buying order; the order's side decides how one that is not positive is.
    if _has(data, "limit_price") and _has(data, "limit_price_ticks"):
      raise _err("trailing_stop accepts limit_price or limit_price_ticks, not both")
    path = f"{risk_field}.trailing_stop.limit_price_ticks"

    def maximum(value, name):
      label = f"{field}.{name}"
      if name == "limit_price":
        most = _signed_ticks(value, _exit_price, label, symbol, path, False)
      elif s == 1:
        most = _sv(s, _tick_count, _small_int(value, label), label, True)
      else:
        most = _signed_ticks(_small_int(value, label), _tick_count, label, True)
      # A batch create item's is sent as given, but 0, which the wire reads as
      # none, and a signed decimal, which is malformed: those keep their codes.
      if s == 1 and most and (most > 0 or name != "limit_price" or _is(value, "price")):
        return most
      # On a buy parent a 0 is no maximum, as the API reads it; a signed decimal stays malformed.
      signed = isinstance(value, (str, _Decimal)) and str(value).strip()[:1] == "-"
      if s == 1 and side == "buy" and not most and not (name == "limit_price" and signed):
        return None
      # Below zero is a bad price on every order operation, then the side's rule.
      if most < 0 and (side or s != 1):
        raise _verr(f"{label} must be positive", _BAD_PRICE, path, "positive")
      if side == "buy":
        raise _verr(f"{field}.limit_price must be unset when the order buys", _SELL_TAKES_NO_LIMIT, path, "sell_unset")
      # Without the order's side (modify, batch replace) a 0 is no maximum: the API applies the side rule.
      if not side and s != 1 and not most:
        return None
      if most <= 0:
        raise _verr(f"{label} must be positive", _BUY_REQUIRES_LIMIT, path, "buy_required")
      return most

    most = _first(data, lambda v: maximum(v, "limit_price"), "limit_price")
    if most is None:
      most = _first(data, lambda v: maximum(v, "limit_price_ticks"), "limit_price_ticks")
    if most is None:
      if side == "sell" and s != 1:
        raise _verr(
          f"{field}.limit_price is required when the order sells: the trailing stop buys back and pays at most this price",
          _BUY_REQUIRES_LIMIT,
          path,
          "buy_required",
        )
      return stop
    if active > most and s != 1:
      raise _verr(f"{field}.limit_price must be at least activation_price", _BAD_PRICE, path, "buy_at_least_activation")
    stop["limitPriceTicks"] = str(most)
    return stop

  def _risk_policy(data, symbol=None, side=None, risk_field="order.attached_risk", s=0):
    if data is None:
      return None
    if not isinstance(data, dict):
      raise _err("attached_risk must be an object or AttachedRisk")
    if not data:
      # Never dropped: the call would succeed and leave the legs as they were.
      # A batch item's names its field alone; the batch names the item (items[i]: ...).
      field = "new_attached_risk" if "[" in risk_field else "attached_risk"
      message = field + " requires take_profit and/or a stop leg"
      if risk_field.endswith("new_attached_risk"):
        message += "; to remove the order's attached risk, pass clear_attached_risk=True"
      raise _err(message)
    _reject_unknown(data, _spellings(_RISK_POLICY_KEYS), "attached_risk")
    take_profit, stop_loss, trailing = _has(data, "take_profit"), _has(data, "stop_loss"), _has(data, "trailing_stop")
    if stop_loss and trailing:
      raise _err("attached_risk allows at most one of stop_loss or trailing_stop")
    if not (take_profit or stop_loss or trailing):
      raise _err("attached_risk requires take_profit and/or a stop leg")
    risk, shape = {}, None
    oco = data.get("oco")
    if oco is not None:
      if not isinstance(oco, bool):
        raise _err("attached_risk.oco must be a boolean")
      if oco and not (take_profit and (stop_loss or trailing)) and s != 1:
        message = "oco requires take_profit and exactly one stop leg (stop_loss or trailing_stop)"
        if risk_field.endswith("new_attached_risk"):
          raise _rule_err(message, risk_field, "risk_policy.oco_requires_tp_and_one_stop")
        # oco, the policy's last field, is a create's last to answer.
        shape = _rule_err(message, risk_field + ".oco", "oco_legs")
      _put(risk, "oco", oco)

    def leg(key):
      return _first(data, lambda v: _risk_leg(v, key, symbol, risk_field, _TRIGGER_PRICE_INVALID, _BAD_PRICE, s), key)

    _put(risk, "takeProfit", leg("take_profit"))
    _put(risk, "stopLoss", leg("stop_loss"))
    trailing = _first(data, lambda v: _trailing_stop(v, symbol, risk_field, side, s), "trailing_stop")
    if trailing is not None:
      risk["trailingStop"] = trailing
    if shape:
      raise shape
    return risk

  # s 2: a batch replace item, which sends what the API's handler rejects alone.
  def _replacement_risk(new_attached_risk, clear_attached_risk, symbol, risk_field="new_attached_risk", s=0):
    # risk_field is the path violations name: the field alone for a modify,
    # under the item's index (items[i].new_attached_risk) for a batch item.
    if not isinstance(clear_attached_risk, bool):
      raise _err("clear_attached_risk must be a bool")
    if clear_attached_risk:
      if new_attached_risk is not None:
        raise _err("pass new_attached_risk or clear_attached_risk=True, not both")
      return {}
    # No side here: the server applies the trailing stop's side rule.
    return _risk_policy(new_attached_risk, symbol, None, risk_field, s)

  @_dataclass(frozen=True)
  class OrderId:
    """An exchange-assigned order ID (public ID ``ord_`` and base58, or int)."""

    value: str | int
    _polyester_kind = "order_id"

  @_dataclass(frozen=True)
  class ClientOrderId:
    """A caller-supplied client order ID."""

    value: str
    _polyester_kind = "client_order_id"

  # missing: the server's (path, rule) for no key, if any.
  def _require_order_key(key, op, missing=(None, None)):
    if _is(key, "order_id"):
      if key.value is None or isinstance(key.value, str) and not key.value.strip():
        raise _label_err(key.value, f"{op} requires a non-empty OrderId", _INVALID_ORDER_ID)
      return key
    if _is(key, "client_order_id"):
      if not _str(key.value, "client_order_id").strip():
        # A cancel's own rule (one key) refuses a blank one; under a oneof, its min_len.
        path, rule = missing if missing[1] != "required" else ("client_order_id", "string.min_len")
        message = f"{op} requires a non-empty ClientOrderId"
        raise _err(message, _INVALID_CLIENT_ORDER_ID, path is not None and [_violation(path, rule, message)] or None)
      return key
    path, rule = missing if key is None else (None, None)
    message = f"{op} requires an OrderKey (OrderId or ClientOrderId)"
    if rule == "required":
      raise _err(
        message,
        _VALIDATION_ERROR,
        [{"field_path": path, "rule_id": rule, "message": "exactly one field is required in oneof"}],
      )
    raise _rule_err(message, path, rule)

  def _order_key(key, op, missing=(None, None)):
    key = _require_order_key(key, op, missing)
    if _is(key, "order_id"):
      # An ID of another type is refused as such, with no code.
      typed = isinstance(key.value, (int, str)) and not isinstance(key.value, bool)
      return {"orderId": str(_coded(_INVALID_ORDER_ID if typed else None, _id_to_int, key.value, "order_id", _ORDER))}
    return {"clientOrderId": _required_client_id(key.value, "client_order_id")}

  # prefix: a batch item's path (items[i].), which names the violation, not the message.
  def _non_positive_error(field, prefix=""):
    kept = "price" if field.endswith("new_price") else "quantity"
    path = prefix + field + ("_ticks" if kept == "price" else "_scaled")
    return _rule_err(f"{field} must be positive; leave it None to keep the order's {kept}", path, "int64.gt")

  def _refuse_non_positive(value, field, prefix=""):
    if isinstance(value, bool):
      return
    number = value
    if isinstance(value, str):
      try:
        number = _Decimal(value.strip())
      except _InvalidOperation:
        return
    if not isinstance(number, (int, float, _Decimal)):
      return
    try:
      non_positive = number <= 0
    except _InvalidOperation:  # Decimal NaN
      return
    if non_positive:
      raise _non_positive_error(field, prefix)

  def _positive(resolved, field, prefix=""):
    if resolved <= 0:
      raise _non_positive_error(field, prefix)
    return resolved

  # prefix: a batch item's path (items[i].) in its violations, or none.
  def _new_price_ticks(value, symbol, prefix=""):
    field = "new_price"
    _refuse_non_positive(value, field, prefix)
    ticks = _grid(_PRICE_TICK_SIZE, prefix + "new_price_ticks", _resolve_price_ticks, value, field, symbol)
    return _positive(ticks, field, prefix)

  def _new_qty_scaled(value, quantity_scale, symbol, symbol_id, prefix=""):
    field = "new_qty"
    _refuse_non_positive(value, field, prefix)
    scale = _codec_scale(value, quantity_scale)
    scaled = _grid(
      _QTY_STEP_SIZE, prefix + "new_qty_scaled", _resolve_qty_scaled, value, scale, field, symbol, symbol_id
    )
    return _positive(scaled, field, prefix)

  # A modify's first refusals in request validation's order (its rule, then its
  # key, before its request_id and fields); the key's wire form.
  def _modify_head(key, new_price, new_qty, new_attached_risk, clear_attached_risk):
    if new_price is None and new_qty is None and new_attached_risk is None and clear_attached_risk is False:
      message = "modify requires new_price, new_qty, new_attached_risk, and/or clear_attached_risk"
      raise _rule_err(message, "", "modify_order.patch_required")
    return _order_key(key, "modify", ("key", "required"))

  def _modify_order(
    symbol,
    symbol_id,
    key,
    sub_account_id=None,
    request_id=None,
    new_price=None,
    new_qty=None,
    new_attached_risk=None,
    behavior=None,
    new_client_order_id=None,
    quantity_scale=None,
    clear_attached_risk=False,
  ):
    head = _modify_head(key, new_price, new_qty, new_attached_risk, clear_attached_risk)
    request = _put({}, "requestId", _request_id(request_id))
    request.update(head)
    if new_price is not None:
      request["newPriceTicks"] = str(_new_price_ticks(new_price, symbol))
    if new_qty is not None:
      request["newQtyScaled"] = str(_new_qty_scaled(new_qty, quantity_scale, symbol, symbol_id))
    risk = _replacement_risk(new_attached_risk, clear_attached_risk, symbol)
    if behavior is not None:
      name = behavior.lower() if isinstance(behavior, str) else ""
      if name not in _MODIFY_BEHAVIORS:
        raise _label_err(
          behavior, "behavior must be amend_or_replace, amend_only, or replace_only", _INVALID_MODIFY_BEHAVIOR
        )
      request["behavior"] = _MODIFY_BEHAVIORS[name]
    _put(request, "newClientOrderId", _optional_client_id(new_client_order_id, "new_client_order_id"))
    if symbol_id <= 0:
      raise _rule_err("modify requires a resolved symbol_id", "symbol_id" if symbol_id == 0 else None, "uint32.gt")
    request["symbolId"] = int(symbol_id)
    # The handler's sub-account, after request validation.
    _account(request, sub_account_id)
    if risk is not None:
      request["newAttachedRisk"] = risk
    return request

  def _trigger_type_key(trigger_type):
    key = trigger_type.lower().replace("-", "_") if isinstance(trigger_type, str) else ""
    if key not in _TRIGGER_TYPES:
      message = "trigger_type must be stop_loss, take_profit, trailing_stop, twap, ladder, or pov"
      raise _label_err(trigger_type, message, _INVALID_TRIGGER_TYPE)
    return key

  def _market_slippage(slip_ticks, slip_bps, max_bps, path=None):
    market = {}
    if slip_ticks is not None:
      market["maxSlippageTicks"] = str(_coded(_SLIPPAGE_TICKS_INVALID, _tick_count, slip_ticks, "max_slippage_ticks"))
    elif slip_bps is not None:
      market["maxSlippageBps"] = _slippage_bps(slip_bps, max_bps, path=path)
    return market

  def _child_price(limit_price, symbol, path=None):
    ticks = _fine(_BAD_PRICE, path, _resolve_price_ticks, limit_price, "limit_price", symbol, True)
    return {"priceTicks": str(ticks)}

  def _conditional_child(side, order_type, tif, limit_price, post_only, symbol, slip_ticks, slip_bps, at):
    if order_type == "market":
      if post_only:
        raise _err("post_only is only valid for limit GTC executions", _INVALID_ORDER_FLAGS)
      if slip_ticks is not None and slip_bps is not None:
        raise _err(
          "a market child allows at most one of max_slippage_ticks or max_slippage_bps", _SLIPPAGE_BOUNDS_CONFLICT
        )
      most, path = _max_slippage_bps_for_side(side), f"{at}.market_ioc.max_slippage_bps"
      return {"marketIoc": _market_slippage(slip_ticks, slip_bps, most, path)}
    if slip_ticks is not None or slip_bps is not None:
      raise _err(
        "max_slippage_ticks and max_slippage_bps apply to a market child only; "
        "a limit child is capped by its limit price"
      )
    t = tif.lower() if isinstance(tif, str) else ""
    path = f"{at}.limit_{t}.price_ticks" if t in ("gtc", "ioc", "fok") else None
    body = _child_price(limit_price, symbol, path) if limit_price is not None else {}
    tif = tif.lower()
    if tif not in ("gtc", "ioc", "fok"):
      raise _err("tif must be one of 'gtc', 'ioc', or 'fok'", _INVALID_TIF)
    if post_only:
      if tif != "gtc":
        raise _err("post_only is only valid for limit GTC executions", _INVALID_ORDER_FLAGS)
      body["postOnly"] = True
    return {"limit" + tif.capitalize(): body}

  def _trigger_request(
    symbol,
    symbol_id,
    trigger_type,
    side,
    qty,
    quantity_scale,
    trigger_price=None,
    order_type=None,
    limit_price=None,
    trigger_price_source=None,
    tif=None,
    sub_account_id=None,
    client_trigger_id=None,
    post_only=False,
    fee_asset=None,
    self_trade_prevention_mode=None,
    trailing_distance_ticks=None,
    trailing_distance_bps=None,
    activation_price=None,
    max_slippage_ticks=None,
    max_slippage_bps=None,
    twap_duration_ms=None,
    twap_slice_interval_ms=None,
    jitter_enabled=None,
    slice_size_variance_bps=None,
    ladder_price_min=None,
    ladder_price_max=None,
    ladder_levels=None,
    ladder_distribution=None,
    pov_participation_rate_bps=None,
    pov_duration_ms=None,
    ladder_prices=None,
    ladder_ratio_bps=None,
    ladder_weights_bps=None,
  ):
    kind = _trigger_type_key(trigger_type)
    label, side = side, side.lower() if isinstance(side, str) else ""
    if side not in ("buy", "sell"):
      if label is None and kind == "pov":
        raise _verr("side must be buy or sell", _INVALID_SIDE, "trigger.pov.side", "required")
      raise _label_err(label, "side must be buy or sell", _INVALID_SIDE, f"trigger.{kind}.side", "enum.defined_only")
    if order_type is not None and not isinstance(order_type, str):
      raise _err("order_type must be limit or market")
    if kind in ("ladder", "pov"):
      # A ladder places limit GTC orders only, a pov limit IOC: any other type is refused.
      if order_type is not None and order_type.lower() != "limit":
        raise _err(
          f"order_type={order_type!r} does not apply to a {kind}: a {kind} places "
          f"limit {'IOC' if kind == 'pov' else 'GTC'} orders only; pass order_type='limit' or leave it out"
        )
      child_type = "limit"
    else:
      # Left out, a stop, trailing stop or TWAP child is a market order.
      child_type = (order_type if order_type is not None else "market").lower()
    if child_type not in ("limit", "market"):
      raise _err("order_type must be limit or market", _INVALID_ORDER_TYPE)
    # Another strategy's option never disappears silently, a 0 included.
    for option, value, supported in (
      ("trailing_distance_ticks", trailing_distance_ticks, ("trailing_stop",)),
      ("trailing_distance_bps", trailing_distance_bps, ("trailing_stop",)),
      ("activation_price", activation_price, ("trailing_stop",)),
      ("twap_duration_ms", twap_duration_ms, ("twap",)),
      ("twap_slice_interval_ms", twap_slice_interval_ms, ("twap",)),
      ("jitter_enabled", jitter_enabled, ("twap",)),
      ("slice_size_variance_bps", slice_size_variance_bps, ("twap",)),
      ("ladder_price_min", ladder_price_min, ("ladder",)),
      ("ladder_price_max", ladder_price_max, ("ladder",)),
      ("ladder_levels", ladder_levels, ("ladder",)),
      ("ladder_distribution", ladder_distribution, ("ladder",)),
      ("ladder_prices", ladder_prices, ("ladder",)),
      ("ladder_ratio_bps", ladder_ratio_bps, ("ladder",)),
      ("ladder_weights_bps", ladder_weights_bps, ("ladder",)),
      ("pov_participation_rate_bps", pov_participation_rate_bps, ("pov",)),
      ("pov_duration_ms", pov_duration_ms, ("pov",)),
      ("trigger_price", trigger_price, ("stop_loss", "take_profit")),
    ):
      if value is not None and kind not in supported:
        raise _err(f"{option} applies only to {' or '.join(supported)}")
    if post_only and kind in ("trailing_stop", "twap", "pov"):
      raise _err("post_only applies only to limit GTC stops or ladder", _INVALID_ORDER_FLAGS)
    if limit_price is not None and (kind == "ladder" or (kind != "trailing_stop" and child_type == "market")):
      raise _err("limit_price applies only to limit children or a buy trailing_stop")
    sliced = kind in ("ladder", "pov") or (kind == "twap" and child_type == "limit")
    if sliced and (max_slippage_ticks is not None or max_slippage_bps is not None):
      raise _err(
        "max_slippage_ticks and max_slippage_bps apply only to market children or trailing_stop",
        _LIMIT_CHILD_SLIPPAGE_SET if kind == "twap" else None,
      )
    if tif is not None and (not isinstance(tif, str) or tif.lower() not in ("gtc", "ioc", "fok")):
      raise _label_err(tif, "tif must be one of 'gtc', 'ioc', or 'fok'", _INVALID_TIF)
    tif = tif.lower() if tif is not None else None
    # A market child and a trailing stop execute IOC: they take ioc or no tif.
    if kind == "pov":
      if tif not in (None, "ioc"):
        raise _err("tif must be ioc for pov slices", _INVALID_TIF)
    elif sliced:
      if tif not in (None, "gtc"):
        raise _err("tif must be gtc for ladder or twap limit slices", _INVALID_TIF)
    elif (kind == "trailing_stop" or child_type == "market") and tif not in (None, "ioc"):
      raise _err(
        f"tif={tif} applies only to limit children: a market child or a trailing_stop executes IOC", _INVALID_TIF
      )
    if kind == "trailing_stop" and side == "sell" and child_type == "limit":
      raise _handler(_err("order_type=limit applies only to buy trailing_stop children", _TRAILING_CHILD_NOT_MARKET))
    wire_side = _SIDES[side]
    intent = {}

    def fee_and_stp():
      if fee_asset is not None:
        fee = fee_asset.lower() if isinstance(fee_asset, str) else ""
        if fee not in _FEE_ASSETS:
          message = "fee_asset must be quote or base"
          raise _label_err(fee_asset, message, _FEE_ASSET_INVALID, "trigger.fee_asset", "enum.defined_only")
        if side == "sell" and fee != "quote":
          message = "a sell trigger must use fee_asset=quote"
          exc = _verr(message, _FEE_ASSET_NOT_ALLOWED, "trigger.fee_asset", "sell_quote_only")
          raise exc if kind == "pov" else _handler(exc)
        intent["feeAsset"] = _FEE_ASSETS[fee]
      if self_trade_prevention_mode is not None:
        path = "trigger.self_trade_prevention_mode"
        intent["selfTradePreventionMode"] = _stp_mode(self_trade_prevention_mode, path, "enum.defined_only")

    # The server's shape check, a TWAP's window or a POV's fee asset and STP,
    # comes before request validation's fields: symbol_id, qty, then the rest.
    if kind == "twap":
      _twap_window(twap_duration_ms, twap_slice_interval_ms, slice_size_variance_bps)
    elif kind == "pov":
      fee_and_stp()
    if symbol_id <= 0:
      message = "create trigger requires a resolved symbol_id"
      raise _rule_err(message, "trigger.symbol_id" if symbol_id == 0 else None, "uint32.gt")
    intent["symbolId"] = symbol_id
    intent["qtyScaled"] = str(
      _fine(
        _TRIGGER_QTY_INVALID, "trigger.qty_scaled", _resolve_qty_scaled, qty, quantity_scale, "qty", symbol, symbol_id
      )
    )
    if client_trigger_id is not None:
      intent["clientTriggerId"] = _client_trigger_id(client_trigger_id)
    fee_and_stp()
    # TWAP, ladder and POV have no source field to name.
    path = f"trigger.{kind}.trigger_price_source" if kind not in ("twap", "ladder", "pov") else None
    source = _price_source(trigger_price_source, "trigger_price_source", path)
    if source and kind in ("twap", "ladder", "pov"):
      raise _err("trigger_price_source applies to stop_loss, take_profit and trailing_stop only")
    if kind in ("stop_loss", "take_profit"):
      # Left out, it is 0 on the wire, which the contract refuses.
      if trigger_price is None:
        raise _err(f"trigger_price is required for a {kind}", _TRIGGER_PRICE_INVALID)
      at = f"trigger.{kind}."
      ticks = _fine(
        _TRIGGER_PRICE_INVALID,
        at + "trigger_price_ticks",
        _resolve_price_ticks,
        trigger_price,
        "trigger_price",
        symbol,
        True,
      )
      strategy = {"triggerPriceTicks": str(ticks), "side": wire_side}
      strategy["child"] = _conditional_child(
        side,
        child_type,
        tif or "gtc",
        limit_price,
        post_only,
        symbol,
        max_slippage_ticks,
        max_slippage_bps,
        at + "child",
      )
      _put(strategy, "triggerPriceSource", source)
    elif kind == "trailing_stop":
      strategy = _put({"side": wire_side}, "triggerPriceSource", source)
      _trailing_trigger(
        strategy,
        side,
        symbol,
        limit_price,
        trailing_distance_ticks,
        trailing_distance_bps,
        activation_price,
        max_slippage_ticks,
        max_slippage_bps,
      )
    elif kind == "twap":
      strategy = _twap(
        wire_side,
        side,
        child_type,
        symbol,
        limit_price,
        twap_duration_ms,
        twap_slice_interval_ms,
        max_slippage_ticks,
        max_slippage_bps,
        jitter_enabled,
        slice_size_variance_bps,
      )
    elif kind == "pov":
      strategy = _pov(wire_side, symbol, limit_price, pov_participation_rate_bps, pov_duration_ms)
    else:
      strategy = _ladder(
        wire_side,
        symbol,
        ladder_price_min,
        ladder_price_max,
        ladder_levels,
        ladder_prices,
        ladder_distribution,
        ladder_ratio_bps,
        ladder_weights_bps,
        post_only,
      )
    intent[_camel(kind)] = strategy
    request = {"trigger": intent}
    _account(request, sub_account_id)
    return request

  def _trailing_trigger(stop, side, symbol, limit_price, dist_ticks, dist_bps, activation, slip_ticks, slip_bps):
    # A buy trailing stop needs its maximum price, the most its child pays
    # per unit; a sell one takes none. A zero one is missing on the wire.
    most = 0
    path = "trigger.trailing_stop.limit_price_ticks"
    if side == "buy":
      if limit_price is None:
        message = "trailing_stop with side=buy requires limit_price (the maximum price)"
        raise _handler(_verr(message, _BUY_REQUIRES_LIMIT, path, "buy_required"))
      most = _fine(_BAD_PRICE, path, _resolve_price_ticks, limit_price, "limit_price", symbol)
      if most <= 0:
        message = "trailing_stop with side=buy: limit_price must be positive (the maximum price)"
        raise (
          _handler(_verr(message, _BUY_REQUIRES_LIMIT, path, "buy_required"))
          if most == 0
          else _err(message, _BAD_PRICE)
        )
      stop["limitPriceTicks"] = str(most)
    elif limit_price is not None:
      message = "trailing_stop with side=sell does not take limit_price; the maximum price applies to buys only"
      raise _handler(_verr(message, _SELL_TAKES_NO_LIMIT, path, "sell_unset"))
    if dist_ticks is not None and dist_bps is not None:
      raise _err("set at most one of trailing_distance_ticks or trailing_distance_bps")
    if slip_ticks is not None and slip_bps is not None:
      raise _err("set at most one of max_slippage_ticks or max_slippage_bps", _SLIPPAGE_BOUNDS_CONFLICT)
    if dist_ticks is not None:
      stop["trailingDistanceTicks"] = str(
        _coded(_TRAILING_DISTANCE_INVALID, _tick_count, dist_ticks, "trailing_distance_ticks")
      )
    if dist_bps is not None:
      # At 100% a sell's trigger price is 0: a sell trails by at most 9999.
      stop["trailingDistanceBps"] = _ruled(
        "trigger.trailing_stop.trailing_distance_bps",
        "range",
        _coded,
        _TRAILING_DISTANCE_INVALID,
        _bps,
        dist_bps,
        "trailing_distance_bps",
        False,
        _max_slippage_bps_for_side(side),
      )
    if activation is not None:
      at = "trigger.trailing_stop.activation_price_ticks"
      active = _fine(_ACTIVATION_PRICE_INVALID, at, _resolve_price_ticks, activation, "activation_price", symbol, True)
      stop["activationPriceTicks"] = str(active)
      if side == "buy" and most < active:
        message = "trailing_stop with side=buy requires limit_price at least activation_price"
        raise _handler(_verr(message, _BAD_PRICE, path, "buy_at_least_activation"))
    stop.update(_market_slippage(slip_ticks, None, _MAX_SELL_BPS))
    if slip_bps is not None:
      bps = _slippage_bps(slip_bps, _MAX_BPS, False, True)
      if bps == _MAX_BPS:
        # The exchange's own refusal of a 100% cap, by the stop's side.
        message = f"max_slippage_bps must be below 10000 for a {side.upper()} trailing stop"
        path = "trigger.trailing_stop.max_slippage_bps"
        raise _handler(_verr(message, _MAX_SLIPPAGE_INVALID, path, side + "_below_10000"))
      stop["maxSlippageBps"] = bps

  def _twap(
    wire_side, side, child_type, symbol, limit_price, duration, interval, slip_ticks, slip_bps, jitter, variance
  ):
    duration, interval, variance = _twap_window(duration, interval, variance)
    twap = {"side": wire_side, "durationMs": str(duration), "sliceIntervalMs": str(interval)}
    # Left out, false and 0 are the wire's defaults.
    if jitter is not None and type(jitter) is not bool:
      raise _err("jitter_enabled must be a bool")
    if jitter:
      twap["jitterEnabled"] = True
    if variance:
      twap["sliceSizeVarianceBps"] = variance
    if child_type == "limit":
      twap["limitGtc"] = (
        _child_price(limit_price, symbol, "trigger.twap.limit_gtc.price_ticks") if limit_price is not None else {}
      )
      return twap
    if slip_ticks is not None and slip_bps is not None:
      raise _err(
        "twap market_ioc allows at most one of max_slippage_ticks or max_slippage_bps", _SLIPPAGE_BOUNDS_CONFLICT
      )
    twap["marketIoc"] = _market_slippage(slip_ticks, slip_bps, _max_slippage_bps_for_side(side))
    return twap

  def _twap_window(duration, interval, variance=None):
    # Left out, either is 0 on the wire, which the contract refuses. The shape
    # check names a window out of range at its field.
    at, every = "trigger.twap.duration_ms", "trigger.twap.slice_interval_ms"
    if duration is None:
      raise _verr("twap_duration_ms is required for a twap", _TWAP_DURATION_INVALID, at, "range")
    if interval is None:
      raise _verr("twap_slice_interval_ms is required for a twap", _TWAP_INTERVAL_INVALID, every, "range")
    duration = _ruled(
      at, "range", _coded, _TWAP_DURATION_INVALID, _exact_integer, duration, "twap_duration_ms", *_TWAP_DURATION_MS
    )
    interval = _ruled(
      every,
      "range",
      _coded,
      _TWAP_INTERVAL_INVALID,
      _exact_integer,
      interval,
      "twap_slice_interval_ms",
      *_TWAP_SLICE_INTERVAL_MS,
    )
    if interval > duration:
      raise _verr("twap_slice_interval_ms must not exceed twap_duration_ms", _TWAP_INTERVAL_INVALID, every, "range")
    if variance is not None:
      variance = _coded(
        _TWAP_VARIANCE_INVALID, _exact_integer, variance, "slice_size_variance_bps", *_TWAP_VARIANCE_BPS
      )
    return duration, interval, variance

  # fn's ticks of a price, negative when the price is: a negative price is not
  # positive, and one that does not parse keeps its own error.
  def _signed_ticks(price, fn, *args):
    number = type(price) is int or isinstance(price, _Decimal) and price.is_finite()
    neg = number and price < 0
    if neg:
      price = -price
    elif isinstance(price, str) and price.isascii() and _re.match(r"-[0-9]", price.strip()):
      price, neg = price.strip()[1:], True
    try:
      ticks = fn(price, *args)
    except ValueError as exc:
      if not neg:
        raise
      # A refusal that echoes the value echoes it with its sign.
      message = str(exc).replace("places: ", "places: -")
      raise _err(
        message, getattr(exc, "code", None), getattr(exc, "violations", None), getattr(exc, "fractional", False)
      ) from None
    return -ticks if neg else ticks

  def _pov(wire_side, symbol, price, rate, duration):
    # Its slices are limit IOC orders at its limit price, which it requires.
    if price is None:
      raise _err("limit_price is required for a pov", _POV_PRICE_REQUIRED)
    # One that does not parse is BAD_PRICE.
    ticks = _signed_ticks(
      price,
      lambda p: _fine(_BAD_PRICE, "trigger.pov.limit_price_ticks", _resolve_price_ticks, p, "limit_price", symbol),
    )
    if ticks <= 0:
      raise _err("limit_price must be positive for a pov", _POV_PRICE_REQUIRED)
    pov = {"side": wire_side, "limitPriceTicks": str(ticks)}
    for name, key, value, code, bounds in (
      ("pov_participation_rate_bps", "participationRateBps", rate, _POV_RATE_INVALID, _POV_RATE_BPS),
      ("pov_duration_ms", "durationMs", duration, _POV_DURATION_INVALID, _POV_DURATION_MS),
    ):
      # Left out, it is 0 on the wire, which the contract refuses.
      if value is None:
        raise _err(f"{name} is required for a pov", code)
      pov[key] = _coded(code, _exact_integer, value, name, *bounds)
    pov["durationMs"] = str(pov["durationMs"])
    return pov

  def _items(value, field):
    if isinstance(value, (list, tuple)):
      return value
    raise _err(f"{field} must be a list, not {_type_name(value)}")

  # A ladder's range or prices and size split: request validation's rules in
  # field order, then the handler's.
  def _ladder(wire_side, symbol, price_min, price_max, levels, prices, size, ratio, weights, post_only):
    p = "trigger.ladder."
    ladder = _put({"side": wire_side}, "postOnly", bool(post_only))
    ticks = ()
    if prices is not None:
      if price_min is not None or price_max is not None or levels is not None:
        raise _err("ladder_prices replaces ladder_price_min, ladder_price_max and ladder_levels")
      field = p + "custom_prices.price_ticks"
      levels = len(_items(prices, "ladder_prices"))
      if levels < 2 or levels > 100:
        rule = "repeated." + ("min_items" if levels < 2 else "max_items")
        raise _verr(f"ladder_prices takes 2 to 100 prices, not {levels}", _LADDER_LEVELS_INVALID, field, rule)
      ticks = [
        _fine(_TRIGGER_PRICE_INVALID, f"{field}[{i}]", _resolve_price_ticks, prices[i], "ladder_prices", symbol, True)
        for i in range(levels)
      ]
      ladder["customPrices"] = {"priceTicks": [str(tick) for tick in ticks]}
    else:
      bounds = []
      for name, price in (("ladder_price_min", price_min), ("ladder_price_max", price_max)):
        bounds.append(
          None
          if price is None
          else _fine(
            _TRIGGER_PRICE_INVALID, f"{p}range.{name[7:]}_ticks", _resolve_price_ticks, price, name, symbol, True
          )
        )
      low, high = bounds
      if low is None or high is None:
        missing = "ladder_price_min" if low is None else "ladder_price_max"
        raise _err(f"{missing} is required for a range ladder", _TRIGGER_PRICE_INVALID)
      if low >= high:
        raise _err("ladder_price_min must be strictly less than ladder_price_max", _TRIGGER_PRICE_INVALID)
      if levels is None:
        raise _err("ladder_levels is required for a range ladder", _LADDER_LEVELS_INVALID)
      levels = _coded(_LADDER_LEVELS_INVALID, _exact_integer, levels, "ladder_levels", *_LADDER_LEVELS)
      ladder["range"] = {"priceMinTicks": str(low), "priceMaxTicks": str(high), "levels": levels}
    mode = _LADDER_SIZES.get(size.lower()) if isinstance(size, str) else None
    if mode is None:
      message = "ladder_distribution must be " + ", ".join(_LADDER_SIZES)
      if size is None:
        raise _err(message, _VALIDATION_ERROR, [_violation(p + "size_distribution", "required", "value is required")])
      raise _label_err(size, message, _VALIDATION_ERROR, p + "size_distribution", "enum.defined_only")
    ladder["sizeDistribution"] = mode
    if ratio is not None:
      ratio = _exact_integer(ratio, "ladder_ratio_bps", 0, _UINT32_MAX)
      if ratio == _MAX_BPS or not 1000 <= ratio <= 100000:
        rule = "uint32." + ("not_in" if ratio == _MAX_BPS else "gte_lte")
        raise _verr("ladder_ratio_bps must be 1000 to 100000, not 10000", _VALIDATION_ERROR, p + "ratio_bps", rule)
      ladder["ratioBps"] = ratio
    field, total = p + "weights_bps", 0
    weights = () if weights is None else _items(weights, "ladder_weights_bps")
    if len(weights) > 100:
      raise _verr("ladder_weights_bps takes at most 100", _VALIDATION_ERROR, field, "repeated.max_items")
    for i in range(len(weights)):
      weight = _exact_integer(weights[i], "ladder_weights_bps", 0, _UINT32_MAX)
      if not 0 < weight <= _MAX_BPS:
        raise _verr("ladder_weights_bps must be 1 to 10000", _VALIDATION_ERROR, f"{field}[{i}]", "uint32.gt_lte")
      total += weight
    _put(ladder, "weightsBps", list(weights))
    rule = None
    for i in range(1, len(ticks)):
      if ticks[i] <= ticks[i - 1]:
        path = f"{p}custom_prices.price_ticks[{i}]"
        raise _handler(_verr("ladder_prices must increase strictly", _TRIGGER_PRICE_INVALID, path, "ascending"))
    if (mode == "EXPONENTIAL") != (ratio is not None):
      field, rule = p + "ratio_bps", "unexpected" if ratio else "range"
    elif mode != "CUSTOM":
      rule = weights and "unexpected"
    elif total != _MAX_BPS or len(weights) != levels:
      rule = "sum" if len(weights) == levels else "count"
    if rule:
      message = "ratio_bps is for exponential, weights_bps for custom: one per price, totaling 10000"
      raise _handler(_verr(message, _VALIDATION_ERROR, field, rule))
    return ladder

  def _modify_trigger(
    trigger_id,
    symbol_id=0,
    symbol=None,
    sub_account_id=None,
    trigger_price=None,
    trailing_distance_ticks=None,
    trailing_distance_bps=None,
    activation_price=None,
    max_slippage_ticks=None,
    max_slippage_bps=None,
  ):
    # Request validation's trigger_id comes before the handler's empty patch; a 0
    # is held (_after).
    held = None
    try:
      trigger = _id_to_int(trigger_id, "trigger_id", _TRIGGER, _VALIDATION_ERROR)
    except ValueError as exc:
      if not getattr(exc, "violations", None):
        raise
      held, trigger = exc, 1
    args = (trigger, symbol_id, symbol, sub_account_id, trigger_price, trailing_distance_ticks, trailing_distance_bps)
    return _after(held, _modify_patch, *args, activation_price, max_slippage_ticks, max_slippage_bps)

  def _modify_patch(
    trigger,
    symbol_id,
    symbol,
    sub_account_id,
    trigger_price,
    trailing_distance_ticks,
    trailing_distance_bps,
    activation_price,
    max_slippage_ticks,
    max_slippage_bps,
  ):
    patch = (
      trigger_price,
      trailing_distance_ticks,
      trailing_distance_bps,
      activation_price,
      max_slippage_ticks,
      max_slippage_bps,
    )
    if all([value is None for value in patch]):
      message = "modify requires at least one of trigger_price, trailing_distance_ticks, trailing_distance_bps, "
      message += "activation_price, max_slippage_ticks, or max_slippage_bps"
      raise _handler(_err(message, _TRIGGER_PATCH_EMPTY, [_violation("", "patch_empty", message)]))
    if symbol_id < 0:
      raise _err("modify trigger symbol_id must not be negative")
    if trailing_distance_ticks is not None and trailing_distance_bps is not None:
      raise _err("set at most one of trailing_distance_ticks or trailing_distance_bps")
    if max_slippage_ticks is not None and max_slippage_bps is not None:
      raise _err("set at most one of max_slippage_ticks or max_slippage_bps", _SLIPPAGE_BOUNDS_CONFLICT)
    request = _put({"triggerId": str(trigger)}, "symbolId", int(symbol_id))
    if trigger_price is not None:
      request["triggerPriceTicks"] = str(
        _ruled(
          "trigger_price_ticks",
          "int64.gt",
          _fine,
          _TRIGGER_PRICE_INVALID,
          "trigger_price_ticks",
          _resolve_price_ticks,
          trigger_price,
          "trigger_price",
          symbol,
          True,
        )
      )
    if trailing_distance_ticks is not None:
      request["trailingDistanceTicks"] = str(
        _ruled(
          "trailing_distance_ticks",
          "int64.gt",
          _coded,
          _TRAILING_DISTANCE_INVALID,
          _tick_count,
          trailing_distance_ticks,
          "trailing_distance_ticks",
        )
      )
    if trailing_distance_bps is not None:
      # 1 to 10000, as at create: the contract has no clearing zero.
      field = "trailing_distance_bps"
      request["trailingDistanceBps"] = _ruled(
        field, "int32.gte_lte", _coded, _TRAILING_DISTANCE_INVALID, _bps, trailing_distance_bps, field
      )
    if activation_price is not None:
      request["activationPriceTicks"] = str(
        _fine(
          _ACTIVATION_PRICE_INVALID,
          "activation_price_ticks",
          _resolve_price_ticks,
          activation_price,
          "activation_price",
          symbol,
        )
      )
    if max_slippage_ticks is not None:
      request["maxSlippageTicks"] = str(
        _ruled(
          "max_slippage_ticks",
          "int64.gte",
          _coded,
          _SLIPPAGE_TICKS_INVALID,
          _tick_count,
          max_slippage_ticks,
          "max_slippage_ticks",
          True,
        )
      )
    if max_slippage_bps is not None:
      # Any int32 from 0, as the contract takes it; 0 clears it. A modify names
      # only the trigger, so above 10000 the server answers by its type:
      # MAX_SLIPPAGE_INVALID for a trailing stop, SLIPPAGE_BPS_INVALID for a
      # stop-loss or take-profit.
      field = "max_slippage_bps"
      request["maxSlippageBps"] = _ruled(
        field, "int32.gte", _coded, _SLIPPAGE_BPS_INVALID, _int32_from_zero, max_slippage_bps, field
      )
    _account(request, sub_account_id)
    return request

  def _oco_request(
    symbol,
    symbol_id,
    side,
    qty,
    take_profit,
    stop_loss,
    quantity_scale,
    client_list_id=None,
    self_trade_prevention_mode=None,
    sub_account_id=None,
  ):
    # Request validation's symbol_id comes first; a 0 is held (_after).
    held = None
    if symbol_id <= 0:
      message = "create OCO requires a resolved symbol_id"
      held = _rule_err(message, "oco.symbol_id" if symbol_id == 0 else None, "uint32.gt")
      if symbol_id:
        raise held
    args = (symbol, symbol_id, side, qty, take_profit, stop_loss, quantity_scale, client_list_id)
    return _after(held, _oco_intent, *args, self_trade_prevention_mode, sub_account_id)

  def _oco_intent(
    symbol,
    symbol_id,
    side,
    qty,
    take_profit,
    stop_loss,
    quantity_scale,
    client_list_id,
    self_trade_prevention_mode,
    sub_account_id,
  ):
    label, side = side, side.lower() if isinstance(side, str) else ""
    if side not in ("buy", "sell"):
      raise _label_err(label, "side must be buy or sell", _INVALID_SIDE)
    path = "oco.qty_scaled"
    qty_scaled = _ruled(
      path, "int64.gt", _fine, _TRIGGER_QTY_INVALID, path, _resolve_qty_scaled, qty, quantity_scale, "qty", symbol,
      symbol_id,
    )
    intent = {"symbolId": symbol_id, "side": _SIDES[side], "qtyScaled": str(qty_scaled)}
    if client_list_id is not None:
      rule = "string.min_len" if client_list_id == "" else None
      intent["clientListId"] = _client_list_id(client_list_id, "client_list_id", "oco.client_list_id", rule)
    if self_trade_prevention_mode is not None:
      mode = _stp_mode(self_trade_prevention_mode)
      if mode == "DECREMENT":
        message = "self_trade_prevention_mode of an OCO must be expire_taker, expire_maker or expire_both; "
        raise _handler(_err(message + "decrement is not supported on an OCO", _STP_MODE_NOT_ALLOWED))
      intent["selfTradePreventionMode"] = mode
    for key, leg in (("take_profit", take_profit), ("stop_loss", stop_loss)):
      intent[_camel(key)] = _risk_leg(leg, key, symbol, "oco", _TRIGGER_PRICE_INVALID, _BAD_PRICE)
    request = {"oco": intent}
    _account(request, sub_account_id)
    return request

  def _orders_create(market, now=None, **kwargs):
    """CreateOrderRequest proto-JSON for ``orders.create``'s arguments."""
    pair = _market(market)
    _host_owned(sub_account_id=kwargs.get("sub_account_id"), client_order_id=kwargs.get("client_order_id"))
    if isinstance(kwargs.get("expires_at"), _timedelta):
      kwargs["expires_at"] = _rfc3339(_aware(now, "now").astimezone(_UTC) + kwargs["expires_at"])
    if kwargs.get("symbol") is None:
      kwargs.setdefault("symbol_id", pair.symbol_id)
    request = _normalize_create(kwargs)
    symbol, symbol_id = request["symbol"], request["symbol_id"]
    resolved = _symbol_id_for(pair, symbol, symbol_id, "orders.create", "order.symbol_id")
    if resolved != pair.symbol_id:
      raise _err(f"orders.create quantity scale is unavailable for symbol_id {resolved}; hydrate catalogs")
    if symbol is not None and symbol != pair.symbol:
      raise _err(f"orders.create symbol mismatch: {symbol!r} does not match symbol_id {resolved} ({pair.symbol})")
    scale = _value_scale(pair.base_quantity_scale, request["qty"], request["display_qty"])
    quote = _quote_value_scale(pair.quote_quantity_scale, request["max_quote_debit"], request["quote_proceeds"])
    request["symbol"], request["symbol_id"] = pair.symbol, resolved
    return {"order": _order_intent(request, scale, quote, now)}

  def _orders_modify(
    market, *, key, symbol=None, new_qty=None, sub_account_id=None, request_id=None, new_client_order_id=None, **changes
  ):
    """ModifyOrderRequest proto-JSON for ``orders.modify``'s arguments."""
    pair = _market(market)
    _host_owned(sub_account_id=sub_account_id, request_id=request_id, new_client_order_id=new_client_order_id)
    symbol_id = _symbol_id_for(pair, symbol, None, "orders.modify")
    scale = _value_scale(pair.base_quantity_scale, new_qty)
    return _modify_order(pair.symbol, symbol_id, key, new_qty=new_qty, quantity_scale=scale, **changes)

  def _cancel_order(key, symbol_id=None, sub_account_id=None):
    request = _order_key(key, "cancel", ("", "cancel_order.key_required"))
    if symbol_id is not None:
      _put(request, "symbolId", _market_id(symbol_id, "cancel symbol_id"))
    _account(request, sub_account_id)
    return request

  def _cancel_trigger(trigger_id, sub_account_id=None):
    request = {"triggerId": str(_id_to_int(trigger_id, "trigger_id", _TRIGGER, _VALIDATION_ERROR))}
    _account(request, sub_account_id)
    return request

  def _orders_cancel(market=None, *, key, symbol=None, symbol_id=None, sub_account_id=None):
    """CancelOrderRequest proto-JSON; with a market, ``symbolId`` names it."""
    _host_owned(sub_account_id=sub_account_id)
    if symbol is not None and symbol_id is not None:
      raise _err("cancel accepts only one of symbol or symbol_id")
    pair = None if market is None else _market(market)
    if symbol is not None:
      symbol_id = _resolve_symbol_id(symbol, None, "cancel", pair and _lookup(pair))
    elif symbol_id is None and pair is not None:
      symbol_id = pair.symbol_id
    return _cancel_order(key, symbol_id)

  def _triggers_create(
    market, *, trigger_type, side, qty, symbol=None, sub_account_id=None, client_trigger_id=None, **options
  ):
    """CreateTriggerRequest proto-JSON for ``triggers.create``'s keyword
    arguments; the host fills ``clientTriggerId``."""
    pair = _market(market)
    _host_owned(sub_account_id=sub_account_id, client_trigger_id=client_trigger_id)
    symbol = pair.symbol if symbol is None else symbol
    symbol_id = _symbol_id_for(pair, symbol, None, "triggers.create")
    return _trigger_request(
      symbol, symbol_id, trigger_type, side, qty, _value_scale(pair.base_quantity_scale, qty), **options
    )

  def _triggers_create_oco(
    market,
    *,
    side,
    qty,
    take_profit,
    stop_loss,
    symbol=None,
    self_trade_prevention_mode=None,
    sub_account_id=None,
    client_list_id=None,
  ):
    """CreateOcoRequest proto-JSON; the host fills ``clientListId``."""
    pair = _market(market)
    _host_owned(sub_account_id=sub_account_id, client_list_id=client_list_id)
    symbol = pair.symbol if symbol is None else symbol
    symbol_id = _symbol_id_for(pair, symbol, None, "triggers.create_oco")
    return _oco_request(
      symbol,
      symbol_id,
      side,
      qty,
      take_profit,
      stop_loss,
      _value_scale(pair.base_quantity_scale, qty),
      self_trade_prevention_mode=self_trade_prevention_mode,
    )

  def _triggers_cancel(market=None, *, trigger_id, sub_account_id=None):
    """CancelTriggerRequest proto-JSON; the request names no market."""
    _host_owned(sub_account_id=sub_account_id)
    if market is not None:
      _market(market)
    return _cancel_trigger(trigger_id)

  def _triggers_modify(market=None, *, trigger_id, symbol=None, symbol_id=None, sub_account_id=None, **patch):
    """ModifyTriggerRequest proto-JSON. ``symbolId`` names the market given, or
    ``symbol`` / ``symbol_id``; with neither the trigger's own market applies.
    A Price bound to another market is refused."""
    _host_owned(sub_account_id=sub_account_id)
    pair = None if market is None else _market(market)
    lookup = None if pair is None else _lookup(pair)
    if pair is not None and symbol is None and symbol_id is None:
      resolved = pair.symbol_id
    else:
      resolved = _control_symbol_id(symbol, symbol_id, "triggers.modify", lookup)
    prices = (patch.get("trigger_price"), patch.get("activation_price"))
    name = _bound_market(resolved, prices, lookup, "triggers.modify")
    return _modify_trigger(trigger_id, resolved, name, **patch)

  class _Orders:
    create = _orders_create
    modify = _orders_modify
    cancel = _orders_cancel

  class _Triggers:
    create = _triggers_create
    create_oco = _triggers_create_oco
    cancel = _triggers_cancel
    modify = _triggers_modify

  _types = (Price, Quantity, OrderId, ClientOrderId, Market)
  _scope = locals()

  class _Namespace:
    """The public namespace: builders named as the SDK's, and its types."""

    # Every rule, for the Python SDK, which builds its requests with them.
    _sdk = _scope
    VERSION = _VERSION
    ValidationError = ValueError
    Price = _types[0]
    Quantity = _types[1]
    OrderId = _types[2]
    ClientOrderId = _types[3]
    Market = _types[4]
    market = _market
    orders = _Orders
    triggers = _Triggers

  return _Namespace


polyester = polyester()
