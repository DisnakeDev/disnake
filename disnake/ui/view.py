# SPDX-License-Identifier: MIT

from __future__ import annotations

import asyncio
import logging
import os
import sys
import time
import traceback
from collections.abc import Callable, Sequence
from functools import partial
from itertools import groupby
from typing import TYPE_CHECKING, Any, ClassVar

from ..components import (
    VIEW_COMPONENT_TYPES,
    ActionRow as ActionRowComponent,
    Button as ButtonComponent,
    ViewMessageComponent,
    _component_factory,
)
from ..enums import try_enum_to_int
from .action_row import _message_component_to_item, walk_components
from .button import Button
from .item import Item

__all__ = ("View",)


if TYPE_CHECKING:
    from typing_extensions import Self

    from ..interactions import MessageInteraction
    from ..state import ConnectionState
    from ..types.components import ActionRow as ActionRowPayload, Component as ComponentPayload
    from ._types import MessageWithComponents
    from .item import ItemCallbackType


_log = logging.getLogger(__name__)


def _component_to_item(component: ViewMessageComponent) -> Item[Any]:
    if item := _message_component_to_item(component):
        return item
    else:
        return Item.from_component(component)


class _ViewWeights:
    __slots__ = ("weights",)

    def __init__(self, children: list[Item[Any]]) -> None:
        self.weights: list[int] = [0, 0, 0, 0, 0]

        key: Callable[[Item[View]], int] = lambda i: sys.maxsize if i.row is None else i.row
        children = sorted(children, key=key)
        for _, group in groupby(children, key=key):
            for item in group:
                self.add_item(item)

    def find_open_space(self, item: Item[Any]) -> int:
        for index, weight in enumerate(self.weights):
            if weight + item.width <= 5:
                return index

        msg = "could not find open space for item"
        raise ValueError(msg)

    def add_item(self, item: Item[Any]) -> None:
        if item.row is not None:
            total = self.weights[item.row] + item.width
            if total > 5:
                msg = f"item would not fit at row {item.row} ({total} > 5 width)"
                raise ValueError(msg)
            self.weights[item.row] = total
            item._rendered_row = item.row
        else:
            index = self.find_open_space(item)
            self.weights[index] += item.width
            item._rendered_row = index

    def remove_item(self, item: Item[Any]) -> None:
        if item._rendered_row is not None:
            self.weights[item._rendered_row] -= item.width
            item._rendered_row = None

    def clear(self) -> None:
        self.weights = [0, 0, 0, 0, 0]


