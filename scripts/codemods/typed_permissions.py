# SPDX-License-Identifier: MIT

import itertools

import libcst as cst
import libcst.matchers as m

from disnake import Permissions

from .base import BaseCodemodCommand

ALL_PERMISSIONS = sorted(Permissions.VALID_FLAGS.keys())

PERMISSION_MATCHERS = m.OneOf(*map(m.Name, ALL_PERMISSIONS))


def get_perm_kwargs(annotation: cst.Annotation) -> list[cst.Param]:
    return [
        cst.Param(
            cst.Name(perm),
            annotation,
            default=cst.Ellipsis(),
        )
        for perm in ALL_PERMISSIONS
    ]


def remove_existing_permissions(params: cst.Parameters, *, is_overload: bool) -> cst.Parameters:
    """Remove all of the existing permissions from the kwargs of the provided cst.Parameters."""
    for param in params.params:
        if m.matches(param.name, PERMISSION_MATCHERS):
            msg = (
                f"an existing permission '{param.name.value}' is defined as a "
                "non-keyword argument in a permission overloaded method."
            )
            raise RuntimeError(msg)

    # unlike params, these may contain generated objects
    # we only have to do this for overloads, as we only change overloads directly
    def is_not_permission(p: cst.Param) -> bool:
        return not m.matches(p.name, PERMISSION_MATCHERS)

    # n.b. this has a small implementation detail that if the first permission in ALL_PERMISSIONS
    # changed or was renamed, then this *may not* remove all permissions from the overloads.
    # this is only true when is_overload is true, but it is unlikely the first permission will change much
    # as such, this is fine for our usecase, IMO.
    if is_overload:
        filter_func = itertools.takewhile
    else:
        filter_func = filter
    existing_kwonly_params = list(
        filter_func(
            is_not_permission,
            params.kwonly_params,
        )
    )

    star_arg = params.star_arg if existing_kwonly_params else cst.MaybeSentinel.DEFAULT
    return params.with_changes(
        kwonly_params=existing_kwonly_params,
        star_arg=star_arg,
    )


class PermissionTypings(BaseCodemodCommand):
    DESCRIPTION: str = "Adds overloads for all permissions."
    CHECK_MARKER: str = "@_overload_with_permissions"

    def leave_ClassDef(self, _: cst.ClassDef, node: cst.ClassDef) -> cst.ClassDef | cst.If:
        # this method manages where PermissionOverwrite defines the typed augmented permissions.
        # in order to type these properly, we destroy that node and recreate it with the proper permissions.
        if not m.matches(node.name, m.Name("PermissionOverwrite")):
            return node

        # we're in the definition of PermissionOverwrite
        body = node.body
        for b in body.children:
            if m.matches(b, m.If(test=m.Name("TYPE_CHECKING"))):
                break
        else:
            msg = "could not find TYPE_CHECKING block in PermissionOverwrite."
            raise RuntimeError(msg)

        og_type_check: cst.If = b  # pyright: ignore[reportAssignmentType]

        body = [
            cst.SimpleStatementLine(
                [
                    cst.AnnAssign(
                        cst.Name(perm),
                        cst.Annotation(
                            cst.BinaryOperation(
                                cst.Name("bool"),
                                cst.BitOr(),
                                cst.Name("None"),
                            )
                        ),
                    )
                ]
            )
            for perm in ALL_PERMISSIONS
        ]

        new_type_check = og_type_check.with_deep_changes(og_type_check.body, body=body)

        return node.deep_replace(og_type_check, new_type_check)

    def visit_FunctionDef(self, node: cst.FunctionDef) -> bool | None:
        # don't recurse into the body of a function
        return False

    def leave_FunctionDef(
        self, _: cst.FunctionDef, node: cst.FunctionDef
    ) -> cst.FlattenSentinel[cst.FunctionDef] | cst.FunctionDef | cst.RemovalSentinel:
        # we don't care about the original node
        has_overload_deco = False
        is_overload = False
        previously_generated = False
        for deco in node.decorators:
            if not isinstance(deco.decorator, cst.Name):
                continue
            name = deco.decorator.value
            if name == "_overload_with_permissions":
                has_overload_deco = True
            elif name == "overload":
                is_overload = True
            elif name == "_generated":
                previously_generated = True

        if previously_generated:
            return cst.RemovalSentinel.REMOVE

        if not has_overload_deco:
            return node

        if not node.params.star_kwarg and not is_overload:
            msg = 'a function cannot be decorated with "_overload_with_permissions" and not take any kwargs unless it is an overload.'
            raise RuntimeError(msg)
        # always true if this isn't an overload
        if node.params.star_kwarg:
            # use the existing annotation if one exists
            annotation = node.params.star_kwarg.annotation
            if annotation is None:
                msg = f"parameter {node.params.star_kwarg.name.value} must be annotated."
                raise RuntimeError(msg)
        # only possible in the case of an overload
        else:
            # use the first permission annotation if it exists, otherwise default to `bool`
            # make a matcher instance of all valid permission names
            for kw_param in node.params.kwonly_params:
                if kw_param.annotation and m.matches(kw_param.name, PERMISSION_MATCHERS):
                    annotation = kw_param.annotation
                    break
            else:
                annotation = cst.Annotation(cst.Name("bool"))

        # get a Params with all of the new params that we should have
        params = remove_existing_permissions(node.params, is_overload=is_overload)
        params = params.with_changes(star_kwarg=None)
        empty_overload_params = params.deep_clone()

        # if this is an instance method, annotate self as NoReturn
        if (
            not is_overload
            and params.params
            and m.matches(params.params[0].name, matcher=m.Name("self"))
        ):
            empty_overload_params = empty_overload_params.with_changes(
                params=[cst.Param(cst.Name("self"), cst.Annotation(cst.Name("NoReturn")))]
            )
            self.add_needed_import("typing", "NoReturn")

        # add the permissions to the kw_only params
        params = params.with_changes(
            kwonly_params=[*params.kwonly_params, *get_perm_kwargs(annotation)]
        )

        if is_overload:
            return node.with_changes(params=params)

        # make an overload before permissions
        empty_overload = node.deep_clone().with_changes(params=empty_overload_params)
        empty_overload = empty_overload.with_changes(
            body=cst.IndentedBlock([cst.SimpleStatementLine([cst.Expr(cst.Ellipsis())])]),
            decorators=[
                cst.Decorator(cst.Name("overload")),
                cst.Decorator(cst.Name("_generated")),
            ],
        )
        # if the decorated method is an overload we make an in-place change and don't add overloads

        overload = empty_overload.deep_clone().with_changes(params=params)

        self.add_needed_import("typing", "overload")
        self.add_needed_import("disnake.utils", "_generated")

        return cst.FlattenSentinel([overload, empty_overload, node])
