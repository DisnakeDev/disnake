# SPDX-License-Identifier: MIT

"""Separate module for some type alias related annotation tests."""

import sys
from typing import TYPE_CHECKING, Annotated, TypeAlias, TypeVar

from disnake.ext import commands

version = sys.version_info  # assign to variable to trick pyright

if TYPE_CHECKING:
    from typing_extensions import TypeAliasType
elif version >= (3, 12):
    # non-3.12 tests shouldn't be using this
    from typing import TypeAliasType

if version >= (3, 12):
    CoolUniqueIntOrStrAlias: TypeAlias = int | str
    ListWithForwardRefAlias = TypeAliasType(
        "ListWithForwardRefAlias", list["CoolUniqueIntOrStrAlias"]
    )

    T = TypeVar("T")
    GenericListAlias = TypeAliasType("GenericListAlias", list[T], type_params=(T,))

    DuplicateAlias = str
    ListWithDuplicateAlias = TypeAliasType("ListWithDuplicateAlias", list["DuplicateAlias"])

    # ext.commands param tests
    # equivalent: type CoolParam[T] = Annotated[T, Param(<...>)]
    CoolParam = TypeAliasType(
        "CoolParam", Annotated[T, commands.Param(description="does stuff")], type_params=(T,)
    )