class View:
    r"""Represents a UI view.

    This object must be inherited to create a UI within Discord.

    Alternatively, components can be handled with :class:`disnake.ui.ActionRow`\s and event
    listeners for a more low-level approach. Relevant events are :func:`disnake.on_button_click`,
    :func:`disnake.on_dropdown`, :func:`disnake.on_overflow_menu_click`, and the more generic
    :func:`disnake.on_message_interaction`.

    .. versionadded:: 2.0

    Parameters
    ----------
    timeout: :class:`float` | :data:`None`
        Timeout in seconds from last interaction with the UI before no longer accepting input.
        If :data:`None` then there is no timeout.

    Attributes
    ----------
    timeout: :class:`float` | :data:`None`
        Timeout from last interaction with the UI before no longer accepting input.
        If :data:`None` then there is no timeout.
    children: :class:`list`\[:class:`Item`]
        The list of children attached to this view.
    """

    __discord_ui_view__: ClassVar[bool] = True
    __view_children_items__: ClassVar[list[ItemCallbackType[Self, Item[Self]]]] = []

    def __init_subclass__(cls) -> None:
        children: list[ItemCallbackType[Self, Item[Self]]] = []
        for base in reversed(cls.__mro__):
            for member in base.__dict__.values():
                if hasattr(member, "__discord_ui_model_type__"):
                    children.append(member)

        if len(children) > 25:
            msg = "View cannot have more than 25 children"
            raise TypeError(msg)

        cls.__view_children_items__ = children

    def __init__(self, *, timeout: float | None = 180.0) -> None:
        self.timeout = timeout
        self.children: list[Item[Self]] = []
        for func in self.__view_children_items__:
            item: Item[Self] = func.__discord_ui_model_type__(**func.__discord_ui_model_kwargs__)
            item.callback = partial(func, self, item)  # pyright: ignore[reportAttributeAccessIssue]
            item._view = self
            setattr(self, func.__name__, item)
            self.children.append(item)

        self.__weights = _ViewWeights(self.children)
        loop = asyncio.get_running_loop()
        self.id: str = os.urandom(16).hex()
        self.__cancel_callback: Callable[[View], None] | None = None
        self.__timeout_expiry: float | None = None
        self.__timeout_task: asyncio.Task[None] | None = None
        self.__stopped: asyncio.Future[bool] = loop.create_future()

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} timeout={self.timeout} children={len(self.children)}>"

    async def __timeout_task_impl(self) -> None:
        while True:
            # Guard just in case someone changes the value of the timeout at runtime
            if self.timeout is None:
                return

            if self.__timeout_expiry is None:
                self._dispatch_timeout()
                return

            # Check if we've elapsed our currently set timeout
            now = time.monotonic()
            if now >= self.__timeout_expiry:
                self._dispatch_timeout()
                return

            # Wait N seconds to see if timeout data has been refreshed
            await asyncio.sleep(self.__timeout_expiry - now)

    def to_components(self) -> list[ActionRowPayload]:
        def key(item: Item[Self]) -> int:
            return item._rendered_row or 0

        children = sorted(self.children, key=key)
        components: list[ActionRowPayload] = []
        for _, group in groupby(children, key=key):
            children = [item.to_component_dict() for item in group]
            if not children:
                continue

            components.append(
                {
                    "type": 1,
                    "id": 0,
                    "components": children,
                }
            )

        return components

    @classmethod
    def from_message(
        cls, message: MessageWithComponents, /, *, timeout: float | None = 180.0
    ) -> View:
        """Converts a message's components into a :class:`View`.

        The :attr:`.Message.components` of a message are read-only
        and separate types from those in the ``disnake.ui`` namespace.
        In order to modify and edit message components they must be
        converted into a :class:`View` first.

        Parameters
        ----------
        message: :class:`~disnake.Message` | :class:`~disnake.ForwardedMessage`
            The message with components to convert into a view.
        timeout: :class:`float` | :data:`None`
            The timeout of the converted view.

        Raises
        ------
        TypeError
            Message contains v2 components, which are not supported by :class:`View`.
            See also :attr:`.MessageFlags.is_components_v2`.

        Returns
        -------
        :class:`View`
            The converted view. This always returns a :class:`View` and not
            one of its subclasses.
        """
        view = View(timeout=timeout)
        # FIXME: preserve rows
        for component in walk_components(message.components):
            if isinstance(component, ActionRowComponent):
                continue
            if not isinstance(component, VIEW_COMPONENT_TYPES):
                # can happen if message uses components v2
                msg = f"Cannot construct view from message - unexpected {component.__class__.__name__}"
                raise TypeError(msg)
            view.add_item(_component_to_item(component))
        return view

    @property
    def _expires_at(self) -> float | None:
        if self.timeout:
            return time.monotonic() + self.timeout
        return None

    def add_item(self, item: Item[Any]) -> Self:
        """Adds an item to the view.

        This function returns the class instance to allow for fluent-style
        chaining.

        Parameters
        ----------
        item: :class:`Item`
            The item to add to the view.

        Raises
        ------
        TypeError
            An :class:`Item` was not passed.
        ValueError
            Maximum number of children has been exceeded (25)
            or the row the item is trying to be added to is full.
        """
        if len(self.children) > 25:
            msg = "maximum number of children exceeded"
            raise ValueError(msg)

        if not isinstance(item, Item):
            msg = f"expected Item not {item.__class__!r}"
            raise TypeError(msg)

        self.__weights.add_item(item)

        item._view = self
        self.children.append(item)
        return self

    def remove_item(self, item: Item[Any]) -> Self:
        """Removes an item from the view.

        This function returns the class instance to allow for fluent-style
        chaining.

        Parameters
        ----------
        item: :class:`Item`
            The item to remove from the view.
        """
        try:
            self.children.remove(item)
        except ValueError:
            pass
        else:
            self.__weights.remove_item(item)
        return self

    def clear_items(self) -> Self:
        """Removes all items from the view.

        This function returns the class instance to allow for fluent-style
        chaining.
        """
        self.children.clear()
        self.__weights.clear()
        return self

    async def interaction_check(self, interaction: MessageInteraction) -> bool:
        """|coro|

        A callback that is called when an interaction happens within the view
        that checks whether the view should process item callbacks for the interaction.

        This is useful to override if, for example, you want to ensure that the
        interaction author is a given user.

        The default implementation of this returns ``True``.

        .. note::

            If an exception occurs within the body then the check
            is considered a failure and :meth:`on_error` is called.

        Parameters
        ----------
        interaction: :class:`.MessageInteraction`
            The interaction that occurred.

        Returns
        -------
        :class:`bool`
            Whether the view children's callbacks should be called.
        """
        return True

    async def on_timeout(self) -> None:
        """|coro|

        A callback that is called when a view's timeout elapses without being explicitly stopped.
        """
        pass

    async def on_error(
        self, error: Exception, item: Item[Self], interaction: MessageInteraction
    ) -> None:
        """|coro|

        A callback that is called when an item's callback or :meth:`interaction_check`
        fails with an error.

        The default implementation prints the traceback to stderr.

        Parameters
        ----------
        error: :class:`Exception`
            The exception that was raised.
        item: :class:`Item`
            The item that failed the dispatch.
        interaction: :class:`.MessageInteraction`
            The interaction that led to the failure.
        """
        print(f"Ignoring exception in view {self} for item {item}:", file=sys.stderr)
        traceback.print_exception(error.__class__, error, error.__traceback__, file=sys.stderr)

    async def _scheduled_task(self, item: Item[Self], interaction: MessageInteraction) -> None:
        try:
            if self.timeout:
                self.__timeout_expiry = time.monotonic() + self.timeout

            allow = await self.interaction_check(interaction)
            if not allow:
                return None

            await item.callback(interaction)
        except Exception as e:
            return await self.on_error(e, item, interaction)

    def _start_listening_from_store(self, store: ViewStore) -> None:
        self.__cancel_callback = partial(store.remove_view)
        if self.timeout:
            loop = asyncio.get_running_loop()
            if self.__timeout_task is not None:
                self.__timeout_task.cancel()

            self.__timeout_expiry = time.monotonic() + self.timeout
            self.__timeout_task = loop.create_task(self.__timeout_task_impl())

    def _dispatch_timeout(self) -> None:
        if self.__stopped.done():
            return

        self.__stopped.set_result(True)
        asyncio.create_task(self.on_timeout(), name=f"disnake-ui-view-timeout-{self.id}")

    def _dispatch_item(self, item: Item[Self], interaction: MessageInteraction) -> None:
        if self.__stopped.done():
            return

        asyncio.create_task(
            self._scheduled_task(item, interaction), name=f"disnake-ui-view-dispatch-{self.id}"
        )

    def refresh(self, components: list[ActionRowComponent[ViewMessageComponent]]) -> None:
        # TODO: this is pretty hacky at the moment, see https://github.com/DisnakeDev/disnake/commit/9384a72acb8c515b13a600592121357e165368da
        old_state: dict[tuple[int, str], Item[Self]] = {
            (item.type.value, item.custom_id): item  # pyright: ignore[reportAttributeAccessIssue]
            for item in self.children
            if item.is_dispatchable()
        }

        children: list[Item[Self]] = []
        for component in (c for row in components for c in row.children):
            older: Item[Self] | None = None
            try:
                older = old_state[component.type.value, component.custom_id]  # pyright: ignore[reportArgumentType]
            except (KeyError, AttributeError):
                # workaround for non-interactive buttons, since they're not part of `old_state`
                if isinstance(component, ButtonComponent):
                    for child in self.children:
                        if not isinstance(child, Button):
                            continue
                        # try finding the corresponding child in this view based on other attributes
                        if (
                            (child.label and child.label == component.label)
                            and (child.url and child.url == component.url)
                        ) or (child.sku_id and child.sku_id == component.sku_id):
                            older = child
                            break

            if older:
                older.refresh_component(component)  # pyright: ignore[reportArgumentType]  # this is fine, pyright is trying to be smart
                children.append(older)
            else:
                # fallback, should not happen as long as implementation covers all cases
                children.append(_component_to_item(component))

        self.children = children

    def stop(self) -> None:
        """Stops listening to interaction events from this view.

        This operation cannot be undone.
        """
        if not self.__stopped.done():
            self.__stopped.set_result(False)

        self.__timeout_expiry = None
        if self.__timeout_task is not None:
            self.__timeout_task.cancel()
            self.__timeout_task = None

        if self.__cancel_callback:
            self.__cancel_callback(self)
            self.__cancel_callback = None

    def is_finished(self) -> bool:
        """Whether the view has finished interacting.

        :return type: :class:`bool`
        """
        return self.__stopped.done()

    def is_dispatching(self) -> bool:
        """Whether the view has been added for dispatching purposes.

        :return type: :class:`bool`
        """
        return self.__cancel_callback is not None

    def is_persistent(self) -> bool:
        """Whether the view is set up as persistent.

        A persistent view only has components with a set ``custom_id``
        (or non-interactive components such as :attr:`~.ButtonStyle.link` or :attr:`~.ButtonStyle.premium` buttons),
        and a :attr:`timeout` set to :data:`None`.

        :return type: :class:`bool`
        """
        return self.timeout is None and all(item.is_persistent() for item in self.children)

    async def wait(self) -> bool:
        """Waits until the view has finished interacting.

        A view is considered finished when :meth:`stop` is called
        or it times out.

        Returns
        -------
        :class:`bool`
            If ``True``, then the view timed out. If ``False`` then
            the view finished normally.
        """
        return await self.__stopped


