from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from datetime import datetime
from typing import Any, Literal, TypeVar

from google.protobuf.internal.enum_type_wrapper import EnumTypeWrapper

from polyester.codecs.decode.changelog import (
    changelog_changes_page_from_proto,
    changelog_deployment_group_from_proto,
    changelog_deployment_groups_page_from_proto,
    changelog_post_from_proto,
    changelog_posts_page_from_proto,
)
from polyester.codecs.proto_helpers import datetime_to_timestamp
from polyester.codecs.scalars import aware_datetime
from polyester.errors import PolyesterResponseContractError, PolyesterValidationError
from polyester.gen.changelog.v1 import changelog_pb2
from polyester.gen.changelog.v1.changelog_connect import ChangelogServiceClient
from polyester.models.changelog import (
    CHANGELOG_CATEGORY_BREAKING_CHANGE,
    ChangelogChangeEntry,
    ChangelogChangesPage,
    ChangelogDeploymentGroup,
    ChangelogDeploymentGroupsPage,
    ChangelogDeploymentGroupSummary,
    ChangelogPost,
    ChangelogPostsPage,
    ChangelogPostSummary,
)
from polyester.services._base import BaseService
from polyester.services._echo import echoed
from polyester.services._generated import unary_public_decoded
from polyester.services._validation import validate_limit

T = TypeVar("T")

# Page size of the *_since helpers: the server maximum, so a long history
# costs as few rate-limited requests as possible.
_SINCE_PAGE_SIZE = 500

_SORT = {
    "asc": changelog_pb2.SORT_ASC,
    "desc": changelog_pb2.SORT_DESC,
}


