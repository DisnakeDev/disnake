# SPDX-License-Identifier: MIT

import math
import sys
from collections.abc import Callable
from typing import Annotated, Any, Optional, Union, cast
from unittest import mock

import pytest

import disnake
from disnake import Member, Option, OptionType, Role, User
from disnake.ext import commands
from disnake.ext.commands.params import Injection, Param, _BaseRange, _Range, _String, inject


class TestParamInfo:
    @pytest.mark.parametrize(
        ("annotation", "expected_type", "arg_types"),
        [
            # should accept user or member
            (disnake.abc.User, OptionType.user, [User, Member]),
            (User, OptionType.user, [User, Member]),
            (Union[User, Member], OptionType.user, [User, Member]),  # noqa: UP007
            (User | Member, OptionType.user, [User, Member]),
            # only accepts member, not user
            (Member, OptionType.user, [Member]),
            # only accepts role
            (Role, OptionType.role, [Role]),
            # should accept member or role
            (Union[Member, Role], OptionType.mentionable, [Member, Role]),  # noqa: UP007
            (Member | Role, OptionType.mentionable, [Member, Role]),
            # should accept everything
            (Union[User, Role], OptionType.mentionable, [User, Member, Role]),  # noqa: UP007
            (User | Role, OptionType.mentionable, [User, Member, Role]),
            (Union[User, Member, Role], OptionType.mentionable, [User, Member, Role]),  # noqa: UP007
            (User | Member | Role, OptionType.mentionable, [User, Member, Role]),
            (disnake.abc.Snowflake, OptionType.mentionable, [User, Member, Role]),
        ],
    )
    @pytest.mark.asyncio
    async def test_verify_type(self, annotation, expected_type, arg_types) -> None:
        # tests that the Discord option type is determined correctly,
        # and that valid argument types are accepted
        info = commands.ParamInfo()
        info.parse_annotation(annotation)

        # type should be valid
        assert info.discord_type is expected_type

        for arg_type in arg_types:
            arg_mock = mock.Mock(arg_type)
            assert await info.verify_type(mock.Mock(), arg_mock) is arg_mock

    @pytest.mark.parametrize(
        ("annotation", "arg_types"),
        [
            (Member, [User]),
            (Union[Member, Role], [User]),  # noqa: UP007
            (Member | Role, [User]),
        ],
    )
    @pytest.mark.asyncio
    async def test_verify_type__invalid_member(self, annotation, arg_types) -> None:
        # tests that invalid argument types result in `verify_type` raising an exception
        info = commands.ParamInfo()
        info.parse_annotation(annotation)

        for arg_type in arg_types:
            arg_mock = mock.Mock(arg_type)
            with pytest.raises(commands.errors.MemberNotFound):
                await info.verify_type(mock.Mock(), arg_mock)

    @pytest.mark.parametrize(
        ("bounds", "expected_len"),
        # ((min_value, max_value), (expected_min_length, expected_max_length))
        [
            # positive only
            ((0, ...), (1, None)),
            ((1, ...), (1, None)),
            ((10, ...), (2, None)),
            ((5000, ...), (4, None)),
            ((1, 5), (1, 1)),
            ((1, 10000), (1, 5)),
            # negative only
            ((..., -1), (2, None)),
            ((..., -123), (4, None)),
            ((-10, -1), (2, 3)),
            # crossing zero boundary (min length should always be exactly 1)
            ((-1, ...), (1, None)),
            ((..., 50), (1, None)),
            ((-1, 1), (1, 2)),
            ((-1, 100), (1, 3)),
            ((-100, 50), (1, 4)),
        ],
        ids=repr,
    )
    def test_large_range__bounds_to_max_len(self, bounds, expected_len) -> None:
        info = commands.ParamInfo()
        info.parse_annotation(commands.Range[(commands.LargeInt, *bounds)])

        assert info.large
        assert (info.min_length, info.max_length) == expected_len

    def test_large_int_attempt(self) -> None:
        with pytest.raises(ValueError, match=r"Discord imposes an upper input limit"):
            commands.Range[int, ..., 2**53 - 1]

        # shouldn't fail
        commands.Range[int, ..., 2**53 - 2]


