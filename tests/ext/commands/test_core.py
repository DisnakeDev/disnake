# SPDX-License-Identifier: MIT

import pytest
from typing_extensions import assert_type

from disnake.ext import commands
from tests.helpers import reveal_type


class CustomContext(commands.Context): ...


class CustomCog(commands.Cog): ...


class TestDecorators:
    def _test_typing_defaults(self) -> None:
        base = commands.GroupMixin[None]()

        # no cog

        async def f1(ctx: CustomContext, a: int, b: str) -> bool: ...

        for cd in (commands.command(), base.command()):
            reveal_type(
                cd(f1),  # pyright: ignore  # noqa: PGH003
                expected_text="Command[None, (a: int, b: str), bool]",
            )

        for gd in (commands.group(), base.group()):
            reveal_type(
                gd(f1),  # pyright: ignore  # noqa: PGH003
                expected_text="Group[None, (a: int, b: str), bool]",
            )

        # custom cog
        base = commands.GroupMixin[CustomCog]()

        async def f2(_self: CustomCog, ctx: CustomContext, a: int, b: str) -> bool: ...

        for cd in (commands.command(), base.command()):
            reveal_type(
                cd(f2),  # pyright: ignore  # noqa: PGH003
                expected_text="Command[CustomCog, (a: int, b: str), bool]",
            )

        for gd in (commands.group(), base.group()):
            reveal_type(
                gd(f2),  # pyright: ignore  # noqa: PGH003
                expected_text="Group[CustomCog, (a: int, b: str), bool]",
            )

    def _test_typing_cls(self) -> None:
        class CustomCommand(commands.Command): ...

        class CustomGroup(commands.Group): ...

        base = commands.GroupMixin[None]()

        command_decorators = (commands.command(cls=CustomCommand), base.command(cls=CustomCommand))
        group_decorators = (commands.group(cls=CustomGroup), base.group(cls=CustomGroup))

        async def f(ctx: CustomContext, a: int, b: str) -> bool: ...

        for cd in command_decorators:
            assert_type(cd(f), CustomCommand)

        for gd in group_decorators:
            assert_type(gd(f), CustomGroup)

    @pytest.mark.parametrize(
        "decorator",
        [
            commands.has_permissions,
            commands.bot_has_permissions,
            commands.has_guild_permissions,
            commands.bot_has_guild_permissions,
        ],
    )
    def test_has_permissions_invalid_perms(self, decorator) -> None:
        with pytest.raises(TypeError, match=r"'h' is not a valid permission name."):
            decorator(h=True)

        with pytest.raises(TypeError, match=r"'h' and 'i' are not valid permission names."):
            decorator(h=True, i=True)
