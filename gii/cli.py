import argparse
import json
import sys
from pathlib import Path

from .publication import validate_project_manifest, validate_publication_request\nfrom .contracts import (
    validate_node_manifest,
    validate_task_envelope,
    validate_task_result,
    validate_registry_entry,
)


def _validate_json(path: str, validator, label: str) -> int:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"could not read JSON: {exc}", file=sys.stderr)
        return 2
    errors = validator(data)
    if errors:
        print(f"invalid {label}:")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"{label} structure OK (not a trust or authorization validation)")
    return 0


def main():
    parser = argparse.ArgumentParser(prog="gii")
    sub = parser.add_subparsers(dest="command", required=True)
    legacy = sub.add_parser("validate-manifest")
    legacy.add_argument("path")
    for command, label in (
        ("validate-gic-node", "GIC node manifest"),
        ("validate-gic-task", "GIC task envelope"),
        ("validate-gic-result", "GIC task result"),
        ("validate-gic-registry-entry", "GIC registry entry"),\n        ("validate-gpp-project", "GPP project manifest"),\n        ("validate-gpp-publication", "GPP publication request"),
        ("validate-gpp-project", "GPP project manifest"),
        ("validate-gpp-publication", "GPP publication request"),
    ):
        item = sub.add_parser(command)
        item.add_argument("path")
    args = parser.parse_args()
    if args.command == "validate-manifest":
        try:
            data = json.loads(Path(args.path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"could not read JSON: {exc}", file=sys.stderr)
            return 2
        required = {"schema_version", "name", "capabilities", "protocols"}
        if not isinstance(data, dict):
            print("invalid legacy manifest: root must be an object")
            return 1
        missing = sorted(required - data.keys())
        if missing:
            print("invalid legacy manifest; missing: " + ", ".join(missing))
            return 1
        print("legacy manifest structure OK (not a trust or authorization validation)")
        return 0
    if args.command == "validate-gic-node":
        return _validate_json(args.path, validate_node_manifest, "GIC node manifest")
    if args.command == "validate-gic-task":
        return _validate_json(args.path, validate_task_envelope, "GIC task envelope")
    if args.command == "validate-gic-result":
        return _validate_json(args.path, validate_task_result, "GIC task result")
    if args.command == "validate-gic-registry-entry":
        return _validate_json(args.path, validate_registry_entry, "GIC registry entry")
    if args.command == "validate-gpp-project":
        return _validate_json(args.path, validate_project_manifest, "GPP project manifest")
    if args.command == "validate-gpp-publication":
        return _validate_json(args.path, validate_publication_request, "GPP publication request")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
from .publication import validate_project_manifest, validate_publication_request
