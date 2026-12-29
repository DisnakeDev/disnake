# SPDX-License-Identifier: MIT

from __future__ import annotations

import os
from typing import TYPE_CHECKING, ClassVar

from ..colour import Colour
from ..components import ColourPicker as ColourPickerComponent
from ..enums import ComponentType
from ..utils import MISSING
from .item import UIComponent

if TYPE_CHECKING:
    from typing_extensions import Self

__all__ = ("ColourPicker", "ColorPicker")


class ColourPicker(UIComponent):
    r"""Represents a UI colour picker.

    An alias for this exists under ``ColorPicker``.

    This can only be used in a :class:`~.ui.Modal`.

    .. versionadded:: |vnext|

    Parameters
    ----------
    custom_id: :class:`str`
        The ID of the colour picker that gets received during an interaction.
        If not given then one is generated for you.
    required: :class:`bool`
        Whether selecting a colour in this colour picker is required.
        Defaults to ``True``.
    default: :class:`.Colour` | :data:`None`
        The default/initial value of this colour picker.
        Defaults to :data:`None`.
    id: :class:`int`
        The numeric identifier for the component. Must be unique within a modal.
        This is always present in components received from the API.
        If set to ``0`` (the default) when sending a component, the API will assign
        sequential identifiers to the components in the modal.
    """

    __repr_attributes__: ClassVar[tuple[str, ...]] = (
        "custom_id",
        "required",
        "default",
        "id",
    )
    # We have to set this to MISSING in order to overwrite the abstract property from UIComponent
    _underlying: ColourPickerComponent = MISSING

    def __init__(
        self,
        *,
        custom_id: str = MISSING,
        required: bool = True,
        default: Colour | None = None,
        id: int = 0,
    ) -> None:
        custom_id = os.urandom(16).hex() if custom_id is MISSING else custom_id
        self._underlying = ColourPickerComponent._raw_construct(
            type=ComponentType.colour_picker,
            id=id,
            custom_id=custom_id,
            required=required,
            default=default,
        )

    @property
    def custom_id(self) -> str:
        """:class:`str`: The ID of the colour picker that gets received during an interaction."""
        return self._underlying.custom_id

    @custom_id.setter
    def custom_id(self, value: str) -> None:
        self._underlying.custom_id = value

    @property
    def required(self) -> bool:
        """:class:`bool`: Whether the colour picker is required."""
        return self._underlying.required

    @required.setter
    def required(self, value: bool) -> None:
        self._underlying.required = bool(value)

    @property
    def default(self) -> Colour | None:
        """:class:`.Colour` | :data:`None`: The default/initial value of this colour picker."""
        return self._underlying.default

    @default.setter
    def default(self, value: Colour | int | None) -> None:
        if isinstance(value, int):
            colour = Colour(value)
        elif value is None or isinstance(value, Colour):
            colour = value
        else:
            msg = f"Expected Colour, int, or None, received {value.__class__.__name__} instead."
            raise TypeError(msg)
        self._underlying.default = colour

    @classmethod
    def from_component(cls, component: ColourPickerComponent) -> Self:
        return cls(
            custom_id=component.custom_id,
            required=component.required,
            default=component.default,
            id=component.id,
        )


ColorPicker = ColourPicker
