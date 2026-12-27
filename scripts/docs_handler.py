"""Griffe extensions for the pyvesync docs.

- `InheritedNotation` marks members inherited from a parent class.
- `InheritedAttributes` adds the parent classes' `Attributes:` items to each
  class docstring, so a subclass docstring only lists its own attributes.
"""

from __future__ import annotations

import contextlib
import logging
from typing import TYPE_CHECKING, Any

from griffe import (
    AliasResolutionError,
    Docstring,
    DocstringSectionAttributes,
    DocstringSectionKind,
    DocstringSectionText,
    Extension,
    GriffeLoader,
)

if TYPE_CHECKING:
    from griffe import Class, DocstringAttribute, DocstringSection, Module, Object


logger = logging.getLogger(__name__)


def _docstring_above(obj: Object) -> str | None:
    with contextlib.suppress(IndexError, KeyError):
        for parent in obj.parent.mro():  # type: ignore[union-attr]
            if obj.name in parent.members and not parent.members[obj.name].is_alias:
                # Use parent of the parent object to avoid linking private methods
                return (
                    f'Inherited From [`{parent.members[obj.name].parent.name}`]'  # type: ignore[union-attr]
                    f'[{parent.members[obj.name].parent.canonical_path}]'  # type: ignore[union-attr]
                )
    return None


def _inherit_docstrings(  # noqa: C901
    obj: Object, loader: GriffeLoader, *, seen: set[str] | None = None
) -> None:
    if seen is None:
        seen = set()

    # if obj.path in seen:
    #     return  # noqa: ERA001

    seen.add(obj.path)

    if obj.is_module:
        for member in obj.members.values():
            if not member.is_alias:
                with contextlib.suppress(AliasResolutionError):
                    _inherit_docstrings(member, loader, seen=seen)  # type: ignore[arg-type]

    elif obj.is_class:
        for member in obj.all_members.values():
            if docstring_above := _docstring_above(member):  # type: ignore[arg-type]
                if member.docstring is None:
                    member.docstring = Docstring(
                        '',
                        parent=member,  # type: ignore[arg-type]
                        parser=loader.docstring_parser,
                        parser_options=loader.docstring_options,
                    )
                sections = member.docstring.parsed

                # Prevent inserting duplicate docstrings
                if (
                    sections
                    and sections[0].kind == 'text'
                    and sections[0].value.startswith('Inherited From')
                ):
                    continue
                sections.insert(0, DocstringSectionText(docstring_above))
                # This adds the Inherited notation to the base class, can't
                # figure out why.
            if member.is_class:
                _inherit_docstrings(member, loader, seen=seen)  # type: ignore[arg-type]


class InheritedNotation(Extension):
    """Griffe extension for inheriting docstrings."""

    def on_package(
        self,
        *,
        pkg: Module,
        loader: GriffeLoader,
        **kwargs: Any,  # noqa: ANN401, ARG002
    ) -> None:
        """Inherit docstrings from parent classes once the whole package is loaded."""
        _inherit_docstrings(pkg, loader)


def _source_sections(cls: Class) -> list[DocstringSection]:
    """Return a class's docstring sections as written in its source.

    The docstring is parsed again from its text, so items an extension already
    added to `cls.docstring.parsed` are not included.
    """
    if cls.docstring is None:
        return []
    return Docstring(
        cls.docstring.value,
        parent=cls,
        parser=cls.docstring.parser,
        parser_options=cls.docstring.parser_options,
    ).parsed


def _merge_inherited_attributes(cls: Class, loader: GriffeLoader) -> None:
    """Append the ancestors' `Attributes:` items that `cls` doesn't list itself.

    The class's own items come first, then each ancestor's in MRO order. An item
    the class lists itself (for example a narrower `state` type) replaces the
    ancestor's item of the same name.
    """
    ancestors: list[Class] = []
    with contextlib.suppress(AliasResolutionError, ValueError):
        ancestors = cls.mro()
    if not ancestors:
        return
    if cls.docstring is None:
        cls.docstring = Docstring(
            '',
            parent=cls,
            parser=loader.docstring_parser,
            parser_options=loader.docstring_options,
        )
    sections = cls.docstring.parsed
    own = next(
        (s for s in sections if s.kind is DocstringSectionKind.attributes), None
    )
    names = {item.name for item in own.value} if own else set()
    inherited: list[DocstringAttribute] = []
    for base in ancestors:
        for section in _source_sections(base):
            if section.kind is not DocstringSectionKind.attributes:
                continue
            for item in section.value:
                if item.name not in names:
                    names.add(item.name)
                    inherited.append(item)
    if not inherited:
        return
    if own is None:
        sections.append(DocstringSectionAttributes(inherited))
    else:
        own.value.extend(inherited)


def _walk_classes(obj: Object, loader: GriffeLoader) -> None:
    """Merge inherited attributes into every class defined under `obj`."""
    for member in obj.members.values():
        if member.is_alias:
            continue
        if member.is_module or member.is_class:
            _walk_classes(member, loader)  # type: ignore[arg-type]
    if obj.is_class:
        _merge_inherited_attributes(obj, loader)  # type: ignore[arg-type]


class InheritedAttributes(Extension):
    """Griffe extension that adds parent class attributes to class docstrings."""

    def on_package(
        self,
        *,
        pkg: Module,
        loader: GriffeLoader,
        **kwargs: Any,  # noqa: ANN401, ARG002
    ) -> None:
        """Merge inherited attributes once the whole package is loaded."""
        _walk_classes(pkg, loader)
