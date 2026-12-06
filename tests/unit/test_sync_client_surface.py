"""The sync client declares every async member, with the async signature.

``polyester._sync_services`` declares each sync service member so a type
checker sees the async signature. These tests fail when an async service gains,
loses or changes a member that the sync view doesn't follow.
"""

from __future__ import annotations

import ast
import collections.abc
import inspect
import pydoc
import re
import textwrap
import typing
from collections.abc import AsyncIterator, Iterator
from typing import TYPE_CHECKING, Any

import pytest

from polyester import AsyncPolyester, Polyester
from polyester._sync_services import SyncMember, _SyncService, _SyncSubscribeService, iterate
from polyester.models.pnl import DailyProfitAndLoss
from polyester.services.orders import AsyncOrdersService

if TYPE_CHECKING:
    from decimal import Decimal as CheckerOnly

CALLBACKS = ("on_event", "on_error")


@pytest.fixture(scope="module")
def client() -> Iterator[Polyester]:
    with Polyester(api_url="http://127.0.0.1:9", hydrate_catalogs=False) as sync:
        yield sync


def _views(client: Polyester) -> Iterator[tuple[str, _SyncService]]:
    for name, value in vars(client).items():
        if isinstance(value, _SyncService):
            yield name, value
    yield "auth.profile", client.auth.profile


def _kind(member: object) -> str:
    if inspect.isasyncgenfunction(member):
        return "iterate"
    if inspect.iscoroutinefunction(member):
        return "call"
    return "plain"


def _public(cls: type) -> dict[str, object]:
    return {name: member for name, member in inspect.getmembers(cls) if not name.startswith("_")}


def test_every_async_client_service_has_a_typed_sync_view(client: Polyester) -> None:
    async_services = {
        name
        for name, value in vars(client._client).items()
        if not name.startswith("_") and type(value).__name__.startswith("Async")
    }
    views = {name for name, _ in _views(client)}
    assert async_services <= views
    for name, view in _views(client):
        assert type(view) not in (_SyncService, _SyncSubscribeService), name


def test_sync_views_declare_every_async_member_as_its_kind(client: Polyester) -> None:
    checked = 0
    for name, view in _views(client):
        async_cls = type(view._service)
        declared = {
            member_name: member
            for member_name, member in vars(type(view)).items()
            if isinstance(member, SyncMember)
        }
        assert set(declared) == set(_public(async_cls)), name
        for member_name, member in declared.items():
            target = getattr(async_cls, member_name)
            assert member.member is target, f"{name}.{member_name}"
            assert member.kind == _kind(target), f"{name}.{member_name}"
            assert member.name == member_name
            checked += 1
    assert checked > 150


def _normalized(annotation: object) -> object:
    return annotation.replace("builtins.", "") if isinstance(annotation, str) else annotation


def _subscribe_methods(client: Polyester) -> Iterator[tuple[str, _SyncService, str, object]]:
    seen: set[type] = set()
    for name, view in _views(client):
        # ``candles`` is ``market_data``.
        if type(view) in seen:
            continue
        seen.add(type(view))
        for method_name, method in vars(type(view)).items():
            if method_name.startswith("subscribe") and method_name.endswith("_sync"):
                yield f"{name}.{method_name}", view, method_name, method


def test_subscribe_sync_methods_take_the_async_keywords(client: Polyester) -> None:
    declared = list(_subscribe_methods(client))
    assert len(declared) == 21
    for label, view, _method_name, method in declared:
        target_name = method.__sync_subscribes__  # type: ignore[attr-defined]
        target = inspect.signature(getattr(type(view._service), target_name))
        sync = inspect.signature(method)  # type: ignore[arg-type]
        assert sync.return_annotation == "SyncSubscription", label
        sync_params = [p for p in sync.parameters.values() if p.name != "self"]
        assert [p.name for p in sync_params[:2]] == list(CALLBACKS), label
        assert all(p.kind is inspect.Parameter.KEYWORD_ONLY for p in sync_params), label
        forwarded = [
            (p.name, p.kind, p.default, _normalized(p.annotation))
            for p in sync_params
            if p.name not in CALLBACKS
        ]
        expected = [
            (p.name, p.kind, p.default, _normalized(p.annotation))
            for p in target.parameters.values()
            if p.name != "self" and p.name not in CALLBACKS
        ]
        assert forwarded == expected, label
        event = re.fullmatch(r"AsyncSubscription\[(.+)\]", str(target.return_annotation))
        if event is not None:
            assert sync.parameters["on_event"].annotation == (f"Callable[[{event[1]}], object]"), (
                label
            )