class AsyncChangelogService(BaseService):
    """Public product changelog of the environment the client points at.

    Needs no API key. Filter labels are lowercase enum names such as
    ``"breaking_change"``, ``"market_makers"`` or ``"api"``.
    """

    async def list_posts(
        self,
        *,
        limit: int | None = None,
        page_token: str | None = None,
    ) -> ChangelogPostsPage:
        """One page of post summaries, newest first. ``limit`` defaults to 20
        on the server (maximum 100)."""
        request = changelog_pb2.ListPostsRequest(
            limit=validate_limit(limit, changelog_pb2.ListPostsRequest, allow_none=True) or 0,
            page_token=page_token or "",
        )
        return await unary_public_decoded(
            self._transport,
            ChangelogServiceClient,
            lambda client, req: client.list_posts(req),
            request,
            changelog_posts_page_from_proto,
        )

    async def get_post(self, slug: str) -> ChangelogPost:
        """One full post by slug. An unknown slug raises ``PolyesterApiError``
        with code ``not_found`` (see ``is_not_found``)."""
        return await unary_public_decoded(
            self._transport,
            ChangelogServiceClient,
            lambda client, req: client.get_post(req),
            changelog_pb2.GetPostRequest(slug=slug),
            echoed(
                "GetPost",
                "slug",
                slug,
                lambda msg: msg.post.summary.slug if msg.post.HasField("summary") else None,
                changelog_post_from_proto,
            ),
        )

    async def list_deployment_groups(
        self,
        *,
        limit: int | None = None,
        page_token: str | None = None,
    ) -> ChangelogDeploymentGroupsPage:
        """One page of this environment's deployment groups, newest deployment
        first: each deployment that brought new releases, with the release
        posts it brought. ``limit`` defaults to 20 on the server (maximum
        100); ``page_token`` is an opaque cursor bound to deployment time and
        slug. The list is empty until the environment publishes release
        posts."""
        request = changelog_pb2.ListDeploymentGroupsRequest(
            limit=validate_limit(limit, changelog_pb2.ListDeploymentGroupsRequest, allow_none=True)
            or 0,
            page_token=page_token or "",
        )
        return await unary_public_decoded(
            self._transport,
            ChangelogServiceClient,
            lambda client, req: client.list_deployment_groups(req),
            request,
            changelog_deployment_groups_page_from_proto,
        )

    async def get_deployment_group(self, slug: str) -> ChangelogDeploymentGroup:
        """One deployment group by slug, such as ``"testnet-v0.92.9"``, with
        the changes that need attention and the highlights of its release
        posts. An unknown slug raises ``PolyesterApiError`` with code
        ``not_found`` (see ``is_not_found``)."""
        return await unary_public_decoded(
            self._transport,
            ChangelogServiceClient,
            lambda client, req: client.get_deployment_group(req),
            changelog_pb2.GetDeploymentGroupRequest(slug=slug),
            echoed(
                "GetDeploymentGroup",
                "slug",
                slug,
                lambda msg: msg.group.summary.slug if msg.group.HasField("summary") else None,
                changelog_deployment_group_from_proto,
            ),
        )

    async def iter_deployment_groups(
        self,
        *,
        limit: int | None = None,
        page_token: str | None = None,
    ) -> AsyncIterator[ChangelogDeploymentGroupSummary]:
        """Every deployment group summary from ``page_token`` (or the newest
        deployment) to the oldest, fetching pages as needed."""

        async def fetch(token: str | None) -> tuple[list[ChangelogDeploymentGroupSummary], str]:
            page = await self.list_deployment_groups(limit=limit, page_token=token)
            return page.groups, page.next_page_token

        async for group in _paginate("ListDeploymentGroups", page_token, fetch):
            yield group

    async def list_changes(
        self,
        *,
        categories: Sequence[str] | None = None,
        action_required: bool | None = None,
        surfaces: Sequence[str] | None = None,
        audiences: Sequence[str] | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        post_slug: str | None = None,
        sort: Literal["asc", "desc"] | None = None,
        limit: int | None = None,
        page_token: str | None = None,
    ) -> ChangelogChangesPage:
        """One page of changes across posts.

        Filters on different fields combine with AND; values within one field
        combine with OR. Changes addressed to all users match any audience.
        ``start_time`` is inclusive and ``end_time`` exclusive, both on post
        publication time and both timezone-aware ``datetime`` objects (any
        other type, or a naive datetime, raises
        :class:`~polyester.errors.PolyesterValidationError` before sending).
        ``sort`` orders posts (default ``"desc"``, newest first); changes keep
        publication order inside each post. ``limit`` defaults to 100 on the
        server (maximum 500). Reuse ``page_token`` only
        with the same filters, time bounds and sort. When the post a
        ``page_token`` points into was republished since, the next page
        restarts at the first change of that post's current revision, so its
        changes can repeat across pages. Match them by change ``id``.
        """
        request = changelog_pb2.ListChangesRequest(
            categories=_enum_values(changelog_pb2.ChangeCategory, categories, "categories"),
            surfaces=_enum_values(changelog_pb2.Surface, surfaces, "surfaces"),
            audiences=_enum_values(changelog_pb2.Audience, audiences, "audiences"),
            post_slug=post_slug or "",
            sort=_sort(sort),
            limit=validate_limit(limit, changelog_pb2.ListChangesRequest, allow_none=True) or 0,
            page_token=page_token or "",
        )
        if action_required is not None:
            if not isinstance(action_required, bool):
                raise PolyesterValidationError("action_required must be a bool")
            request.action_required = action_required
        if start_time is not None:
            request.start_time.CopyFrom(datetime_to_timestamp(start_time, "start_time"))
        if end_time is not None:
            request.end_time.CopyFrom(datetime_to_timestamp(end_time, "end_time"))
        return await unary_public_decoded(
            self._transport,
            ChangelogServiceClient,
            lambda client, req: client.list_changes(req),
            request,
            changelog_changes_page_from_proto,
        )

    async def iter_posts(
        self,
        *,
        limit: int | None = None,
        page_token: str | None = None,
    ) -> AsyncIterator[ChangelogPostSummary]:
        """Every post summary from ``page_token`` (or the newest post) to the
        oldest, fetching pages as needed."""

        async def fetch(token: str | None) -> tuple[list[ChangelogPostSummary], str]:
            page = await self.list_posts(limit=limit, page_token=token)
            return page.posts, page.next_page_token

        async for post in _paginate("ListPosts", page_token, fetch):
            yield post

    async def iter_changes(
        self,
        *,
        categories: Sequence[str] | None = None,
        action_required: bool | None = None,
        surfaces: Sequence[str] | None = None,
        audiences: Sequence[str] | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        post_slug: str | None = None,
        sort: Literal["asc", "desc"] | None = None,
        limit: int | None = None,
        page_token: str | None = None,
    ) -> AsyncIterator[ChangelogChangeEntry]:
        """Every change matching the filters of ``list_changes``, fetching
        pages as needed.

        When a post is republished during the walk, the next page restarts at
        that post's first change, so changes already yielded can come again.
        Each change ``id`` is yielded once per walk, as first received; read
        the post with ``get_post`` for its current wording.
        """
        seen: set[str] = set()
        async for change in self._walk_changes(
            categories=categories,
            action_required=action_required,
            surfaces=surfaces,
            audiences=audiences,
            start_time=start_time,
            end_time=end_time,
            post_slug=post_slug,
            sort=sort,
            limit=limit,
            page_token=page_token,
        ):
            if change.change.id in seen:
                continue
            seen.add(change.change.id)
            yield change

    async def _walk_changes(
        self,
        *,
        categories: Sequence[str] | None = None,
        action_required: bool | None = None,
        surfaces: Sequence[str] | None = None,
        audiences: Sequence[str] | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        post_slug: str | None = None,
        sort: Literal["asc", "desc"] | None = None,
        limit: int | None = None,
        page_token: str | None = None,
    ) -> AsyncIterator[ChangelogChangeEntry]:
        """Every ``list_changes`` entry of one walk, repeats included."""

        async def fetch(token: str | None) -> tuple[list[ChangelogChangeEntry], str]:
            page = await self.list_changes(
                categories=categories,
                action_required=action_required,
                surfaces=surfaces,
                audiences=audiences,
                start_time=start_time,
                end_time=end_time,
                post_slug=post_slug,
                sort=sort,
                limit=limit,
                page_token=token,
            )
            return page.changes, page.next_page_token

        async for change in _paginate("ListChanges", page_token, fetch):
            yield change

    async def breaking_changes_since(self, since: datetime) -> list[ChangelogChangeEntry]:
        """Every breaking change published at or after ``since`` (a
        timezone-aware ``datetime``; ``None``, any other type or a naive
        datetime raises :class:`~polyester.errors.PolyesterValidationError`
        before sending), newest post first.

        It filters on the post's ``published_at``, which a republication does
        not move, so an edit to an older post is not reported: compare the
        ``revision`` of ``list_posts`` summaries to find edited posts. A
        release post's ``published_at`` is its live time in the environment
        read, or its first publication while the release is pending there, so
        it can move into or out of the window when the release goes live or
        its ``live_at`` changes. A change met again because its post was
        republished during the call is returned once, at its first position,
        with the wording last received.
        """
        since = aware_datetime(since, "since")
        return await _collect_changes(
            self._walk_changes(
                categories=[CHANGELOG_CATEGORY_BREAKING_CHANGE],
                start_time=since,
                limit=_SINCE_PAGE_SIZE,
            )
        )

    async def action_required_since(self, since: datetime) -> list[ChangelogChangeEntry]:
        """Every change that requires integrator action published at or after
        ``since``, newest post first. ``since`` is checked and republished
        posts are handled as in ``breaking_changes_since``."""
        since = aware_datetime(since, "since")
        return await _collect_changes(
            self._walk_changes(
                action_required=True,
                start_time=since,
                limit=_SINCE_PAGE_SIZE,
            )
        )


