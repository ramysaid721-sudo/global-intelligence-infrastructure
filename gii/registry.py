"""Local registry and plan-only capability planner reference implementation.

This module is an in-process prototype. It does not authenticate publishers,
establish node identity, persist records, verify consent, authorize execution,
or dispatch tasks.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
from typing import Any

from .contracts import validate_node_manifest, validate_registry_entry


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


_DEFAULT_QUERY = object()


def _utc_now(value: datetime | None) -> datetime:
    current = value or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return current.astimezone(timezone.utc)


class LocalCapabilityRegistry:
    """Process-local in-memory registry that verifies digest-bound manifest bytes."""

    def __init__(self) -> None:
        self._records: dict[str, dict[str, Any]] = {}

    def register(
        self,
        entry: Any,
        manifest_bytes: bytes | str,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        errors = validate_registry_entry(entry)
        if errors:
            return {"ok": False, "errors": errors}
        if entry["status"] != "active":
            return {"ok": False, "errors": ["only active entries can be registered"]}
        try:
            current = _utc_now(now)
            published = _parse_time(entry["published_at"])
            expires = _parse_time(entry["expires_at"])
        except (TypeError, ValueError):
            return {"ok": False, "errors": ["invalid registry timestamps"]}
        if published > current:
            return {"ok": False, "errors": ["registry entry is not yet published"]}
        if expires <= current:
            return {"ok": False, "errors": ["registry entry is expired"]}
        if isinstance(manifest_bytes, str):
            raw = manifest_bytes.encode("utf-8")
        elif isinstance(manifest_bytes, bytes):
            raw = manifest_bytes
        else:
            return {"ok": False, "errors": ["manifest_bytes must be UTF-8 text or bytes"]}
        if hashlib.sha256(raw).hexdigest() != entry["manifest_digest"]:
            return {"ok": False, "errors": ["manifest digest mismatch"]}
        try:
            manifest = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {"ok": False, "errors": ["manifest bytes are not valid UTF-8 JSON"]}
        if not isinstance(manifest, dict) or validate_node_manifest(manifest):
            return {"ok": False, "errors": ["manifest is structurally invalid"]}
        if manifest.get("node_id") != entry["node_id"]:
            return {"ok": False, "errors": ["registry node_id does not match manifest node_id"]}
        key = entry["registry_entry_id"]
        if key in self._records:
            return {"ok": False, "errors": ["registry_entry_id already exists"]}
        self._records[key] = {"entry": deepcopy(entry), "manifest": manifest}
        return {"ok": True, "registry_entry_id": key}

    def withdraw(self, registry_entry_id: str) -> dict[str, Any]:
        record = self._records.get(registry_entry_id)
        if record is None:
            return {"ok": False, "error": "not found"}
        record["entry"]["status"] = "withdrawn"
        return {"ok": True}

    def search(
        self,
        query: Any = _DEFAULT_QUERY,
        now: datetime | None = None,
    ) -> list[dict[str, Any]]:
        if query is _DEFAULT_QUERY:
            query = {}
        if not isinstance(query, dict):
            return []
        current = _utc_now(now)
        matches = []
        for record in self._records.values():
            entry, manifest = record["entry"], record["manifest"]
            if entry["status"] != "active" or _parse_time(entry["expires_at"]) <= current:
                continue
            if query.get("node_id") and entry["node_id"] != query["node_id"]:
                continue
            if query.get("capability_id") and not any(
                capability.get("id") == query["capability_id"]
                and (
                    not query.get("capability_version")
                    or capability.get("version") == query["capability_version"]
                )
                for capability in manifest["capabilities"]
            ):
                continue
            if query.get("protocol_id") and not any(
                protocol.get("id") == query["protocol_id"]
                and (
                    not query.get("protocol_version")
                    or protocol.get("version") == query["protocol_version"]
                )
                for protocol in manifest["protocols"]
            ):
                continue
            matches.append({
                "entry": deepcopy(entry),
                "manifest": deepcopy(manifest),
                "trust_level": "self-declared; digest-checked; publisher-unauthenticated",
            })
        return matches


class SafePlanner:
    """Deterministic one-step planner; produces proposals and never executes."""

    def __init__(self, registry: LocalCapabilityRegistry) -> None:
        if not hasattr(registry, "search") or not callable(registry.search):
            raise TypeError("registry.search(query, now) is required")
        self._registry = registry

    def plan(self, request: Any, now: datetime | None = None) -> dict[str, Any]:
        if not isinstance(request, dict):
            return {"status": "invalid", "errors": ["plan request must be an object"]}
        errors = []
        for field in ("plan_id", "task_id", "idempotency_key", "goal", "capability_id"):
            if not isinstance(request.get(field), str) or not request[field].strip():
                errors.append(f"{field} must be a non-empty string")
        scopes = request.get("required_scopes", [])
        if not isinstance(scopes, list) or any(
            not isinstance(scope, str) or not scope.strip() for scope in scopes
        ):
            errors.append("required_scopes must be a list of non-empty strings")
        timeout = request.get("timeout_seconds")
        if timeout is not None:
            try:
                valid_timeout = (
                    not isinstance(timeout, bool)
                    and isinstance(timeout, (int, float))
                    and math.isfinite(timeout)
                    and timeout > 0
                )
            except OverflowError:
                valid_timeout = False
            if not valid_timeout:
                errors.append("timeout_seconds must be a positive finite number")
        for field in ("data_class", "input_ref"):
            if field in request and (
                not isinstance(request[field], str) or not request[field].strip()
            ):
                errors.append(f"{field} must be a non-empty string when present")
        if errors:
            return {"status": "invalid", "errors": errors}

        current = _utc_now(now)
        found = self._registry.search({
            "capability_id": request["capability_id"],
            "capability_version": request.get("capability_version"),
            "protocol_id": request.get("protocol_id"),
            "protocol_version": request.get("protocol_version"),
        }, current)
        candidates = []
        for item in found:
            manifest = item["manifest"]
            capability = next((
                cap for cap in manifest["capabilities"]
                if cap.get("id") == request["capability_id"]
                and (
                    not request.get("capability_version")
                    or cap.get("version") == request["capability_version"]
                )
            ), None)
            if capability is None:
                continue
            if not all(scope in capability.get("scopes", []) for scope in scopes):
                continue
            declared_data_classes = manifest.get("privacy", {}).get("data_classes", [])
            if request.get("data_class") and (
                not isinstance(declared_data_classes, list)
                or request["data_class"] not in declared_data_classes
            ):
                continue
            candidates.append((item, capability))
        candidates.sort(key=lambda pair: pair[0]["entry"]["node_id"])

        if not candidates:
            return {
                "status": "no_candidate",
                "plan_id": request["plan_id"],
                "task_id": request["task_id"],
                "reason": "No active, unexpired registry candidate satisfies capability, protocol, scopes, and data-class constraints.",
            }

        selected, capability = candidates[0]
        protocol = next((
            p for p in selected["manifest"]["protocols"]
            if (not request.get("protocol_id") or p.get("id") == request["protocol_id"])
            and (not request.get("protocol_version") or p.get("version") == request["protocol_version"])
        ), None)
        created_at = current.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        return {
            "status": "proposed",
            "plan_id": request["plan_id"],
            "task_id": request["task_id"],
            "idempotency_key": request["idempotency_key"],
            "created_at": created_at,
            "execution_authorized": False,
            "consent_status": "unverified",
            "approval_required": True,
            "steps": [{
                "step_id": request["plan_id"] + ":step:1",
                "task_id": request["task_id"],
                "target": {
                    "node_id": selected["entry"]["node_id"],
                    "capability_id": capability["id"],
                    "capability_version": capability["version"],
                },
                "protocol": {"id": protocol["id"], "version": protocol["version"]} if protocol else None,
                "dependencies": [],
                "input_ref": request.get("input_ref"),
                "required_scopes": list(scopes),
                "data_class": request.get("data_class"),
                "timeout_seconds": timeout,
                "consent_grant_ref": None,
                "expected_evidence": [],
                "rationale": "Selected by declared compatibility only; node identity and capability claims remain unverified.",
            }],
            "alternatives": [{
                "node_id": item["entry"]["node_id"],
                "registry_entry_id": item["entry"]["registry_entry_id"],
                "trust_level": item["trust_level"],
            } for item, _ in candidates[1:]],
        }
