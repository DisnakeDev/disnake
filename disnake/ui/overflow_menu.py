# SPDX-License-Identifier: MIT

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, cast

from ..components import OverflowMenu as OverflowMenuComponent, OverflowMenuComponentGroup
from ..enums import ComponentType
from ..utils import copy_doc
from .item import WrappedComponent

if TYPE_CHECKING:
    from typing_extensions import Self

    from .overflow_menu_item import OverflowMenuItem

__all__ = ("OverflowMenu", "OverflowMenuGroup")


class OverflowMenu(WrappedComponent):
    r"""Represents a UI overflow menu.

    This acts similar to a :class:`~.ui.Button`, but opens a menu with multiple items.
    It can be used within a message either in an :class:`~.ui.ActionRow`, or
    as a :attr:`Section.accessory`.

    .. versionadded:: |vnext|

    Parameters
    ----------
    *groups: :class:`OverflowMenuGroup`
        The item groups in this menu (up to 8).
        The total number of :class:`OverflowMenuItem`\s across all groups in this
        component cannot exceed 8 items.
    id: :class:`int`
        The numeric identifier for the component. Must be unique within a message.
        This is always present in components received from the API.
        If set to ``0`` (the default) when sending a component, the API will assign
        sequential identifiers to the components in the message.

    Attributes
    ----------
    groups: :class:`list`\[:class:`OverflowMenuGroup`]
        The item groups in this menu.
    """

    __repr_attributes__: ClassVar[tuple[str, ...]] = (
        "groups",
        "_id",
    )

    def __init__(
        self,
        # TODO: consider accepting lists and/or single OverflowMenuItems as well?
        *groups: OverflowMenuGroup,
        id: int = 0,
    ) -> None:
        self._id: int = id

        for g in groups:
            if not isinstance(g, OverflowMenuGroup):
                msg = f"OverflowMenu expected OverflowMenuGroup items, got {g.__class__.__name__}."
                raise TypeError(msg)
        self.groups: list[OverflowMenuGroup] = list(groups)

    @property
    def width(self) -> int:
        return 1

    @property
    @copy_doc(WrappedComponent.id)
    def id(self) -> int:
        return self._id

    @id.setter
    def id(self, value: int) -> None:
        self._id = value

    @property
    def _underlying(self) -> OverflowMenuComponent:
        return OverflowMenuComponent._raw_construct(
            type=ComponentType.overflow_menu,
            id=self._id,
            groups=[g._underlying for g in self.groups],
        )

    @classmethod
    def from_component(cls, menu: OverflowMenuComponent) -> Self:
        return cls(
            *(OverflowMenuGroup.from_component_data(g) for g in menu.groups),
            id=menu.id,
        )


class OverflowMenuGroup:
    r"""Represents a group of menu items inside an :class:`~.ui.OverflowMenu`.

    .. versionadded:: |vnext|

    Parameters
    ----------
    *components: :class:`OverflowMenuItem`
        The items in this group (up to 8).
        The total number of :class:`OverflowMenuItem`\s across all groups in a
        :class:`OverflowMenu` cannot exceed 8 items.
    label: :class:`str` | :data:`None`
        The group label, if any. Defaults to :data:`None`.

    Attributes
    ----------
    components: :class:`list`\[:class:`OverflowMenuItem`]
        The items in this group.
    label: :class:`str` | :data:`None`
        The group label, if any.
    """

    __slots__: tuple[str, ...] = (
        "label",
        "components",
    )

    def __init__(
        self,
        *components: OverflowMenuItem,
        label: str | None = None,
    ) -> None:
        self.label: str | None = label
        # TODO: double-check "components"/"items" consistency
        self.components: list[OverflowMenuItem] = list(components)

    @property
    def _underlying(self) -> OverflowMenuComponentGroup:
        group = OverflowMenuComponentGroup.__new__(OverflowMenuComponentGroup)
        group.label = self.label
        group.components = [c._underlying for c in self.components]
        return group

    @classmethod
    def from_component_data(cls, group: OverflowMenuComponentGroup) -> Self:
        from .action_row import _to_ui_component

        return cls(
            *cast(
                "list[OverflowMenuItem]",
                [_to_ui_component(c) for c in group.components],
            ),
            label=group.label,
        )

    def __repr__(self) -> str:
        return f"<OverflowMenuGroup components={self.components!r} label={self.label!r}>"