class ViewStore:
    def __init__(self, state: ConnectionState) -> None:
        # (component_type, message_id, custom_id): (View, Item)
        self._views: dict[tuple[int, int | None, str], tuple[View, Item[Any]]] = {}
        # message_id: View
        self._synced_message_views: dict[int, View] = {}
        self._state: ConnectionState = state

    @property
    def persistent_views(self) -> Sequence[View]:
        views = {view.id: view for view, _ in self._views.values() if view.is_persistent()}
        return list(views.values())

    def __verify_integrity(self) -> None:
        to_remove: list[tuple[int, int | None, str]] = []
        for k, (view, _) in self._views.items():
            if view.is_finished():
                to_remove.append(k)

        for k in to_remove:
            del self._views[k]

    def add_view(self, view: View, message_id: int | None = None) -> None:
        self.__verify_integrity()

        view._start_listening_from_store(self)
        for item in view.children:
            if item.is_dispatchable():
                self._views[item.type.value, message_id, item.custom_id] = (view, item)  # pyright: ignore[reportAttributeAccessIssue]

        if message_id is not None:
            self._synced_message_views[message_id] = view

    def remove_view(self, view: View) -> None:
        for item in view.children:
            if item.is_dispatchable():
                self._views.pop(  # pyright: ignore[reportCallIssue]
                    (item.type.value, item.custom_id),  # pyright: ignore[reportArgumentType, reportAttributeAccessIssue]
                    None,
                )

        for key, value in self._synced_message_views.items():
            if value.id == view.id:
                del self._synced_message_views[key]
                break

    def dispatch(self, interaction: MessageInteraction) -> None:
        self.__verify_integrity()
        message_id: int | None = interaction.message and interaction.message.id
        component_type = try_enum_to_int(interaction.data.component_type)
        custom_id = interaction.data.custom_id
        key = (component_type, message_id, custom_id)
        # Fallback to None message_id searches in case a persistent view
        # was added without an associated message_id
        value = self._views.get(key) or self._views.get((component_type, None, custom_id))
        if value is None:
            return

        view, item = value
        item.refresh_state(interaction)
        view._dispatch_item(item, interaction)

    def is_message_tracked(self, message_id: int) -> bool:
        return message_id in self._synced_message_views

    def remove_message_tracking(self, message_id: int) -> View | None:
        return self._synced_message_views.pop(message_id, None)

    def update_from_message(self, message_id: int, components: Sequence[ComponentPayload]) -> None:
        # pre-req: is_message_tracked == true
        view = self._synced_message_views[message_id]

        rows = [
            _component_factory(d, type=ActionRowComponent[ViewMessageComponent]) for d in components
        ]
        for row in rows:
            if not isinstance(row, ActionRowComponent):
                _log.warning(
                    "cannot update view for message %d, unexpected %s",
                    message_id,
                    row.__class__.__name__,
                )
                return
            for item in row.children:
                if not isinstance(item, VIEW_COMPONENT_TYPES):
                    _log.warning(
                        "cannot update view for message %d, unexpected %s item",
                        message_id,
                        item.__class__.__name__,
                    )
                    return

        view.refresh(rows)
