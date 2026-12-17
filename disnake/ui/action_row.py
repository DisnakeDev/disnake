# SPDX-License-Identifier: MIT

from __future__ import annotations

from collections.abc import Generator, Iterator, Mapping, Sequence
from typing import (
    TYPE_CHECKING,
    Any,
    ClassVar,
    Generic,
    NoReturn,
    SupportsIndex,
    cast,
    overload,
)

from typing_extensions import TypeVar

from .. import utils
from ..components import (
    ACTION_ROW_MESSAGE_COMPONENT_TYPES,
    ActionRow as ActionRowComponent,
    ActionRowChildComponent,
    ActionRowMessageComponent as ActionRowMessageComponentRaw,
    Button as ButtonComponent,
    ChannelSelectMenu as ChannelSelectComponent,
    Checkbox as CheckboxComponent,
    CheckboxGroup as CheckboxGroupComponent,
    Component,
    Container as ContainerComponent,
    FileComponent as FileComponent,
    FileUpload as FileUploadComponent,
    Label as LabelComponent,
    MediaGallery as MediaGalleryComponent,
    MentionableSelectMenu as MentionableSelectComponent,
    OverflowMenu as OverflowMenuComponent,
    OverflowMenuItem as OverflowMenuItemComponent,
    RadioGroup as RadioGroupComponent,
    RoleSelectMenu as RoleSelectComponent,
    Section as SectionComponent,
    Separator as SeparatorComponent,
    StringSelectMenu as StringSelectComponent,
    TextDisplay as TextDisplayComponent,
    TextInput as TextInputComponent,
    Thumbnail as ThumbnailComponent,
    UserSelectMenu as UserSelectComponent,
    ViewComponent as ViewComponentRaw,
)
from ..enums import ButtonStyle, ChannelType, ComponentType, TextInputStyle
from ..utils import MISSING, assert_never, copy_doc
from ._types import (
    ActionRowChildT,
    ActionRowMessageComponent,
    ActionRowModalComponent,
    ComponentInput,
    MessageTopLevelComponent,
    MessageWithComponents,
    NonActionRowChildT,
    ViewComponent,
)
from .button import Button
from .checkbox import Checkbox
from .checkbox_group import CheckboxGroup
from .container import Container
from .file import File
from .file_upload import FileUpload
from .item import UIComponent, WrappedComponent
from .label import Label
from .media_gallery import MediaGallery
from .overflow_menu import OverflowMenu, OverflowMenuGroup
from .overflow_menu_item import OverflowMenuItem
from .radio_group import RadioGroup
from .section import Section
from .select import ChannelSelect, MentionableSelect, RoleSelect, StringSelect, UserSelect
from .separator import Separator
from .text_display import TextDisplay
from .text_input import TextInput
from .thumbnail import Thumbnail

if TYPE_CHECKING:
    from typing import TypeAlias

    from typing_extensions import Self

    from ..abc import AnyChannel
    from ..emoji import Emoji
    from ..member import Member
    from ..partial_emoji import PartialEmoji
    from ..role import Role
    from ..types.components import (
        ActionRow as ActionRowPayload,
        MessageTopLevelComponent as MessageTopLevelComponentPayload,
    )
    from ..user import User
    from .select.base import SelectDefaultValueInputType, SelectDefaultValueMultiInputType
    from .select.string import SelectOptionInput

__all__ = (
    "ActionRow",
    "Components",
    "MessageUIComponent",
    "ModalUIComponent",
    "MessageActionRow",
    "ModalActionRow",
    "walk_components",
    "components_from_message",
)

# FIXME(3.0): legacy
MessageUIComponent: TypeAlias = ActionRowMessageComponent
ModalUIComponent: TypeAlias = ActionRowModalComponent
Components: TypeAlias = ComponentInput[ActionRowChildT, NoReturn]

MessageActionRowT = TypeVar(
    "MessageActionRowT", bound="ActionRow[ActionRowMessageComponent]", infer_variance=True
)
ModalActionRowT = TypeVar(
    "ModalActionRowT", bound="ActionRow[ActionRowModalComponent]", infer_variance=True
)

# TODO(3.0): deprecate ActionRowModalComponent
ActionRowChildDefaultT = TypeVar(
    "ActionRowChildDefaultT",
    ActionRowMessageComponent,
    ActionRowModalComponent,
    infer_variance=True,
    default=ActionRowMessageComponent,
)


