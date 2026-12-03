# SPDX-License-Identifier: MIT

from __future__ import annotations

import os
from typing import TYPE_CHECKING, ClassVar

from ..components import MenuActionItem as MenuActionItemComponent
from ..enums import ComponentType, MenuActionItemStyle
from ..partial_emoji import PartialEmoji, _EmojiTag
from ..utils import MISSING
from .item import UIComponent

if TYPE_CHECKING:
    from typing_extensions import Self

    from ..emoji import Emoji

__all__ = ("MenuActionItem",)


class MenuActionItem(UIComponent):
    r"""Represents a UI menu action item inside an :class:`~.ui.OverflowMenu`.

    .. versionadded:: |vnext|

    Parameters
    ----------
    label: :class:`str`
        The label of the item.
    custom_id: :class:`str` | :data:`None`
        The ID of the item that gets received during an interaction.
        If this item is for a URL, it does not have a custom ID.
    style: :class:`.MenuActionItemStyle`
        The style of the item.
    description: :class:`str` | :data:`None`
        The description of the item.
    url: :class:`str` | :data:`None`
        The URL this item sends you to, if any.
    emoji: :class:`.PartialEmoji` | :class:`.Emoji` | :class:`str` | :data:`None`
        The emoji of the item, if available.
    disabled: :class:`bool`
        Whether the item is disabled.
    id: :class:`int`
        The numeric identifier for the component. Must be unique within a message.
        This is always present in components received from the API.
        If set to ``0`` (the default) when sending a component, the API will assign
        sequential identifiers to the components in the message.
    """

    __repr_attributes__: ClassVar[tuple[str, ...]] = (
        "custom_id",
        "label",
        "style",
        "description",
        "url",
        "emoji",
        "disabled",
    )
    # We have to set this to MISSING in order to overwrite the abstract property from UIComponent
    _underlying: MenuActionItemComponent = MISSING

    def __init__(
        self,
        label: str,
        *,
        custom_id: str | None = None,
        style: MenuActionItemStyle = MenuActionItemStyle.default,
        description: str | None = None,
        url: str | None = None,
        disabled: bool = False,
        emoji: str | Emoji | PartialEmoji | None = None,
        id: int = 0,
    ) -> None:
        if not url:
            custom_id = os.urandom(16).hex()
        elif custom_id:
            msg = "cannot mix url and custom_id with MenuActionItem"
            raise TypeError(msg)

        if url is not None:
            style = MenuActionItemStyle.link

        if emoji is not None:
            if isinstance(emoji, str):
                emoji = PartialEmoji.from_str(emoji)
            elif isinstance(emoji, _EmojiTag):
                emoji = emoji._to_partial()
            else:
                msg = f"expected emoji to be str, Emoji, or PartialEmoji not {emoji.__class__}"
                raise TypeError(msg)

        self._underlying = MenuActionItemComponent._raw_construct(
            type=ComponentType.menu_action_item,
            id=id,
            label=label,
            custom_id=custom_id,
            style=style,
            description=description,
            url=url,
            emoji=emoji,
            disabled=disabled,
        )

    @property
    def label(self) -> str | None:
        """:class:`str`: The label of the item."""
        return self._underlying.label

    @label.setter
    def label(self, value: str) -> None:
        if not value:
            msg = "label cannot be empty"
            raise TypeError(msg)
        self._underlying.label = str(value)

    @property
    def custom_id(self) -> str | None:
        """:class:`str` | :data:`None`: The ID of the item that gets received during an interaction.

        If this item is for a URL, it does not have a custom ID.
        """
        return self._underlying.custom_id

    @custom_id.setter
    def custom_id(self, value: str | None) -> None:
        if value is not None and not isinstance(value, str):
            msg = "custom_id must be None or str"
            raise TypeError(msg)

        self._underlying.custom_id = value

    @property
    def style(self) -> MenuActionItemStyle:
        """:class:`disnake.MenuActionItemStyle`: The style of the item."""
        return self._underlying.style

    @style.setter
    def style(self, value: MenuActionItemStyle) -> None:
        self._underlying.style = value

    @property
    def description(self) -> str | None:
        """:class:`str` | :data:`None`: The description of the item."""
        return self._underlying.description

    @description.setter
    def description(self, value: str | None) -> None:
        if value is not None and not isinstance(value, str):
            msg = "description must be None or str"
            raise TypeError(msg)
        self._underlying.description = value

    @property
    def url(self) -> str | None:
        """:class:`str` | :data:`None`: The URL this item sends you to."""
        return self._underlying.url

    @url.setter
    def url(self, value: str | None) -> None:
        if value is not None and not isinstance(value, str):
            msg = "url must be None or str"
            raise TypeError(msg)
        self._underlying.url = value

    @property
    def emoji(self) -> PartialEmoji | None:
        """:class:`.PartialEmoji` | :data:`None`: The emoji of the item, if available."""
        return self._underlying.emoji

    @emoji.setter
    def emoji(self, value: str | Emoji | PartialEmoji | None) -> None:
        if value is not None:
            if isinstance(value, str):
                self._underlying.emoji = PartialEmoji.from_str(value)
            elif isinstance(value, _EmojiTag):
                self._underlying.emoji = value._to_partial()
            else:
                msg = f"expected str, Emoji, or PartialEmoji, received {value.__class__} instead"
                raise TypeError(msg)
        else:
            self._underlying.emoji = None

    @property
    def disabled(self) -> bool:
        """:class:`bool`: Whether the item is disabled."""
        return self._underlying.disabled

    @disabled.setter
    def disabled(self, value: bool) -> None:
        self._underlying.disabled = bool(value)

    @classmethod
    def from_component(cls, item: MenuActionItemComponent) -> Self:
        return cls(
            label=item.label,
            custom_id=item.custom_id,
            style=item.style,
            description=item.description,
            url=item.url,
            emoji=item.emoji,
            disabled=item.disabled,
            id=item.id,
        )
