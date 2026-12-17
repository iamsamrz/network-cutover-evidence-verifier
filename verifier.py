"""Replay an offline cutover decision and hash the evidence used."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


EVIDENCE = {
    "plan": "planner-report.json",
    "rollback": "rollback-report.json",
    "checks": "checks.json",
}
DECISIONS = {"proceed": 0, "hold": 1, "roll_back": 3}
FIELDS = ("decision", "evaluated_at", "rollback_deadline", "reasons")


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def read_report(raw):
    report = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys)
    if not isinstance(report, dict) or report.keys() != set(FIELDS):
        raise ValueError("decision report must contain decision, evaluated_at, rollback_deadline, and reasons")
    if not isinstance(report["decision"], str) or report["decision"] not in DECISIONS:
        raise ValueError("unknown decision in report")
    if not isinstance(report["evaluated_at"], str) or not isinstance(report["rollback_deadline"], str):
        raise ValueError("report timestamps must be strings")
    if not isinstance(report["reasons"], list) or any(not isinstance(reason, str) for reason in report["reasons"]):
        raise ValueError("report reasons must be a list of strings")
    return report


def verify(evidence, recorded_path, engine_path):
    files = {role: evidence / name for role, name in EVIDENCE.items()}
    files.update(recorded=recorded_path, engine=engine_path)
    content = {role: file.read_bytes() for role, file in files.items()}
    recorded = read_report(content["recorded"])
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        engine = directory / "engine.py"
        engine.write_bytes(content["engine"])
        args = [sys.executable, "-I", str(engine)]
        for role, name in EVIDENCE.items():
            path = directory / name
            path.write_bytes(content[role])
            args.extend([f"--{role}", str(path)])
        result = subprocess.run(
            [*args, "--at", recorded["evaluated_at"], "--format", "json"],
            capture_output=True, timeout=15, cwd=directory,
        )
    if result.returncode == 2:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(f"decision engine rejected the evidence or decision time: {detail}")
    replayed = read_report(result.stdout)
    if result.returncode != DECISIONS[replayed["decision"]]:
        raise ValueError("decision engine exit code does not match its report")

    differences = [field for field in FIELDS if recorded[field] != replayed[field]]
    return {
        "schema_version": 1,
        "hash_algorithm": "sha256",
        "status": "mismatch" if differences else "verified",
        "recorded_decision": recorded["decision"],
        "replayed_decision": replayed["decision"],
        "evaluated_at": replayed["evaluated_at"],
        "differences": differences,
        "files": {
            role: {"name": file.name, "sha256": hashlib.sha256(content[role]).hexdigest()}
            for role, file in files.items()
        },
    }


def markdown(manifest):
    recorded = manifest["recorded_decision"].replace("_", " ").upper()
    replayed = manifest["replayed_decision"].replace("_", " ").upper()
    lines = [
        "# Cutover evidence verification", "",
        f"**{manifest['status'].upper()}**", "",
        f"- Recorded decision: **{recorded}**",
        f"- Replayed decision: **{replayed}**",
        f"- Fields that differ: {', '.join(manifest['differences']) or 'none'}",
        "", "## Evidence hashes (SHA-256)", "",
    ]
    lines.extend(f"- {role}: `{item['sha256']}`" for role, item in manifest["files"].items())
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path, help="directory of planner, rollback, and checks JSON")
    parser.add_argument("--recorded", required=True, type=Path, help="recorded Go/No-Go JSON report")
    parser.add_argument("--engine", required=True, type=Path, help="trusted Go/No-Go v1.0.0 cutover.py")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args(argv)
    try:
        report = verify(args.evidence, args.recorded, args.engine)
    except (ValueError, OSError, RecursionError, subprocess.TimeoutExpired) as exc:
        print(f"Invalid evidence: {exc}", file=sys.stderr)
        return 2
    print(markdown(report) if args.format == "markdown" else json.dumps(report, indent=2))
    return int(report["status"] == "mismatch")


if __name__ == "__main__":
    sys.exit(main())