class ActionRow(UIComponent, Generic[ActionRowChildDefaultT]):
    r"""Represents a UI action row. Useful for lower level component manipulation.

    .. collapse:: operations

        .. describe:: x[i]

            Returns the component at position ``i``. Also supports slices.

            .. versionadded:: 2.6

        .. describe:: len(x)

            Returns the number of components in this row.
            Note that this means empty rows will be considered falsy.

            .. versionadded:: 2.6

        .. describe:: iter(x)

            Returns an iterator for the components in this row.

            .. versionadded:: 2.6

    To add/remove components to/from an action row,
    either use the action row's methods like :meth:`append_item` (which perform some validation),
    or access the :attr:`.children` list and use its methods directly.

    To handle interactions created by components sent in action rows or entirely independently,
    event listeners must be used. For buttons, selects, and overflow menus, the relevant events are
    :func:`disnake.on_button_click`, :func:`disnake.on_dropdown`, and :func:`disnake.on_overflow_menu_click`
    respectively. Alternatively, :func:`disnake.on_message_interaction` can be used for either.
    For modals, the relevant event is :func:`disnake.on_modal_submit`.

    .. versionadded:: 2.4

    .. versionchanged:: 2.6
        Requires and provides stricter typing for contained components.

    Parameters
    ----------
    *components: :class:`~.ui.Button` | :class:`~.ui.StringSelect` | :class:`~.ui.UserSelect` | :class:`~.ui.RoleSelect` | :class:`~.ui.MentionableSelect` | :class:`~.ui.ChannelSelect` | :class:`~.ui.OverflowMenu`
        The components of this action row.

        .. versionchanged:: 2.6
            Components can now be either valid in the context of a message, or in the
            context of a modal. Combining components from both contexts is not supported.
    id: :class:`int`
        The numeric identifier for the component. Must be unique within a message.
        This is always present in components received from the API.
        If set to ``0`` (the default) when sending a component, the API will assign
        sequential identifiers to the components in the message.

        .. versionadded:: 2.11

    Attributes
    ----------
    children: :class:`list`\[:class:`~.ui.Button` | :class:`~.ui.StringSelect` | :class:`~.ui.UserSelect` | :class:`~.ui.RoleSelect` | :class:`~.ui.MentionableSelect` | :class:`~.ui.ChannelSelect` | :class:`~.ui.OverflowMenu`]
        A list of UI components stored in this action row.

        .. versionchanged:: 2.6
            Returns an immutable sequence instead of a list.

        .. versionchanged:: |vnext|
            This is now a public attribute that holds a (mutable) list.
    """

    __repr_attributes__: ClassVar[tuple[str, ...]] = ("children", "_id")

    def __init__(self, *components: ActionRowChildDefaultT, id: int = 0) -> None:
        self._id: int = id
        self.children: list[ActionRowChildDefaultT] = []

        for component in components:
            if not isinstance(component, WrappedComponent):
                msg = f"components should be of type WrappedComponent, got {component.__class__.__name__}."
                raise TypeError(msg)
            self.append_item(component)

    def __len__(self) -> int:
        return len(self.children)

    # override id property of the base type; store the value in a separate attribute,
    # since `ActionRow` lazily constructs `_underlying`, unlike most components
    @property
    @copy_doc(UIComponent.id)
    def id(self) -> int:
        return self._id

    @id.setter
    def id(self, value: int) -> None:
        self._id = value

    if not TYPE_CHECKING:

        @property
        @utils.deprecated("Use `.children` instead.")
        def _children(self) -> list[ActionRowChildDefaultT]:
            return self.children

    @property
    def is_v2(self) -> bool:
        # special case, since action rows themselves are v1 but can now contain
        # v2 components (namely, OverflowMenus)
        return any(c.is_v2 for c in self.children)

    @property
    def width(self) -> int:
        return sum(child.width for child in self.children)

    def append_item(self, item: ActionRowChildDefaultT) -> Self:
        """Append a component to the action row. The component's type must match that
        of the action row.

        This function returns the class instance to allow for fluent-style chaining.

        Parameters
        ----------
        item: :class:`WrappedComponent`
            The component to append to the action row.

        Raises
        ------
        ValueError
            The width of the action row exceeds 5.
        """
        self.insert_item(len(self), item)
        return self

    def insert_item(self, index: SupportsIndex, item: ActionRowChildDefaultT) -> Self:
        """Insert a component to the action row at a given index. The component's
        type must match that of the action row.

        This function returns the class instance to allow for fluent-style chaining.

        .. versionadded:: 2.6

        Parameters
        ----------
        index: :class:`~typing.SupportsIndex`
            The index at which to insert the component into the action row.
        item: :class:`WrappedComponent`
            The component to insert into the action row.

        Raises
        ------
        ValueError
            The width of the action row exceeds 5.
        """
        if self.width + item.width > 5:
            msg = "Too many components in this row, can not append a new one."
            raise ValueError(msg)

        self.children.insert(index, item)
        return self

    def add_button(
        self: MessageActionRowT,
        index: SupportsIndex | None = None,
        *,
        style: ButtonStyle = ButtonStyle.secondary,
        label: str | None = None,
        disabled: bool = False,
        custom_id: str | None = None,
        url: str | None = None,
        emoji: str | Emoji | PartialEmoji | None = None,
        sku_id: int | None = None,
        id: int = 0,
    ) -> MessageActionRowT:
        """Add a button to the action row. Can only be used if the action
        row holds message components.

        To append a pre-existing :class:`~disnake.ui.Button` use the
        :meth:`append_item` method instead.

        This function returns the class instance to allow for fluent-style chaining.

        .. versionchanged:: 2.6
            Now allows for inserting at a given index. The default behaviour of
            appending is preserved.

        Parameters
        ----------
        index: :class:`~typing.SupportsIndex`
            The index at which to insert the button into the action row. If not provided,
            this method defaults to appending the button to the action row.
        style: :class:`.ButtonStyle`
            The style of the button.
        custom_id: :class:`str` | :data:`None`
            The ID of the button that gets received during an interaction.
            If this button is for a URL, it does not have a custom ID.
        url: :class:`str` | :data:`None`
            The URL this button sends you to.
        disabled: :class:`bool`
            Whether the button is disabled or not.
        label: :class:`str` | :data:`None`
            The label of the button, if any.
        emoji: :class:`.PartialEmoji` | :class:`.Emoji` | :class:`str` | :data:`None`
            The emoji of the button, if available.
        sku_id: :class:`int` | :data:`None`
            The ID of a purchasable SKU, for premium buttons.
            Premium buttons additionally cannot have a ``label``, ``url``, or ``emoji``.

            .. versionadded:: 2.11
        id: :class:`int`
            The numeric identifier for the component. Must be unique within a message.
            If set to ``0`` (the default) when sending a component, the API will assign
            sequential identifiers to the components in the message.

            .. versionadded:: 2.11

        Raises
        ------
        ValueError
            The width of the action row exceeds 5.
        """
        self.insert_item(
            len(self) if index is None else index,
            Button(
                id=id,
                style=style,
                label=label,
                disabled=disabled,
                custom_id=custom_id,
                url=url,
                emoji=emoji,
                sku_id=sku_id,
            ),
        )
        return self

    def add_string_select(
        self: MessageActionRowT,
        *,
        custom_id: str = MISSING,
        placeholder: str | None = None,
        min_values: int = 1,
        max_values: int = 1,
        options: SelectOptionInput = MISSING,
        disabled: bool = False,
        id: int = 0,
    ) -> MessageActionRowT:
        r"""Add a string select menu to the action row. Can only be used if the action
        row holds message components.

        To append a pre-existing :class:`~disnake.ui.StringSelect` use the
        :meth:`append_item` method instead.

        This function returns the class instance to allow for fluent-style chaining.

        .. versionchanged:: 2.7
            Renamed from ``add_select`` to ``add_string_select``.

        Parameters
        ----------
        custom_id: :class:`str`
            The ID of the select menu that gets received during an interaction.
            If not given then one is generated for you.
        placeholder: :class:`str` | :data:`None`
            The placeholder text that is shown if nothing is selected, if any.
        min_values: :class:`int`
            The minimum number of items that must be chosen for this select menu.
            Defaults to 1 and must be between 1 and 25.
        max_values: :class:`int`
            The maximum number of items that must be chosen for this select menu.
            Defaults to 1 and must be between 1 and 25.
        options: :class:`~collections.abc.Sequence`\[:class:`disnake.SelectOption` | :class:`str`] | :class:`~collections.abc.Mapping`\[:class:`str`, :class:`str`]
            A list of options that can be selected in this menu. Use explicit :class:`.SelectOption`\s
            for fine-grained control over the options. Alternatively, a list of strings will be treated
            as a list of labels, and a mapping/dict will be treated as a mapping of labels to values.
        disabled: :class:`bool`
            Whether the select is disabled or not.
        id: :class:`int`
            The numeric identifier for the component. Must be unique within a message.
            If set to ``0`` (the default) when sending a component, the API will assign
            sequential identifiers to the components in the message.

            .. versionadded:: 2.11

        Raises
        ------
        ValueError
            The width of the action row exceeds 5.
        """
        self.append_item(
            StringSelect(
                id=id,
                custom_id=custom_id,
                placeholder=placeholder,
                min_values=min_values,
                max_values=max_values,
                options=options,
                disabled=disabled,
            ),
        )
        return self

    add_select = add_string_select  # backwards compatibility

    def add_user_select(
        self: MessageActionRowT,
        *,
        custom_id: str = MISSING,
        placeholder: str | None = None,
        min_values: int = 1,
        max_values: int = 1,
        disabled: bool = False,
        default_values: Sequence[SelectDefaultValueInputType[User | Member]] | None = None,
        id: int = 0,
    ) -> MessageActionRowT:
        r"""Add a user select menu to the action row. Can only be used if the action
        row holds message components.

        To append a pre-existing :class:`~disnake.ui.UserSelect` use the
        :meth:`append_item` method instead.

        This function returns the class instance to allow for fluent-style chaining.

        .. versionadded:: 2.7

        Parameters
        ----------
        custom_id: :class:`str`
            The ID of the select menu that gets received during an interaction.
            If not given then one is generated for you.
        placeholder: :class:`str` | :data:`None`
            The placeholder text that is shown if nothing is selected, if any.
        min_values: :class:`int`
            The minimum number of items that must be chosen for this select menu.
            Defaults to 1 and must be between 1 and 25.
        max_values: :class:`int`
            The maximum number of items that must be chosen for this select menu.
            Defaults to 1 and must be between 1 and 25.
        disabled: :class:`bool`
            Whether the select is disabled. Defaults to ``False``.
        default_values: :class:`~collections.abc.Sequence`\[:class:`~disnake.User` | :class:`.Member` | :class:`.SelectDefaultValue` | :class:`.Object`] | :data:`None`
            The list of values (users/members) that are selected by default.
            If set, the number of items must be within the bounds set by ``min_values`` and ``max_values``.

            .. versionadded:: 2.10
        id: :class:`int`
            The numeric identifier for the component. Must be unique within a message.
            If set to ``0`` (the default) when sending a component, the API will assign
            sequential identifiers to the components in the message.

            .. versionadded:: 2.11

        Raises
        ------
        ValueError
            The width of the action row exceeds 5.
        """
        self.append_item(
            UserSelect(
                id=id,
                custom_id=custom_id,
                placeholder=placeholder,
                min_values=min_values,
                max_values=max_values,
                disabled=disabled,
                default_values=default_values,
            ),
        )
        return self

    def add_role_select(
        self: MessageActionRowT,
        *,
        custom_id: str = MISSING,
        placeholder: str | None = None,
        min_values: int = 1,
        max_values: int = 1,
        disabled: bool = False,
        default_values: Sequence[SelectDefaultValueInputType[Role]] | None = None,
        id: int = 0,
    ) -> MessageActionRowT:
        r"""Add a role select menu to the action row. Can only be used if the action
        row holds message components.

        To append a pre-existing :class:`~disnake.ui.RoleSelect` use the
        :meth:`append_item` method instead.

        This function returns the class instance to allow for fluent-style chaining.

        .. versionadded:: 2.7

        Parameters
        ----------
        custom_id: :class:`str`
            The ID of the select menu that gets received during an interaction.
            If not given then one is generated for you.
        placeholder: :class:`str` | :data:`None`
            The placeholder text that is shown if nothing is selected, if any.
        min_values: :class:`int`
            The minimum number of items that must be chosen for this select menu.
            Defaults to 1 and must be between 1 and 25.
        max_values: :class:`int`
            The maximum number of items that must be chosen for this select menu.
            Defaults to 1 and must be between 1 and 25.
        disabled: :class:`bool`
            Whether the select is disabled. Defaults to ``False``.
        default_values: :class:`~collections.abc.Sequence`\[:class:`.Role` | :class:`.SelectDefaultValue` | :class:`.Object`] | :data:`None`
            The list of values (roles) that are selected by default.
            If set, the number of items must be within the bounds set by ``min_values`` and ``max_values``.

            .. versionadded:: 2.10
        id: :class:`int`
            The numeric identifier for the component. Must be unique within a message.
            If set to ``0`` (the default) when sending a component, the API will assign
            sequential identifiers to the components in the message.

            .. versionadded:: 2.11

        Raises
        ------
        ValueError
            The width of the action row exceeds 5.
        """
        self.append_item(
            RoleSelect(
                id=id,
                custom_id=custom_id,
                placeholder=placeholder,
                min_values=min_values,
                max_values=max_values,
                disabled=disabled,
                default_values=default_values,
            ),
        )
        return self

    def add_mentionable_select(
        self: MessageActionRowT,
        *,
        custom_id: str = MISSING,
        placeholder: str | None = None,
        min_values: int = 1,
        max_values: int = 1,
        disabled: bool = False,
        default_values: Sequence[SelectDefaultValueMultiInputType[User | Member | Role]]
        | None = None,
        id: int = 0,
    ) -> MessageActionRowT:
        r"""Add a mentionable (user/member/role) select menu to the action row. Can only be used if the action
        row holds message components.

        To append a pre-existing :class:`~disnake.ui.MentionableSelect` use the
        :meth:`append_item` method instead.

        This function returns the class instance to allow for fluent-style chaining.

        .. versionadded:: 2.7

        Parameters
        ----------
        custom_id: :class:`str`
            The ID of the select menu that gets received during an interaction.
            If not given then one is generated for you.
        placeholder: :class:`str` | :data:`None`
            The placeholder text that is shown if nothing is selected, if any.
        min_values: :class:`int`
            The minimum number of items that must be chosen for this select menu.
            Defaults to 1 and must be between 1 and 25.
        max_values: :class:`int`
            The maximum number of items that must be chosen for this select menu.
            Defaults to 1 and must be between 1 and 25.
        disabled: :class:`bool`
            Whether the select is disabled. Defaults to ``False``.
        default_values: :class:`~collections.abc.Sequence`\[:class:`~disnake.User` | :class:`.Member` | :class:`.Role` | :class:`.SelectDefaultValue`] | :data:`None`
            The list of values (users/roles) that are selected by default.
            If set, the number of items must be within the bounds set by ``min_values`` and ``max_values``.

            Note that unlike other select menu types, this does not support :class:`.Object`\s due to ambiguities.

            .. versionadded:: 2.10
        id: :class:`int`
            The numeric identifier for the component. Must be unique within a message.
            If set to ``0`` (the default) when sending a component, the API will assign
            sequential identifiers to the components in the message.

            .. versionadded:: 2.11

        Raises
        ------
        ValueError
            The width of the action row exceeds 5.
        """
        self.append_item(
            MentionableSelect(
                id=id,
                custom_id=custom_id,
                placeholder=placeholder,
                min_values=min_values,
                max_values=max_values,
                disabled=disabled,
                default_values=default_values,
            ),
        )
        return self

    def add_channel_select(
        self: MessageActionRowT,
        *,
        custom_id: str = MISSING,
        placeholder: str | None = None,
        min_values: int = 1,
        max_values: int = 1,
        disabled: bool = False,
        channel_types: list[ChannelType] | None = None,
        default_values: Sequence[SelectDefaultValueInputType[AnyChannel]] | None = None,
        id: int = 0,
    ) -> MessageActionRowT:
        r"""Add a channel select menu to the action row. Can only be used if the action
        row holds message components.

        To append a pre-existing :class:`~disnake.ui.ChannelSelect` use the
        :meth:`append_item` method instead.

        This function returns the class instance to allow for fluent-style chaining.

        .. versionadded:: 2.7

        Parameters
        ----------
        custom_id: :class:`str`
            The ID of the select menu that gets received during an interaction.
            If not given then one is generated for you.
        placeholder: :class:`str` | :data:`None`
            The placeholder text that is shown if nothing is selected, if any.
        min_values: :class:`int`
            The minimum number of items that must be chosen for this select menu.
            Defaults to 1 and must be between 1 and 25.
        max_values: :class:`int`
            The maximum number of items that must be chosen for this select menu.
            Defaults to 1 and must be between 1 and 25.
        disabled: :class:`bool`
            Whether the select is disabled. Defaults to ``False``.
        channel_types: :class:`list`\[:class:`.ChannelType`] | :data:`None`
            The list of channel types that can be selected in this select menu.
            Defaults to all types (i.e. :data:`None`).
        default_values: :class:`~collections.abc.Sequence`\[:class:`.abc.GuildChannel` | :class:`.Thread` | :class:`.abc.PrivateChannel` | :class:`.PartialMessageable` | :class:`.SelectDefaultValue` | :class:`.Object`] | :data:`None`
            The list of values (channels) that are selected by default.
            If set, the number of items must be within the bounds set by ``min_values`` and ``max_values``.

            .. versionadded:: 2.10
        id: :class:`int`
            The numeric identifier for the component. Must be unique within a message.
            If set to ``0`` (the default) when sending a component, the API will assign
            sequential identifiers to the components in the message.

            .. versionadded:: 2.11

        Raises
        ------
        ValueError
            The width of the action row exceeds 5.
        """
        self.append_item(
            ChannelSelect(
                id=id,
                custom_id=custom_id,
                placeholder=placeholder,
                min_values=min_values,
                max_values=max_values,
                disabled=disabled,
                channel_types=channel_types,
                default_values=default_values,
            ),
        )
        return self

    @utils.deprecated('Use `Label("<text>", TextInput(...))` instead.')
    def add_text_input(
        self: ModalActionRowT,  # pyright: ignore[reportGeneralTypeIssues]
        *,
        label: str,
        custom_id: str,
        style: TextInputStyle = TextInputStyle.short,
        placeholder: str | None = None,
        value: str | None = None,
        required: bool = True,
        min_length: int | None = None,
        max_length: int | None = None,
        id: int = 0,
    ) -> ModalActionRowT:
        """Add a text input to the action row. Can only be used if the action
        row holds modal components.

        To append a pre-existing :class:`~disnake.ui.TextInput` use the
        :meth:`append_item` method instead.

        This function returns the class instance to allow for fluent-style chaining.

        .. versionadded:: 2.4

        .. deprecated:: 2.11
            Use of action rows in modals is deprecated, use
            ``Label("<text>", TextInput(...))`` directly instead.

        Parameters
        ----------
        style: :class:`.TextInputStyle`
            The style of the text input.
        label: :class:`str`
            The label of the text input.
        custom_id: :class:`str`
            The ID of the text input that gets received during an interaction.
        placeholder: :class:`str` | :data:`None`
            The placeholder text that is shown if nothing is entered.
        value: :class:`str` | :data:`None`
            The pre-filled value of the text input.
        required: :class:`bool`
            Whether the text input is required. Defaults to ``True``.
        min_length: :class:`int` | :data:`None`
            The minimum length of the text input.
        max_length: :class:`int` | :data:`None`
            The maximum length of the text input.
        id: :class:`int`
            The numeric identifier for the component. Must be unique within a modal.
            If set to ``0`` (the default) when sending a component, the API will assign
            sequential identifiers to the components in the modal.

            .. versionadded:: 2.11

        Raises
        ------
        ValueError
            The width of the action row exceeds 5.
        """
        self.append_item(
            TextInput(  # pyright: ignore[reportDeprecated]
                id=id,
                label=label,
                custom_id=custom_id,
                style=style,
                placeholder=placeholder,
                value=value,
                required=required,
                min_length=min_length,
                max_length=max_length,
            ),
        )

        return self

    def add_overflow_menu(
        self: MessageActionRowT,
        # TODO: consider accepting lists and/or single OverflowMenuItems as well?
        *groups: OverflowMenuGroup,
        id: int = 0,
        index: SupportsIndex | None = None,
    ) -> MessageActionRowT:
        r"""Add an overflow menu to the action row. Can only be used if the action
        row holds message components.

        To append a pre-existing :class:`~disnake.ui.OverflowMenu` use the
        :meth:`append_item` method instead.

        This function returns the class instance to allow for fluent-style chaining.

        .. versionadded:: |vnext|

        Parameters
        ----------
        *groups: :class:`OverflowMenuGroup`
            The item groups in this overflow menu.
            The total number of :class:`OverflowMenuItem`\s across all groups in this
            component cannot exceed 8 items.
        id: :class:`int`
            The numeric identifier for the component. Must be unique within a message.
            If set to ``0`` (the default) when sending a component, the API will assign
            sequential identifiers to the components in the message.
        index: :class:`~typing.SupportsIndex`
            The index at which to insert the overflow menu into the action row. If not provided,
            this method defaults to appending the overflow menu to the action row.

        Raises
        ------
        ValueError
            The width of the action row exceeds 5.
        """
        self.insert_item(
            len(self) if index is None else index,
            OverflowMenu(*groups, id=id),
        )
        return self

    def clear_items(self) -> Self:
        """Remove all components from the action row.

        This function returns the class instance to allow for fluent-style chaining.

        .. versionadded:: 2.6
        """
        self.children.clear()
        return self

    def remove_item(self, item: ActionRowChildDefaultT) -> Self:
        """Remove a component from the action row.

        This function returns the class instance to allow for fluent-style chaining.

        .. versionadded:: 2.6

        Parameters
        ----------
        item: :class:`WrappedComponent`
            The component to remove from the action row.

        Raises
        ------
        ValueError
            The component could not be found on the action row.
        """
        self.children.remove(item)
        return self

    def pop(self, index: SupportsIndex) -> ActionRowChildDefaultT:
        """Pop the component at the provided index from the action row.

        .. versionadded:: 2.6

        Parameters
        ----------
        index: :class:`~typing.SupportsIndex`
            The index at which to pop the component.

        Raises
        ------
        IndexError
            There is no component at the provided index.
        """
        return self.children.pop(index)

    @property
    def _underlying(self) -> ActionRowComponent[ActionRowChildComponent]:
        return ActionRowComponent._raw_construct(
            type=ComponentType.action_row,
            id=self._id,
            children=[comp._underlying for comp in self.children],
        )

    # narrower return type compared to the base type
    if TYPE_CHECKING:

        def to_component_dict(self) -> ActionRowPayload: ...

    @classmethod
    def from_component(cls, action_row: ActionRowComponent) -> Self:
        return cls(
            *cast(
                "list[ActionRowChildDefaultT]",
                [_to_ui_component(c) for c in action_row.children],
            ),
            id=action_row.id,
        )

    def __delitem__(self, index: SupportsIndex | slice[SupportsIndex | None]) -> None:
        del self.children[index]

    @overload
    def __getitem__(self, index: SupportsIndex) -> ActionRowChildDefaultT: ...

    @overload
    def __getitem__(self, index: slice[SupportsIndex | None]) -> list[ActionRowChildDefaultT]: ...

    def __getitem__(
        self, index: SupportsIndex | slice[SupportsIndex | None]
    ) -> ActionRowChildDefaultT | list[ActionRowChildDefaultT]:
        return self.children[index]

    def __iter__(self) -> Iterator[ActionRowChildDefaultT]:
        return iter(self.children)

    @classmethod
    @utils.deprecated(
        "Use of action rows in modals is deprecated. "
        "Compatible components can be passed directly to modals."
    )
    def with_modal_components(cls, *, id: int = 0) -> ActionRow[ActionRowModalComponent]:
        """Create an empty action row meant to store components compatible with
        :class:`disnake.ui.Modal`. Saves the need to import type specifiers to
        typehint empty action rows.

        .. versionadded:: 2.6

        .. deprecated:: 2.11
            Use of action rows in modals is deprecated, compatible components
            can be passed directly to modals.

        Returns
        -------
        :class:`ActionRow`:
            The newly created empty action row, intended for modal components.
        """
        return ActionRow[ActionRowModalComponent](id=id)

    @classmethod
    def with_message_components(cls, *, id: int = 0) -> ActionRow[ActionRowMessageComponent]:
        """Create an empty action row meant to store components compatible with
        :class:`disnake.Message`. Saves the need to import type specifiers to
        typehint empty action rows.

        .. versionadded:: 2.6

        Returns
        -------
        :class:`ActionRow`:
            The newly created empty action row, intended for message components.
        """
        return ActionRow[ActionRowMessageComponent](id=id)

    @classmethod
    def rows_from_message(
        cls,
        message: MessageWithComponents,
        *,
        strict: bool = True,
    ) -> list[ActionRow[ActionRowMessageComponent]]:
        r"""Create a list of up to 5 action rows from the components on an existing message.

        This will abide by existing component format on the message, including component
        ordering and rows. Components will be transformed to UI kit components, such that
        they can be easily modified and re-sent as action rows.

        .. note::
            This only supports :class:`ActionRow`\s and associated components, i.e. no top-level v2 components.
            See :func:`.ui.components_from_message` for a function that supports all component types.

        .. versionadded:: 2.6

        Parameters
        ----------
        message: :class:`~disnake.Message` | :class:`~disnake.ForwardedMessage`
            The message from which to extract the components.
        strict: :class:`bool`
            Whether or not to raise an exception if an unexpected component type is encountered.

        Raises
        ------
        TypeError
            Strict-mode is enabled, and an unknown component type is encountered
            or message includes top-level v2 components.

        Returns
        -------
        :class:`list`\[:class:`ActionRow`]:
            The action rows parsed from the components on the message.
        """
        rows: list[ActionRow[ActionRowMessageComponent]] = []
        for row in message.components:
            if not isinstance(row, ActionRowComponent):
                # can happen if message uses components v2
                if strict:
                    msg = f"Unexpected top-level component type: {row.type!r}"
                    raise TypeError(msg)
                continue

            rows.append(current_row := ActionRow.with_message_components())
            for component in row.children:
                if item := _message_component_to_item(component):
                    current_row.append_item(item)
                elif strict:
                    msg = f"Encountered unknown component type: {component.type!r}."
                    raise TypeError(msg)

        return rows

    @staticmethod
    def walk_components(
        action_rows: Sequence[ActionRow[ActionRowChildT]],
    ) -> Generator[tuple[ActionRow[ActionRowChildT], ActionRowChildT]]:
        r"""Iterate over the components in a sequence of action rows, yielding each
        individual component together with the action row of which it is a child.

        .. note::
            This only supports :class:`ActionRow`\s, i.e. no v2 components.
            See :func:`.ui.walk_components` for a function that supports all component types.

        .. versionadded:: 2.6

        Parameters
        ----------
        action_rows: :class:`~collections.abc.Sequence`\[:class:`ActionRow`]
            The sequence of action rows over which to iterate.

        Yields
        ------
        :class:`tuple`\[:class:`ActionRow`, :class:`WrappedComponent`]
            A tuple containing an action row and a component of that action row.
        """
        for row in tuple(action_rows):
            for component in tuple(row.children):
                yield row, component


