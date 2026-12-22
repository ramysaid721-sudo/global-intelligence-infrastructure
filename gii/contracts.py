"""Language-neutral GII Interoperability Contract (GIC) validators.

These validators check structural interoperability only. They do not establish
identity, trust, consent, authenticity, or permission to execute a task.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import urlsplit
import re

GIC_VERSION = "1.0"


def _object(value: Any, name: str, errors: list[str]) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        errors.append(f"{name} must be an object")
        return None
    return value


def _nonempty(value: Any, name: str, errors: list[str]) -> None:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{name} must be a non-empty string")


def _string_list(value: Any, name: str, errors: list[str], *, minimum: int = 0) -> None:
    if not isinstance(value, list) or len(value) < minimum:
        errors.append(f"{name} must be a list with at least {minimum} item(s)")
        return
    for index, item in enumerate(value):
        _nonempty(item, f"{name}[{index}]", errors)


def _timestamp(value: Any, name: str, errors: list[str]) -> None:
    _nonempty(value, name, errors)
    if isinstance(value, str) and value.strip():
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", value) is None:
            errors.append(f"{name} must be an ISO-8601 timestamp with timezone")
            return
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                errors.append(f"{name} must include a timezone")
        except ValueError:
            errors.append(f"{name} must be an ISO-8601 timestamp")


def validate_node_manifest(document: Any) -> list[str]:
    """Return structural errors for a GIC v1 node manifest."""
    errors: list[str] = []
    data = _object(document, "manifest", errors)
    if data is None:
        return errors
    if data.get("gic_version") != GIC_VERSION:
        errors.append(f"gic_version must equal {GIC_VERSION}")
    for field in ("node_id", "name", "version"):
        _nonempty(data.get(field), field, errors)
    implementation = _object(data.get("implementation"), "implementation", errors)
    if implementation is not None:
        _nonempty(implementation.get("language"), "implementation.language", errors)
    capabilities = data.get("capabilities")
    if not isinstance(capabilities, list) or not capabilities:
        errors.append("capabilities must be a non-empty list")
    else:
        seen: set[str] = set()
        for index, item in enumerate(capabilities):
            capability = _object(item, f"capabilities[{index}]", errors)
            if capability is None:
                continue
            for field in ("id", "version", "description"):
                _nonempty(capability.get(field), f"capabilities[{index}].{field}", errors)
            cap_id = capability.get("id")
            if isinstance(cap_id, str) and cap_id:
                if cap_id in seen:
                    errors.append(f"duplicate capability id: {cap_id}")
                seen.add(cap_id)
            _string_list(
                capability.get("scopes", []),
                f"capabilities[{index}].scopes",
                errors,
            )
    protocols = data.get("protocols")
    if not isinstance(protocols, list) or not protocols:
        errors.append("protocols must be a non-empty list")
    else:
        for index, item in enumerate(protocols):
            protocol = _object(item, f"protocols[{index}]", errors)
            if protocol is not None:
                _nonempty(protocol.get("id"), f"protocols[{index}].id", errors)
                _nonempty(protocol.get("version"), f"protocols[{index}].version", errors)
    autonomy = data.get("autonomy_level")
    if not isinstance(autonomy, str) or autonomy not in {f"A{i}" for i in range(6)}:
        errors.append("autonomy_level must be one of A0 through A5")
    privacy = _object(data.get("privacy"), "privacy", errors)
    if privacy is not None:
        if not isinstance(privacy.get("private_memory_shared_by_default"), bool):
            errors.append("privacy.private_memory_shared_by_default must be boolean")
        if "data_classes" in privacy:
            _string_list(privacy["data_classes"], "privacy.data_classes", errors)
    return errors


def validate_task_envelope(document: Any) -> list[str]:
    """Validate a portable task request without interpreting authorization."""
    errors: list[str] = []
    data = _object(document, "task envelope", errors)
    if data is None:
        return errors
    if data.get("gic_version") != GIC_VERSION:
        errors.append(f"gic_version must equal {GIC_VERSION}")
    for field in ("task_id", "idempotency_key"):
        _nonempty(data.get(field), field, errors)
    _timestamp(data.get("created_at"), "created_at", errors)
    issuer = _object(data.get("issuer"), "issuer", errors)
    if issuer is not None:
        _nonempty(issuer.get("node_id"), "issuer.node_id", errors)
    target = _object(data.get("target"), "target", errors)
    if target is not None:
        _nonempty(target.get("capability_id"), "target.capability_id", errors)
        if target.get("node_id") is not None:
            _nonempty(target.get("node_id"), "target.node_id", errors)
    if not isinstance(data.get("input"), dict):
        errors.append("input must be an object")
    constraints = _object(data.get("constraints", {}), "constraints", errors)
    if constraints is not None:
        _string_list(constraints.get("required_scopes", []), "constraints.required_scopes", errors)
        timeout = constraints.get("timeout_seconds")
        if timeout is not None and (
            not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or timeout <= 0
        ):
            errors.append("constraints.timeout_seconds must be a positive number")
    consent = _object(data.get("consent", {}), "consent", errors)
    if consent is not None and consent.get("grant_ref") is not None:
        _nonempty(consent.get("grant_ref"), "consent.grant_ref", errors)
    return errors


def validate_task_result(document: Any) -> list[str]:
    """Validate a portable task result and its evidence/provenance envelope."""
    errors: list[str] = []
    data = _object(document, "task result", errors)
    if data is None:
        return errors
    if data.get("gic_version") != GIC_VERSION:
        errors.append(f"gic_version must equal {GIC_VERSION}")
    for field in ("task_id", "worker_node_id"):
        _nonempty(data.get(field), field, errors)
    if not isinstance(data.get("status"), str) or data.get("status") not in {"succeeded", "failed", "rejected", "cancelled"}:
        errors.append("status must be succeeded, failed, rejected, or cancelled")
    _timestamp(data.get("completed_at"), "completed_at", errors)
    if "output" in data and not isinstance(data["output"], dict):
        errors.append("output must be an object when present")
    evidence = data.get("evidence", [])
    if not isinstance(evidence, list):
        errors.append("evidence must be a list")
    else:
        for index, item in enumerate(evidence):
            record = _object(item, f"evidence[{index}]", errors)
            if record is not None:
                for field in ("claim", "source", "method"):
                    _nonempty(record.get(field), f"evidence[{index}].{field}", errors)
    provenance = _object(data.get("provenance", {}), "provenance", errors)
    if provenance is not None:
        _string_list(provenance.get("tools", []), "provenance.tools", errors)
        _string_list(provenance.get("model_ids", []), "provenance.model_ids", errors)
    return errors


def require_valid(validator, document: Any) -> None:
    """Raise ValueError with all structural errors, otherwise return None."""
    errors = validator(document)
    if errors:
        raise ValueError("; ".join(errors))


def validate_registry_entry(document: Any) -> list[str]:
    """Validate GIC 1.0 registry metadata; this does not authenticate publishers."""
    errors: list[str] = []
    data = _object(document, "registry entry", errors)
    if data is None:
        return errors
    if data.get("gic_version") != GIC_VERSION:
        errors.append(f"gic_version must equal {GIC_VERSION}")
    for field in ("registry_entry_id", "node_id", "manifest_uri"):
        _nonempty(data.get(field), field, errors)
    uri = data.get("manifest_uri")
    if isinstance(uri, str) and uri.strip():
        try:
            parsed = urlsplit(uri)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc or not parsed.hostname:
                errors.append("manifest_uri must be a valid absolute HTTP(S) URI")
            else:
                try:
                    _ = parsed.port
                except ValueError:
                    errors.append("manifest_uri must contain a valid port when specified")
        except ValueError:
            errors.append("manifest_uri must be a valid absolute HTTP(S) URI")
    digest = data.get("manifest_digest")
    if not isinstance(digest, str) or re.fullmatch(r"[a-f0-9]{64}", digest) is None:
        errors.append("manifest_digest must be 64 lowercase hexadecimal characters")
    for field in ("published_at", "expires_at"):
        _timestamp(data.get(field), field, errors)
    status = data.get("status")
    if not isinstance(status, str) or status not in {"active", "withdrawn"}:
        errors.append("status must be active or withdrawn")
    published = data.get("published_at")
    expires = data.get("expires_at")
    try:
        published_dt = datetime.fromisoformat(published.replace("Z", "+00:00"))
        expires_dt = datetime.fromisoformat(expires.replace("Z", "+00:00"))
        if published_dt.tzinfo is not None and expires_dt.tzinfo is not None and expires_dt <= published_dt:
            errors.append("expires_at must be later than published_at")
    except (AttributeError, TypeError, ValueError):
        pass
    return errors
