"""Command line entry points for the data hub."""

from __future__ import annotations

import argparse
import json

from bc_lmis.export.excel import export_excel
from bc_lmis.pipeline import STATUS_PATH, run_pipeline
from bc_lmis.validation.report import validate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bc_lmis", description="BC Labour Market Intelligence System data hub")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "refresh"):
        command = commands.add_parser(name)
        command.add_argument("--dataset", action="append", help="Limit the run to one dataset id. Repeat to select several.")
        command.add_argument("--skip-geometries", action="store_true", help="Skip boundary downloads and rebuild attributes only.")
    commands.add_parser("validate")
    commands.add_parser("status")
    commands.add_parser("export-excel")
    explore = commands.add_parser("explore", help="Run the interactive labour-market explorer.")
    explore.add_argument("--host", default="127.0.0.1")
    explore.add_argument("--port", type=int, default=8050)
    explore.add_argument("--prepare", action="store_true", help="Build the explorer cache and exit.")
    args = parser.parse_args(argv)
    if args.command == "explore":
        from bc_lmis.explorer.app import create_app
        from bc_lmis.explorer.cache import cache_database, ensure_cache

        ensure_cache()
        if args.prepare:
            print(cache_database())
            return 0
        application = create_app()
        application.run(host=args.host, port=args.port, debug=False)
        return 0
    if args.command == "export-excel":
        destination = export_excel()
        print(destination)
        return 0
    if args.command == "validate":
        report = validate()
        print(json.dumps({"issues": report["issues"], "datasets": len(report["datasets"])}, indent=2))
        return 0
    if args.command == "status":
        if not STATUS_PATH.exists():
            print("No pipeline run has been recorded yet.")
            return 0
        status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
        rows = []
        for dataset_id, item in sorted(status.get("datasets", {}).items()):
            rows.append({"dataset": dataset_id, "status": item.get("status"), "detail": item.get("error") or item.get("detail") or item.get("summary")})
        print(json.dumps({"updated_at": status.get("updated_at"), "gold": status.get("gold"), "validation": status.get("validation"), "datasets": rows}, indent=2, default=str))
        return 0
    result = run_pipeline(
        dataset_ids=args.dataset,
        force=args.command == "refresh",
        geometries=not args.skip_geometries,
    )
    failures = [name for name, item in result.get("datasets", {}).items() if item.get("status") == "failed"]
    print(json.dumps({"failures": failures, "gold": result.get("gold"), "validation": result.get("validation")}, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