# FIXME(3.0): consider removing
MessageActionRow = ActionRow[ActionRowMessageComponent]
ModalActionRow = ActionRow[ActionRowModalComponent]


# n.b. the typings with `modal = True` are technically slightly off here,
# however this is only used internally and does not affect public typings
@overload
def normalize_components(
    components: ComponentInput[NoReturn, NonActionRowChildT], /, modal: bool = False
) -> Sequence[NonActionRowChildT]: ...


@overload
def normalize_components(
    components: ComponentInput[ActionRowChildT, NonActionRowChildT], /, modal: bool = False
) -> Sequence[ActionRow[ActionRowChildT] | NonActionRowChildT]: ...


def normalize_components(
    components: ComponentInput[ActionRowChildT, NonActionRowChildT], /, modal: bool = False
) -> Sequence[ActionRow[ActionRowChildT] | NonActionRowChildT]:
    """Wraps consecutive actionrow-compatible components or lists in `ActionRow`s,
    while respecting the width limit. Other components are returned as-is.

    If `modal` is `True`, only wraps `TextInput`s in action rows, and returns other (otherwise
    actionrow-compatible) components as-is.
    """
    if not isinstance(components, Sequence):
        components = [components]

    result: list[ActionRow[ActionRowChildT] | NonActionRowChildT] = []
    auto_row: ActionRow[ActionRowChildT] = ActionRow[ActionRowChildT]()

    wrap_types = TextInput if modal else WrappedComponent

    for component in components:
        if isinstance(component, wrap_types):
            # action row child component, try to insert into current row, otherwise create new row
            try:
                auto_row.append_item(component)
            except ValueError:
                result.append(auto_row)
                auto_row = ActionRow[ActionRowChildT](component)
        else:
            if auto_row.width > 0:
                # if the current action row has items, finish it
                result.append(auto_row)
                auto_row = ActionRow[ActionRowChildT]()

            if isinstance(component, UIComponent):
                # append non-actionrow-child components as-is
                # (action rows, v2 components, or actionrow-child components in modals)
                result.append(component)

            elif isinstance(component, Sequence):
                result.append(ActionRow[ActionRowChildT](*component))

            else:
                assert_never(component)
                msg = (
                    "`components` must be a single component, "
                    "a sequence/list of components (or action rows), "
                    "or a nested sequence/list of action row compatible components"
                )
                raise TypeError(msg)

    if auto_row.width > 0:
        result.append(auto_row)

    return result