def _overloads(cls: type, name: str) -> list[str]:
    tree = ast.parse(textwrap.dedent(inspect.getsource(cls)))
    found = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            and node.name == name
            and any(ast.unparse(d) == "overload" for d in node.decorator_list)
        ):
            found.append(f"{ast.unparse(node.args)} -> {ast.unparse(node.returns)}")  # type: ignore[arg-type]
    return found


@pytest.mark.parametrize("name", ["create", "preview"])
def test_overloaded_order_methods_keep_the_async_overloads(name: str) -> None:
    from polyester._sync_services import SyncOrdersService

    expected = _overloads(AsyncOrdersService, name)
    assert len(expected) == 2
    assert _overloads(SyncOrdersService, name) == expected


def test_sync_constructor_takes_the_async_parameters() -> None:
    sync = inspect.signature(Polyester.__init__)
    asynchronous = inspect.signature(AsyncPolyester.__init__)
    assert list(sync.parameters.values()) == list(asynchronous.parameters.values())


def test_declared_members_forward_to_the_async_service(client: Polyester) -> None:
    keypair = client.api_keys.generate_keypair()
    assert len(keypair.public_key) == 32
    assert client.orders.subscribe_sync.__sync_subscribes__ == "subscribe"  # type: ignore[attr-defined]
    with pytest.raises(TypeError, match="unexpected keyword argument 'acount_id'"):
        client.balances.subscribe_sync(on_event=print, acount_id=42)  # type: ignore[call-arg]


def _sync_members(
    client: Polyester,
) -> Iterator[tuple[str, _SyncService, Any, SyncMember[Any, Any]]]:
    for name, view in _views(client):
        for member_name, member in vars(type(view)).items():
            if isinstance(member, SyncMember):
                yield f"{name}.{member_name}", view, getattr(view, member_name), member


def test_sync_members_keep_the_async_name_docstring_and_parameters(client: Polyester) -> None:
    checked = 0
    for label, view, sync, member in _sync_members(client):
        asynchronous = getattr(view._service, member.name)
        assert sync.__name__ == asynchronous.__name__, label
        assert sync.__doc__ == asynchronous.__doc__, label
        assert inspect.signature(sync).parameters == inspect.signature(asynchronous).parameters, (
            label
        )
        # The sync view's own name, and nothing that unwraps to the coroutine function.
        assert sync.__qualname__ == f"{type(view).__qualname__}.{member.name}", label
        assert not hasattr(sync, "__wrapped__"), label
        assert inspect.unwrap(sync) is sync, label
        checked += 1
    assert checked > 150


def test_class_access_gives_the_sync_method(client: Polyester) -> None:
    checked = 0
    for label, view, sync, member in _sync_members(client):
        method = getattr(type(view), member.name)
        assert method is sync.__func__, label
        assert method.__doc__ == member.member.__doc__, label
        assert inspect.signature(method).parameters == inspect.signature(member.member).parameters
        checked += 1
    assert checked > 150
    # help() renders the methods themselves.
    page = pydoc.plain(pydoc.render_doc(type(client.pnl)))
    assert "iter_daily(self, *, start: 'date | datetime'" in page
    assert "SyncMember" not in page


def test_sync_return_annotations_unwrap_the_coroutine_and_the_async_iterator(
    client: Polyester,
) -> None:
    iterators = 0
    for label, _view, sync, member in _sync_members(client):
        returns = inspect.signature(sync).return_annotation
        if member.kind == "iterate":
            # An async generator method of T returns an iterator of T.
            hint = typing.get_type_hints(member.member)["return"]
            assert typing.get_origin(hint) is collections.abc.AsyncIterator, label
            assert returns == collections.abc.Iterator[typing.get_args(hint)[0]], label  # type: ignore[misc]
            iterators += 1
        else:
            # A coroutine method returning T returns T.
            assert returns == inspect.signature(member.member).return_annotation, label
    assert iterators == 10
    assert inspect.signature(client.pnl.get).return_annotation == "ProfitAndLoss"
    assert (
        inspect.signature(client.pnl.iter_daily).return_annotation
        == (collections.abc.Iterator[DailyProfitAndLoss])
    )


def test_each_sync_member_is_built_once(client: Polyester) -> None:
    assert client.pnl.get.__func__ is client.pnl.get.__func__  # type: ignore[attr-defined]
    assert client.pnl.iter_daily.__func__ is client.pnl.iter_daily.__func__  # type: ignore[attr-defined]


async def _rows(self: Any, *, scope: CheckerOnly | None = None) -> AsyncIterator[int]:
    yield 1


def test_an_iterator_member_builds_when_a_parameter_type_is_for_type_checkers_only() -> None:
    # Only the return annotation is evaluated, so the view class can be defined.
    class View(_SyncService):
        rows = iterate(_rows)

    method = View.rows
    assert inspect.signature(method).return_annotation == Iterator[int]
    assert inspect.signature(method).parameters == inspect.signature(_rows).parameters
