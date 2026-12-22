import argparse
import json
import sys
from pathlib import Path

from .contracts import (
    validate_node_manifest,
    validate_task_envelope,
    validate_task_result,
    validate_registry_entry,
)
from .publication import validate_project_manifest, validate_publication_request, validate_publication_receipt, validate_publication_plan
from .packaging import build_project_manifest, verify_artifact_records
from .publication_planner import build_publication_plan
from .build import (\n    validate_build_workflow, build_workflow_plan, build_plan_digest,\n)
from .projection import project_workflow_to_gic, validate_projection_context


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
        ("validate-gic-registry-entry", "GIC registry entry"),
        ("validate-gpp-project", "GPP project manifest"),
        ("validate-gpp-publication", "GPP publication request"),
        ("validate-gpp-receipt", "GPP publication receipt"),
        ("validate-gpp-plan", "GPP publication plan"),
        ("validate-upbe-workflow", "UPBE build workflow"),
    ):
        item = sub.add_parser(command)
        item.add_argument("path")
    build_manifest = sub.add_parser("build-gpp-manifest")
    build_manifest.add_argument("root")
    build_manifest.add_argument("metadata")
    build_manifest.add_argument("output")
    build_manifest.add_argument("paths", nargs="+")
    plan_publication = sub.add_parser("plan-gpp-publication")
    plan_publication.add_argument("manifest")
    plan_publication.add_argument("request")
    plan_build = sub.add_parser("plan-upbe-build")
    plan_build.add_argument("workflow")\n    validate_projection = sub.add_parser("validate-upbe-gic")
    validate_projection.add_argument("workflow")
    validate_projection.add_argument("context")
    plan_projection = sub.add_parser("plan-upbe-gic")
    plan_projection.add_argument("workflow")
    plan_projection.add_argument("context")
    digest_build = sub.add_parser("digest-upbe-build")\n    digest_build.add_argument("workflow")
    verify_artifacts = sub.add_parser("verify-gpp-artifacts")
    verify_artifacts.add_argument("root")
    verify_artifacts.add_argument("manifest")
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
    if args.command == "build-gpp-manifest":
        try:
            metadata = json.loads(Path(args.metadata).read_text(encoding="utf-8"))
            manifest = build_project_manifest(args.root, metadata, args.paths)
            Path(args.output).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"could not build GPP project manifest: {exc}", file=sys.stderr)
            return 1
        print(f"GPP project manifest written to {args.output}")
        return 0
    if args.command == "plan-gpp-publication":
        try:
            manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
            request = json.loads(Path(args.request).read_text(encoding="utf-8"))
            plan = build_publication_plan(manifest, request)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"could not build GPP publication plan: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(plan, indent=2, sort_keys=True))
        return 0
    if args.command == "digest-upbe-build":
        try:
            workflow = json.loads(Path(args.workflow).read_text(encoding="utf-8"))
            digest = build_plan_digest(workflow)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"could not digest UPBE plan: {exc}", file=sys.stderr)
            return 1
        print(digest)
        return 0
    if args.command == "plan-upbe-build":
        try:
            workflow = json.loads(Path(args.workflow).read_text(encoding="utf-8"))
            plan = build_workflow_plan(workflow)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"could not build UPBE plan: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(plan, indent=2, sort_keys=True))
        return 0
    if args.command in ("validate-upbe-gic", "plan-upbe-gic"):
        try:
            workflow = json.loads(Path(args.workflow).read_text(encoding="utf-8"))
            context = json.loads(Path(args.context).read_text(encoding="utf-8"))
            errors = validate_build_workflow(workflow) + validate_projection_context(context, workflow)
            if errors:
                print("invalid UPBE-GIC projection context:")
                for error in errors:
                    print(f"- {error}")
                return 1
            if args.command == "validate-upbe-gic":
                print("UPBE-GIC projection context structure OK (identity, capability claims, consent, and authorization remain unverified)")
                return 0
            projection = project_workflow_to_gic(workflow, context)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"could not build UPBE-GIC projection: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(projection, indent=2, sort_keys=True))
        return 0
    if args.command == "verify-gpp-artifacts":
        try:
            manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"could not read JSON: {exc}", file=sys.stderr)
            return 2
        errors = validate_project_manifest(manifest)
        if errors:
            print("invalid GPP project manifest:")
            for error in errors:
                print(f"- {error}")
            return 1
        errors = verify_artifact_records(args.root, manifest["artifacts"])
        if errors:
            print("GPP artifact verification failed:")
            for error in errors:
                print(f"- {error}")
            return 1
        print("GPP artifact bytes match manifest digests and sizes")
        return 0
    validators = {
        "validate-gic-node": (validate_node_manifest, "GIC node manifest"),
        "validate-gic-task": (validate_task_envelope, "GIC task envelope"),
        "validate-gic-result": (validate_task_result, "GIC task result"),
        "validate-gic-registry-entry": (validate_registry_entry, "GIC registry entry"),
        "validate-gpp-project": (validate_project_manifest, "GPP project manifest"),
        "validate-gpp-publication": (validate_publication_request, "GPP publication request"),
        "validate-gpp-receipt": (validate_publication_receipt, "GPP publication receipt"),
        "validate-gpp-plan": (validate_publication_plan, "GPP publication plan"),
        "validate-upbe-workflow": (validate_build_workflow, "UPBE build workflow"),
    }
    validator, label = validators[args.command]
    return _validate_json(args.path, validator, label)


if __name__ == "__main__":
    raise SystemExit(main())