# this uses `Range` for testing `_BaseRange`, `String` should work equally
class TestBaseRange:
    @pytest.mark.parametrize("args", [int, (int,), (int, 1, 2, 3)])
    def test_param_count(self, args) -> None:
        with pytest.raises(TypeError, match=r"`Range` expects 3 arguments"):
            commands.Range[args]

    @pytest.mark.parametrize(
        "value",
        ["int", 42, int | None, Union[int, float], Optional[int]],  # noqa: UP007, UP045
    )
    def test_invalid_type(self, value) -> None:
        with pytest.raises(TypeError, match=r"First `Range` argument must be a type"):
            commands.Range[value, 1, 10]

    @pytest.mark.parametrize("value", ["42", int])
    def test_invalid_bound(self, value) -> None:
        with pytest.raises(TypeError, match=r"min value must be int, float"):
            commands.Range[int, value, 1]

        with pytest.raises(TypeError, match=r"max value must be int, float"):
            commands.Range[int, 1, value]

    def test_invalid_min_max(self) -> None:
        with pytest.raises(ValueError, match=r"`Range` bounds cannot both be empty"):
            commands.Range[int, None, ...]

        with pytest.raises(ValueError, match=r"`Range` minimum \(\d+\) must be less"):
            commands.Range[int, 100, 99]

    @pytest.mark.parametrize("empty", [None, ...])
    def test_ellipsis(self, empty) -> None:
        x: _Range = cast("_Range", commands.Range[int, 1, empty])
        assert x.min_value == 1
        assert x.max_value is None
        assert repr(x) == "Range[int, 1, ...]"

        x = cast("_Range", commands.Range[float, empty, -10])
        assert x.min_value is None
        assert x.max_value == -10
        assert repr(x) == "Range[float, ..., -10]"

    @pytest.mark.parametrize(
        ("create", "expected"),
        [
            (lambda: commands.Range[1, 2], (int, 1, 2)),
            (lambda: commands.Range[0, 10.0], (float, 0, 10.0)),
            (lambda: commands.Range[..., 10.0], (float, None, 10.0)),
            (lambda: commands.String[5, 10], (str, 5, 10)),
        ],
    )
    def test_backwards_compatible(self, create: Callable[[], _BaseRange[Any]], expected) -> None:
        with pytest.warns(DeprecationWarning, match=r"without an explicit type argument"):
            value = create()
        assert (value.underlying_type, value.min_value, value.max_value) == expected


class TestRange:
    def test_disallowed_type(self) -> None:
        with pytest.raises(TypeError, match=r"First `Range` argument must be int/float, not"):
            commands.Range[str, 1, 10]

    def test_int_float_bounds(self) -> None:
        with pytest.raises(TypeError, match=r"Range.* bounds must be int, not float"):
            commands.Range[int, 1.0, 10]

        with pytest.raises(TypeError, match=r"Range.* bounds must be int, not float"):
            commands.Range[int, 1, 10.0]

        with pytest.raises(TypeError, match=r"Range.* bounds must be int, not float"):
            commands.Range[commands.LargeInt, 1, 10.0]

    @pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
    def test_nan(self, value) -> None:
        with pytest.raises(ValueError, match=r"min value may not be NaN, inf, or -inf"):
            commands.Range[float, value, 100]

    def test_valid(self) -> None:
        x: _Range = cast("_Range", commands.Range[int, -1, 2])
        assert x.underlying_type is int

        x = cast("_Range", commands.Range[float, ..., 23.45])
        assert x.underlying_type is float


class TestString:
    def test_disallowed_type(self) -> None:
        with pytest.raises(TypeError, match=r"First `String` argument must be str, not"):
            commands.String[int, 1, 10]

    def test_float_bound(self) -> None:
        with pytest.raises(TypeError, match=r"String bounds must be int, not float"):
            commands.String[str, 1.0, ...]

    def test_negative_bound(self) -> None:
        with pytest.raises(ValueError, match=r"String bounds may not be negative"):
            commands.String[str, -5, 10]

    def test_valid(self) -> None:
        commands.String[str, 10, 10]
        commands.String[str, 100, 1234]
        commands.String[str, 100, ...]


class TestRangeStringParam:
    @pytest.mark.parametrize(
        "annotation", [commands.Range[int, 1, 2], commands.Range[float, ..., 12.3]]
    )
    def test_range(self, annotation: _Range) -> None:
        info = commands.ParamInfo()
        info.parse_annotation(annotation)

        assert info.min_value == annotation.min_value
        assert info.max_value == annotation.max_value
        assert info.type == annotation.underlying_type

    def test_string(self) -> None:
        annotation: _String = cast("_String", commands.String[str, 4, 10])

        info = commands.ParamInfo()
        info.parse_annotation(annotation)

        assert info.min_length == annotation.min_value
        assert info.max_length == annotation.max_value
        assert info.min_value is None
        assert info.max_value is None
        assert info.type == annotation.underlying_type

    @pytest.mark.parametrize(
        "annotation_str",
        [
            "Optional[commands.Range[int, 1, 2]]",
            # 3.10 union syntax
            "commands.Range[int, 1, 2] | None",
        ],
    )
    def test_optional(self, annotation_str) -> None:
        annotation = disnake.utils.resolve_annotation(annotation_str, globals(), None, None)
        assert type(None) in annotation.__args__

        info = commands.ParamInfo()
        info.parse_annotation(annotation)

        assert info.min_value == 1
        assert info.max_value == 2
        assert info.type is int


