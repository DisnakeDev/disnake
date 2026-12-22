# SPDX-License-Identifier: MIT

from __future__ import annotations

from typing import Literal, TypeAlias, TypedDict, Union

from typing_extensions import NotRequired, ReadOnly, Required

from .channel import ChannelType
from .emoji import PartialEmoji
from .snowflake import Snowflake

# refer to ../enums.py or https://docs.discord.com/developers/components/reference#component-object
# for each value's associated component
ComponentType = Literal[
    # v1 components
    1, 2, 3, 4, 5, 6, 7, 8,
    # v2 components
    9, 10, 11, 12, 13, 14, 17,
    # additional modal components
    18, 19, 21, 22, 23,
    # (v2) overflow menu components
    25, 26
]  # fmt: skip
ButtonStyle = Literal[1, 2, 3, 4, 5, 6]
TextInputStyle = Literal[1, 2]
SeparatorSpacing = Literal[1, 2]
OverflowMenuItemStyle = Literal[1, 2, 3]

SelectDefaultValueType = Literal["user", "role", "channel"]


# component type aliases/groupings

# all implemented components
Component = Union[
    "ActionRow",
    "ButtonComponent",
    "AnySelectMenu",
    "TextInput",
    "SectionComponent",
    "TextDisplayComponent",
    "ThumbnailComponent",
    "MediaGalleryComponent",
    "FileComponent",
    "SeparatorComponent",
    "ContainerComponent",
    "LabelComponent",
    "FileUploadComponent",
    "RadioGroupComponent",
    "CheckboxGroupComponent",
    "CheckboxComponent",
    "OverflowMenuComponent",
    "OverflowMenuItemComponent",
]

ActionRowChildComponent = Union[
    "ButtonComponent",
    "AnySelectMenu",
    "TextInput",  # deprecated
    "OverflowMenuComponent",
]

LabelChildComponent = Union[
    "TextInput",
    "AnySelectMenu",
    "FileUploadComponent",
    "RadioGroupComponent",
    "CheckboxGroupComponent",
    "CheckboxComponent",
]

SectionAccessoryComponent = Union[
    "ThumbnailComponent",
    "ButtonComponent",
    "OverflowMenuComponent",
]

# valid message component types (v1/v2)
MessageTopLevelComponentV1: TypeAlias = "ActionRow"
# currently, all v2 components except Thumbnail
MessageTopLevelComponentV2: TypeAlias = Union[
    "SectionComponent",
    "TextDisplayComponent",
    "MediaGalleryComponent",
    "FileComponent",
    "SeparatorComponent",
    "ContainerComponent",
]
MessageTopLevelComponent: TypeAlias = MessageTopLevelComponentV1 | MessageTopLevelComponentV2

# valid modal component types
ModalTopLevelComponent: TypeAlias = Union[
    "ActionRow",  # deprecated
    "TextDisplayComponent",
    "LabelComponent",
]


# base types


class _BaseComponent(TypedDict):
    type: ReadOnly[ComponentType]
    id: int  # note: technically optional when sending, we just default to 0 for simplicity, which is equivalent (https://docs.discord.com/developers/components/reference#anatomy-of-a-component)


class ActionRow(_BaseComponent):
    type: Literal[1]
    components: list[ActionRowChildComponent]


# button


class ButtonComponent(_BaseComponent):
    type: Literal[2]
    style: ButtonStyle
    label: NotRequired[str]
    emoji: NotRequired[PartialEmoji]
    custom_id: NotRequired[str]
    url: NotRequired[str]
    disabled: NotRequired[bool]
    sku_id: NotRequired[Snowflake]


# selects


class SelectOption(TypedDict):
    label: str
    value: str
    description: NotRequired[str]
    emoji: NotRequired[PartialEmoji]
    default: NotRequired[bool]


class SelectDefaultValue(TypedDict):
    id: Snowflake
    type: SelectDefaultValueType


class _SelectMenu(_BaseComponent):
    custom_id: str
    placeholder: NotRequired[str]
    min_values: NotRequired[int]
    max_values: NotRequired[int]
    disabled: NotRequired[bool]
    # This is technically not applicable to string selects, but for simplicity we'll just have it here
    default_values: NotRequired[list[SelectDefaultValue]]
    required: NotRequired[bool]


class BaseSelectMenu(_SelectMenu):
    type: Literal[3, 5, 6, 7, 8]


class StringSelectMenu(_SelectMenu):
    type: Literal[3]
    options: list[SelectOption]


class UserSelectMenu(_SelectMenu):
    type: Literal[5]


class RoleSelectMenu(_SelectMenu):
    type: Literal[6]