def normalize_components_to_dict(
    components: ComponentInput[ActionRowChildT, NonActionRowChildT],
) -> tuple[list[MessageTopLevelComponentPayload], bool]:
    """`normalize_components`, but also turns components into dicts.
    Returns ([d1, d2, ...], has_v2_component).
    """
    component_payloads: list[Mapping[str, Any]] = []
    is_v2 = False

    for c in normalize_components(components):
        component_payloads.append(c.to_component_dict())
        is_v2 |= c.is_v2

    return cast("list[MessageTopLevelComponentPayload]", component_payloads), is_v2


ComponentT = TypeVar("ComponentT", Component, UIComponent)


def _walk_internal(component: ComponentT, seen: set[ComponentT]) -> Iterator[ComponentT]:
    if component in seen:
        # prevent infinite recursion in case anyone manages to nest a component in itself
        return
    # add current component, while also creating a copy to allow reusing a component multiple times,
    # as long as it's not within itself
    seen = {*seen, component}

    yield component

    if isinstance(component, (ActionRowComponent, ActionRow)):
        for item in component.children:
            yield from _walk_internal(item, seen)
    elif isinstance(component, (SectionComponent, Section)):
        yield from _walk_internal(component.accessory, seen)
        for item in component.children:
            yield from _walk_internal(item, seen)  # pyright: ignore[reportArgumentType]  # this is fine, pyright loses the conditional type when iterating
    elif isinstance(component, (ContainerComponent, Container)):
        for item in component.children:
            yield from _walk_internal(item, seen)  # pyright: ignore[reportArgumentType]
    elif isinstance(component, (LabelComponent, Label)):
        yield from _walk_internal(component.component, seen)
    elif isinstance(component, (OverflowMenuComponent, OverflowMenu)):
        for group in component.groups:
            for item in group.components:
                yield from _walk_internal(item, seen)  # pyright: ignore[reportArgumentType]