async def _collect_changes(
    walk: AsyncIterator[ChangelogChangeEntry],
) -> list[ChangelogChangeEntry]:
    """Collect one walk, keeping one entry per change ``id``: a repeat replaces
    the earlier entry in place, so the latest revision's wording wins."""
    changes: list[ChangelogChangeEntry] = []
    index: dict[str, int] = {}
    async for change in walk:
        position = index.get(change.change.id)
        if position is not None:
            changes[position] = change
            continue
        index[change.change.id] = len(changes)
        changes.append(change)
    return changes


async def _paginate(
    operation: str,
    token: str | None,
    fetch: Callable[[str | None], Awaitable[tuple[list[T], str]]],
) -> AsyncIterator[T]:
    """Yield every item of ``fetch``'s pages until a page has no next token.
    A next token already requested by this iterator, including the caller's
    starting token, would cycle forever."""
    requested: set[str] = set()
    while True:
        if token:
            requested.add(token)
        items, next_token = await fetch(token)
        for item in items:
            yield item
        if not next_token:
            return
        if next_token in requested:
            raise PolyesterResponseContractError(
                operation, "next_page_token repeats an earlier page_token"
            )
        token = next_token


def _enum_values(enum_type: EnumTypeWrapper, labels: Sequence[str] | None, field: str) -> list[Any]:
    """Map filter labels such as ``"breaking_change"`` to enum numbers. A label
    this SDK does not know cannot be sent."""
    if labels is None:
        return []
    if isinstance(labels, str):
        raise PolyesterValidationError(f"{field} must be a sequence of labels, not a string")
    values: list[Any] = []
    for label in labels:
        try:
            value = int(enum_type.Value(str(label).strip().upper()))
        except ValueError:
            value = 0
        if value == 0:
            raise PolyesterValidationError(f"{field}: unknown value {label!r}")
        values.append(value)
    return values


def _sort(sort: str | None) -> Any:
    if sort is None:
        return changelog_pb2.SORT_DIRECTION_UNSPECIFIED
    value = _SORT.get(str(sort).strip().lower())
    if value is None:
        raise PolyesterValidationError(f'sort must be "asc" or "desc", got {sort!r}')
    return value