class MentionableSelectMenu(_SelectMenu):
    type: Literal[7]


class ChannelSelectMenu(_SelectMenu):
    type: Literal[8]
    channel_types: NotRequired[list[ChannelType]]


AnySelectMenu: TypeAlias = (
    StringSelectMenu | UserSelectMenu | RoleSelectMenu | MentionableSelectMenu | ChannelSelectMenu
)


# modal


class Modal(TypedDict):
    title: str
    custom_id: str
    components: list[ModalTopLevelComponent]


class TextInput(_BaseComponent):
    type: Literal[4]
    custom_id: str
    style: TextInputStyle
    label: NotRequired[str | None]
    min_length: NotRequired[int]
    max_length: NotRequired[int]
    required: NotRequired[bool]
    value: NotRequired[str]
    placeholder: NotRequired[str]


class LabelComponent(_BaseComponent):
    type: Literal[18]
    label: str
    description: NotRequired[str]
    component: LabelChildComponent


class FileUploadComponent(_BaseComponent):
    type: Literal[19]
    custom_id: str
    min_values: NotRequired[int]
    max_values: NotRequired[int]
    required: NotRequired[bool]
    file_types: NotRequired[list[str]]


class _GroupOption(TypedDict):
    value: str
    label: str
    description: NotRequired[str]
    default: NotRequired[bool]


RadioGroupOption = _GroupOption
CheckboxGroupOption = _GroupOption


class RadioGroupComponent(_BaseComponent):
    type: Literal[21]
    custom_id: str
    options: list[RadioGroupOption]  # 2-10
    required: NotRequired[bool]


class CheckboxGroupComponent(_BaseComponent):
    type: Literal[22]
    custom_id: str
    options: list[CheckboxGroupOption]  # 1-10
    min_values: NotRequired[int]
    max_values: NotRequired[int]
    required: NotRequired[bool]


class CheckboxComponent(_BaseComponent):
    type: Literal[23]
    custom_id: str
    default: NotRequired[bool]


# components v2


class UnfurledMediaItem(TypedDict, total=False):
    url: Required[str]  # this is the only field required for sending
    proxy_url: str
    height: int | None
    width: int | None
    placeholder: str
    placeholder_version: int
    flags: int
    content_type: str
    attachment_id: Snowflake


# NOTE: these are type definitions for *sending*, while *receiving* likely has fewer optional fields


class SectionComponent(_BaseComponent):
    type: Literal[9]
    # note: these may be expanded to more component types in the future
    components: list[TextDisplayComponent]
    accessory: SectionAccessoryComponent


class TextDisplayComponent(_BaseComponent):
    type: Literal[10]
    content: str


# note, can't be used at top level, this is exclusively for use in `SectionComponent.accessory`
class ThumbnailComponent(_BaseComponent):
    type: Literal[11]
    media: UnfurledMediaItem
    description: NotRequired[str]
    spoiler: NotRequired[bool]


class MediaGalleryItem(TypedDict):
    media: UnfurledMediaItem
    description: NotRequired[str]
    spoiler: NotRequired[bool]


class MediaGalleryComponent(_BaseComponent):
    type: Literal[12]
    items: list[MediaGalleryItem]


class FileComponent(_BaseComponent):
    type: Literal[13]
    file: UnfurledMediaItem  # only supports `attachment://` urls
    spoiler: NotRequired[bool]
    name: NotRequired[str]  # only provided by api
    size: NotRequired[int]  # only provided by api


class SeparatorComponent(_BaseComponent):
    type: Literal[14]
    divider: NotRequired[bool]
    spacing: NotRequired[SeparatorSpacing]


class ContainerComponent(_BaseComponent):
    type: Literal[17]
    accent_color: NotRequired[int]
    spoiler: NotRequired[bool]
    components: list[
        ActionRow
        | SectionComponent
        | TextDisplayComponent
        | MediaGalleryComponent
        | FileComponent
        | SeparatorComponent
    ]


class OverflowMenuGroup(TypedDict):
    label: NotRequired[str]
    components: list[OverflowMenuItemComponent]


class OverflowMenuComponent(_BaseComponent):
    type: Literal[25]
    groups: list[OverflowMenuGroup]


# note, also can't be used at top level
class OverflowMenuItemComponent(_BaseComponent):
    type: Literal[26]
    custom_id: NotRequired[str]
    label: str
    style: NotRequired[OverflowMenuItemStyle]
    description: NotRequired[str]
    url: NotRequired[str]
    emoji: NotRequired[PartialEmoji]
    disabled: NotRequired[bool]
