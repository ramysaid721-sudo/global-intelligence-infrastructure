"""Local stdout-only preview command for UPBE -> GIC projection."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .projection import project_workflow_to_gic


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="gii-project-upbe-gic",
        description="Create a local, non-executable UPBE-to-GIC projection preview.",
    )
    parser.add_argument("workflow", help="UPBE 0.1 workflow JSON file")
    parser.add_argument("context", help="UPBE-to-GIC projection context JSON file")
    args = parser.parse_args()
    try:
        workflow = json.loads(Path(args.workflow).read_text(encoding="utf-8"))
        context = json.loads(Path(args.context).read_text(encoding="utf-8"))
        projection = project_workflow_to_gic(workflow, context)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"could not project UPBE workflow: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(projection, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
