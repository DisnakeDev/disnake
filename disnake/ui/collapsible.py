# SPDX-License-Identifier: MIT

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, cast

from ..components import Collapsible as CollapsibleComponent, CollapsibleComponentItem
from ..enums import ComponentType
from ..utils import copy_doc
from .item import UIComponent, ensure_ui_component

if TYPE_CHECKING:
    from typing_extensions import Self

    from ._types import CollapsibleItemChildUIComponent

__all__ = (
    "Collapsible",
    "CollapsibleItem",
)


class Collapsible(UIComponent):
    r"""Represents a UI collapsible container.

    The child items can be expanded and collapsed (showing/hiding the components they contain).

    .. versionadded:: |vnext|

    Parameters
    ----------
    *items: :class:`CollapsibleItem`
        The child items in this collapsible.
    id: :class:`int`
        The numeric identifier for the component. Must be unique within a message.
        This is always present in components received from the API.
        If set to ``0`` (the default) when sending a component, the API will assign
        sequential identifiers to the components in the message.

    Attributes
    ----------
    items: :class:`list`\[:class:`CollapsibleItem`]
        The child items in this collapsible.
    """

    __repr_attributes__: ClassVar[tuple[str, ...]] = (
        "items",
        "_id",
    )

    def __init__(
        self,
        *items: CollapsibleItem,
        id: int = 0,
    ) -> None:
        self._id: int = id

        for i in items:
            if not isinstance(i, CollapsibleItem):
                msg = f"Collapsible expected CollapsibleItem items, got {i.__class__.__name__}."
                raise TypeError(msg)
        self.items: list[CollapsibleItem] = list(items)

    # these are reimplemented here to store the value in a separate attribute,
    # since `Collapsible` lazily constructs `_underlying`, unlike most components
    @property
    @copy_doc(UIComponent.id)
    def id(self) -> int:
        return self._id

    @id.setter
    def id(self, value: int) -> None:
        self._id = value

    @property
    def _underlying(self) -> CollapsibleComponent:
        return CollapsibleComponent._raw_construct(
            type=ComponentType.collapsible,
            id=self._id,
            items=[item._underlying for item in self.items],
        )

    @classmethod
    def from_component(cls, collapsible: CollapsibleComponent) -> Self:
        return cls(
            *(CollapsibleItem.from_component_data(i) for i in collapsible.items),
            id=collapsible.id,
        )


class CollapsibleItem:
    r"""Represents an item inside a :class:`Collapsible` component.

    .. versionadded:: |vnext|

    Parameters
    ----------
    label: :class:`str`
        The item label.
    *children: :class:`~.ui.ActionRow` | :class:`~.ui.Section` | :class:`~.ui.TextDisplay` | :class:`~.ui.MediaGallery` | :class:`~.ui.File` | :class:`~.ui.Separator`
        The child components in this item.
    description: :class:`str` | :data:`None`
        The item description, if any.
    expanded: :class:`bool`
        Whether the item is pre-expanded.
        Defaults to ``False``.

    Attributes
    ----------
    label: :class:`str`
        The item label.
    description: :class:`str` | :data:`None`
        The item description, if any.
    expanded: :class:`bool`
        Whether the item is pre-expanded.
    children: :class:`list`\[:class:`~.ui.ActionRow` | :class:`~.ui.Section` | :class:`~.ui.TextDisplay` | :class:`~.ui.MediaGallery` | :class:`~.ui.File` | :class:`~.ui.Separator`]
        The child components in this item.
    """

    __slots__: tuple[str, ...] = (
        "label",
        "description",
        "expanded",
        "children",
    )

    def __init__(
        self,
        label: str,  # XXX: maybe make this kw-only, despite always being required?
        *children: CollapsibleItemChildUIComponent,
        description: str | None = None,
        expanded: bool = False,
    ) -> None:
        self.label: str = label
        self.description: str | None = description
        self.expanded: bool = expanded
        self.children: list[CollapsibleItemChildUIComponent] = [
            ensure_ui_component(c, "children[]") for c in children
        ]

    @property
    def _underlying(self) -> CollapsibleComponentItem:
        item = CollapsibleComponentItem.__new__(CollapsibleComponentItem)
        item.label = self.label
        item.description = self.description
        item.expanded = self.expanded
        # `ActionRow._underlying` always returning `ActionRow[*ChildComponent]` rather than
        # `ActionRow[*MessageComponent]` here makes this difficult
        item.children = [c._underlying for c in self.children]  # pyright: ignore[reportAttributeAccessIssue]
        return item

    @classmethod
    def from_component_data(cls, item: CollapsibleComponentItem) -> Self:
        from .action_row import _to_ui_component

        return cls(
            item.label,
            *cast(
                "list[CollapsibleItemChildUIComponent]",
                [_to_ui_component(c) for c in item.children],
            ),
            description=item.description,
            expanded=item.expanded,
        )

    def __repr__(self) -> str:
        return (
            f"<CollapsibleItem label={self.label!r} description={self.description!r}"
            f" expanded={self.expanded!r} children={self.children!r}>"
        )
