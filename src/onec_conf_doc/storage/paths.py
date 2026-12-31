"""Output path helpers for generated markdown."""

from __future__ import annotations

from pathlib import Path

from onec_conf_doc.parser.type_registry import TYPE_TO_FOLDER


def object_type_folder(object_type: str) -> str:
    folder = TYPE_TO_FOLDER.get(object_type, object_type)
    return folder.lower()


def _safe_object_name_parts(name: str) -> tuple[str, ...]:
    """Split object identity into path parts; reject traversal and empty names."""
    normalized = name.replace("\\", "/").strip()
    if not normalized or normalized.startswith("/") or ":" in normalized:
        msg = f"Unsafe metadata object name: {name!r}"
        raise ValueError(msg)
    parts = tuple(part for part in normalized.split("/") if part not in ("", "."))
    if not parts or any(part == ".." for part in parts):
        msg = f"Unsafe metadata object name: {name!r}"
        raise ValueError(msg)
    return parts


def md_path_for_object(docs_dir: Path, object_type: str, name: str) -> Path:
    """docs_dir = output/docs/{configuration_name}/

    Nested subsystem names such as ``Продажи/Розница`` map to nested folders
    (``subsystem/Продажи/Розница.md``). ``..`` is rejected.
    """
    parts = _safe_object_name_parts(name)
    type_dir = docs_dir / object_type_folder(object_type)
    md_path = type_dir.joinpath(*parts[:-1], f"{parts[-1]}.md")
    resolved_docs = docs_dir.resolve()
    resolved_md = md_path.resolve()
    try:
        resolved_md.relative_to(resolved_docs)
    except ValueError as exc:
        msg = f"Markdown path escapes docs dir: {name!r}"
        raise ValueError(msg) from exc
    return md_path