def walk_components(components: Sequence[ComponentT]) -> Iterator[ComponentT]:
    r"""Iterate over given components, yielding each individual component,
    including child components where applicable (e.g. for :class:`ActionRow` and :class:`Container`).

    .. versionadded:: 2.11

    Parameters
    ----------
    components: :class:`~collections.abc.Sequence`\[:class:`~disnake.Component`] | :class:`~collections.abc.Sequence`\[:class:`UIComponent`]
        The sequence of components to iterate over. This supports both :class:`disnake.Component`
        objects and :class:`.ui.UIComponent` objects.

    Yields
    ------
    :class:`~disnake.Component` | :class:`UIComponent`
        A component from the given sequence or child component thereof.
    """
    seen: set[ComponentT] = set()
    for item in components:
        yield from _walk_internal(item, seen)


def components_from_message(message: MessageWithComponents) -> list[MessageTopLevelComponent]:
    r"""Create a list of :class:`UIComponent`\s from the components of an existing message.

    This will abide by existing component format on the message, including component
    ordering. Components will be transformed to UI kit components, such that
    they can be easily modified and re-sent.

    .. versionadded:: 2.11

    Parameters
    ----------
    message: :class:`~disnake.Message` | :class:`~disnake.ForwardedMessage`
        The message from which to extract the components.

    Raises
    ------
    TypeError
        An unknown component type is encountered.

    Returns
    -------
    :class:`list`\[:class:`UIComponent`]:
        The ui components parsed from the components on the message.
    """
    components: list[UIComponent] = [_to_ui_component(c) for c in message.components]
    return cast("list[MessageTopLevelComponent]", components)


