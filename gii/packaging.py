"""Local artifact hashing and verification for GPP project manifests.

This module never uploads files or accesses platform credentials.
"""
from __future__ import annotations

import hashlib
import mimetypes
import re
from pathlib import Path, PurePosixPath
import stat
from typing import Any, Iterable

_SAFE_RELATIVE_PATH = re.compile(r"^(?!/)(?!.*(?:^|/)\.\.(?:/|$))(?!.*(?:^|/)\.(?:/|$))(?!.*//)[A-Za-z0-9._@+/-]+$")


def _resolve_artifact(root: Path, relative_path: str) -> tuple[Path | None, str | None]:
    if not isinstance(relative_path, str) or not relative_path or "\\" in relative_path:
        return None, "artifact path must be a non-empty POSIX relative path"
    pure = PurePosixPath(relative_path)
    if pure.is_absolute() or any(part in {"", ".", ".."} for part in pure.parts):
        return None, "artifact path must not be absolute or contain dot segments"
    if str(pure) != relative_path:
        return None, "artifact path must be normalized"
    try:
        base = root.resolve(strict=True)
    except OSError:
        return None, "project root does not exist or cannot be resolved"
    candidate = base.joinpath(*pure.parts)
    try:
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(base)
    except (OSError, ValueError):
        return None, "artifact is missing or resolves outside the project root"
    try:
        mode = resolved.stat().st_mode
    except OSError:
        return None, "artifact cannot be inspected"
    if not stat.S_ISREG(mode):
        return None, "artifact must be a regular file"
    return resolved, None


def build_artifact_records(root: str | Path, relative_paths: Iterable[str]) -> list[dict[str, Any]]:
    """Hash selected files beneath root and return deterministic GPP artifact records."""
    if isinstance(relative_paths, (str, bytes)):
        raise ValueError("relative_paths must be an iterable of path strings, not a single string")
    base = Path(root)
    records = []
    seen: set[str] = set()
    for relative_path in relative_paths:
        if not isinstance(relative_path, str):
            raise ValueError("artifact paths must be strings")
        if relative_path in seen:
            raise ValueError(f"duplicate artifact path: {relative_path}")
        seen.add(relative_path)
        resolved, error = _resolve_artifact(base, relative_path)
        if error:
            raise ValueError(f"{relative_path}: {error}")
        raw = resolved.read_bytes()
        media_type = mimetypes.guess_type(relative_path)[0] or "application/octet-stream"
        records.append({
            "path": relative_path,
            "media_type": media_type,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "size_bytes": len(raw),
        })
    return records


def verify_artifact_records(root: str | Path, records: Any) -> list[str]:
    """Verify on-disk bytes against manifest artifact paths, sizes, and SHA-256 digests."""
    if not isinstance(records, list):
        return ["artifacts must be a list"]
    errors = []
    seen: set[str] = set()
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            errors.append(f"artifacts[{index}] must be an object")
            continue
        path = record.get("path")
        if isinstance(path, str) and path in seen:
            errors.append(f"duplicate artifact path: {path}")
            continue
        if isinstance(path, str):
            seen.add(path)
        resolved, error = _resolve_artifact(Path(root), path)
        if error:
            errors.append(f"artifacts[{index}]: {error}")
            continue
        raw = resolved.read_bytes()
        if record.get("sha256") != hashlib.sha256(raw).hexdigest():
            errors.append(f"artifacts[{index}].sha256 does not match file bytes")
        if record.get("size_bytes") != len(raw):
            errors.append(f"artifacts[{index}].size_bytes does not match file bytes")
    return errors


def assemble_project_manifest(metadata: Any, artifacts: Any) -> dict[str, Any]:
    """Assemble and validate a GPP manifest from metadata and verified artifact records."""
    from .publication import GPP_VERSION, validate_project_manifest

    if not isinstance(metadata, dict):
        raise ValueError("project metadata must be an object")
    if not isinstance(artifacts, list) or not artifacts:
        raise ValueError("artifacts must be a non-empty list")
    created_by = metadata.get("created_by_node_id")
    provenance = metadata.get("provenance")
    if provenance is None:
        provenance = {"created_by_node_id": created_by, "model_ids": [], "source_task_ids": []}
    manifest = {
        "gpp_version": GPP_VERSION,
        "project_id": metadata.get("project_id"),
        "title": metadata.get("title"),
        "description": metadata.get("description"),
        "license": metadata.get("license"),
        "visibility": metadata.get("visibility"),
        "created_by_node_id": created_by,
        "artifacts": artifacts,
        "provenance": provenance,
        "publication_policy": metadata.get("publication_policy"),
    }
    errors = validate_project_manifest(manifest)
    if errors:
        raise ValueError("invalid project metadata or artifact records: " + "; ".join(errors))
    return manifest


def build_project_manifest(
    root: str | Path,
    metadata: Any,
    relative_paths: Iterable[str],
) -> dict[str, Any]:
    """Hash selected project files and assemble a validated GPP 1.0 manifest."""
    artifacts = build_artifact_records(root, relative_paths)
    return assemble_project_manifest(metadata, artifacts)