class TestIsolateSelf:
    def test_function_simple(self) -> None:
        def func(a: int) -> None: ...

        (cog, inter), sig = commands.params.isolate_self(func)
        assert cog is None
        assert inter is None
        assert sig.params.keys() == {"a"}

    def test_function_inter(self) -> None:
        def func(inter: disnake.ApplicationCommandInteraction, a: int) -> None: ...

        (cog, inter), sig = commands.params.isolate_self(func)
        assert cog is None  # should not be set
        assert inter is not None
        assert sig.params.keys() == {"a"}

    def test_unbound_method(self) -> None:
        class Cog(commands.Cog):
            def func(self, inter: disnake.ApplicationCommandInteraction, a: int) -> None: ...

        (cog, inter), sig = commands.params.isolate_self(Cog.func)
        assert cog is not None  # *should* be set here
        assert inter is not None
        assert sig.params.keys() == {"a"}

    # I don't think the param parsing logic ever handles bound methods, but testing for regressions anyway
    def test_bound_method(self) -> None:
        class Cog(commands.Cog):
            def func(self, inter: disnake.ApplicationCommandInteraction, a: int) -> None: ...

        (cog, inter), sig = commands.params.isolate_self(Cog().func)
        assert cog is None  # should not be set here, since method is already bound
        assert inter is not None
        assert sig.params.keys() == {"a"}

    def test_generic(self) -> None:
        def func(inter: disnake.ApplicationCommandInteraction[commands.Bot], a: int) -> None: ...

        (cog, inter), sig = commands.params.isolate_self(func)
        assert cog is None
        assert inter is not None
        assert sig.params.keys() == {"a"}

    def test_inter_union(self) -> None:
        def func(
            inter: commands.Context | disnake.ApplicationCommandInteraction[commands.Bot],
            a: int,
        ) -> None: ...

        (cog, inter), sig = commands.params.isolate_self(func)
        assert cog is None
        assert inter is not None
        assert sig.params.keys() == {"a"}


class TestExpandParams:
    def _collect_params(
        self, func: Callable[..., Any]
    ) -> tuple[list[Option], dict[str, commands.Injection], list[commands.ParamInfo]]:
        _, _, params, injections = commands.params.collect_params(func)
        return [p.to_option() for p in params], injections, params

    @pytest.mark.parametrize("default_value", [..., 67])
    def test_param_as_default(self, default_value: Any) -> None:
        def func(
            num: int = Param(default_value, description="does stuff", ge=7),
        ) -> None: ...

        opts, _, _ = self._collect_params(func)
        assert opts == [
            Option(
                "num", "does stuff", OptionType.integer, required=default_value is ..., min_value=7
            )
        ]

    @pytest.mark.parametrize("default_value", [..., 67])
    def test_param_as_annotated(self, default_value: Any) -> None:
        def func(
            # setting a default this way is technically supported and fine, it just may result
            # in the parameter changing positions as required args must go before optional ones
            num: Annotated[int, Param(default_value, description="does stuff", ge=7)],
        ) -> None: ...

        opts, _, _ = self._collect_params(func)
        assert opts == [
            Option(
                "num", "does stuff", OptionType.integer, required=default_value is ..., min_value=7
            )
        ]

    @pytest.mark.parametrize("param_default", [..., 42])
    def test_param_as_annotated_with_default(self, param_default) -> None:
        def func(
            num: Annotated[int, Param(default=param_default, ge=7)] = 67,
        ) -> None: ...

        opts, _, params = self._collect_params(func)
        assert opts == [Option("num", "-", OptionType.integer, required=False, min_value=7)]
        assert params[0].default == 67

    def test_injection_as_annotated(self) -> None:
        def inject_func(num: int) -> int:
            return num + 1

        def func(
            i: Annotated[int, Injection(inject_func)],
        ) -> None: ...

        _, inj, params = self._collect_params(func)
        # collect_params does not flatten injection functions, expand_params does
        assert params == []
        assert len(inj) == 1

    def test_multiple_param_injection(self) -> None:
        def inject_func(num: int) -> int:
            return num + 1

        def func(
            # this should not work; Param is not supported for injected args
            # (in general, more than one Param/Injection object per parameter not supported for obvious reasons)
            i: Annotated[int, Param()] = inject(inject_func),
        ) -> None: ...

        with pytest.raises(TypeError, match=r"Found more than one"):
            self._collect_params(func)

    @pytest.mark.skipif(sys.version_info < (3, 12), reason="syntax requires py3.12")
    def test_genericalias_param(self) -> None:
        from tests.typealias_helper_module import CoolParam

        def func(
            num: CoolParam[int],
        ) -> None: ...

        opts, _, _ = self._collect_params(func)
        assert opts == [Option("num", "does stuff", OptionType.integer, required=True)]