UI_COMPONENT_LOOKUP: Mapping[type[Component], type[UIComponent]] = {
    ActionRowComponent: ActionRow,
    ButtonComponent: Button,
    StringSelectComponent: StringSelect,
    TextInputComponent: TextInput,
    UserSelectComponent: UserSelect,
    RoleSelectComponent: RoleSelect,
    MentionableSelectComponent: MentionableSelect,
    ChannelSelectComponent: ChannelSelect,
    SectionComponent: Section,
    TextDisplayComponent: TextDisplay,
    ThumbnailComponent: Thumbnail,
    MediaGalleryComponent: MediaGallery,
    FileComponent: File,
    SeparatorComponent: Separator,
    ContainerComponent: Container,
    LabelComponent: Label,
    FileUploadComponent: FileUpload,
    RadioGroupComponent: RadioGroup,
    CheckboxGroupComponent: CheckboxGroup,
    CheckboxComponent: Checkbox,
    OverflowMenuComponent: OverflowMenu,
    OverflowMenuItemComponent: OverflowMenuItem,
}


def _to_ui_component(component: Component) -> UIComponent:
    try:
        ui_cls = UI_COMPONENT_LOOKUP[type(component)]
    except KeyError:
        # this should never happen
        msg = f"unknown component type: {type(component)}"
        raise TypeError(msg) from None
    else:
        return ui_cls.from_component(component)


@overload
def _message_component_to_item(
    component: ViewComponentRaw,
) -> ViewComponent | None: ...
@overload
def _message_component_to_item(
    component: ActionRowMessageComponentRaw,
) -> ActionRowMessageComponent | None: ...
def _message_component_to_item(
    component: ActionRowMessageComponentRaw,
) -> ActionRowMessageComponent | None:
    if isinstance(component, ACTION_ROW_MESSAGE_COMPONENT_TYPES):
        return _to_ui_component(component)  # pyright: ignore[reportReturnType]

    assert_never(component)
    return None
