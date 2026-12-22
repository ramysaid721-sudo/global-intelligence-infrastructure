import argparse, json, sys
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(prog="gii")
    sub = parser.add_subparsers(dest="command", required=True)
    val = sub.add_parser("validate-manifest")
    val.add_argument("path")
    args = parser.parse_args()
    if args.command == "validate-manifest":
        data = json.loads(Path(args.path).read_text(encoding="utf-8"))
        required = {"schema_version", "name", "capabilities", "protocols"}
        missing = sorted(required - data.keys())
        if missing:
            print("invalid manifest; missing: " + ", ".join(missing), file=sys.stderr)
            return 1
        print("manifest structure OK (not a cryptographic or trust validation)")
        return 0

if __name__ == "__main__":
    raise SystemExit(main())
