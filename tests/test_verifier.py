import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from verifier import EVIDENCE, main, read_report, verify


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
ENGINE = Path(os.environ.get("CUTOVER_ENGINE", ROOT.parent / "network-cutover-go-no-go/cutover.py"))


class VerifierTests(unittest.TestCase):
    def arguments(self, recorded, fmt):
        return ["--evidence", str(EXAMPLES), "--recorded", str(recorded),
                "--engine", str(ENGINE), "--format", fmt]

    def test_cli_outputs_and_hashes(self):
        for name, code, status, label in [
            ("rollback", 0, "verified", "ROLL BACK"),
            ("proceed", 1, "mismatch", "PROCEED"),
        ]:
            with self.subTest(name=name):
                recorded = EXAMPLES / f"recorded-{name}.json"
                args = self.arguments(recorded, "json")
                result = subprocess.run([sys.executable, str(ROOT / "verifier.py"), *args],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, code, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["status"], status)
                self.assertEqual(report["replayed_decision"], "roll_back")
                self.assertEqual(report["differences"], ["decision"] if code else [])
                self.assertEqual(report["evaluated_at"], "2026-12-20T03:35:00+00:00")
                inputs = {role: EXAMPLES / file for role, file in EVIDENCE.items()}
                inputs.update(recorded=recorded, engine=ENGINE)
                self.assertEqual(set(inputs), set(report["files"]))
                for role, file in inputs.items():
                    actual = report["files"][role]
                    self.assertEqual(actual["name"], file.name)
                    self.assertEqual(actual["sha256"], hashlib.sha256(file.read_bytes()).hexdigest())
                for fmt in ("markdown", "json"):
                    with contextlib.redirect_stdout(io.StringIO()) as out:
                        self.assertEqual(main(self.arguments(recorded, fmt)), code)
                    if fmt == "markdown":
                        self.assertIn(f"Recorded decision: **{label}**", out.getvalue())
                        self.assertIn("Replayed decision: **ROLL BACK**", out.getvalue())
                        self.assertIn(report["files"]["recorded"]["sha256"], out.getvalue())
                    else:
                        self.assertEqual(json.loads(out.getvalue()), report)

    def test_report_schema(self):
        base = json.loads((EXAMPLES / "recorded-rollback.json").read_text())
        for payload in [
            b"[]", b"{}", b'{"decision":0,"decision":1}',
            *(json.dumps({**base, **edit}).encode() for edit in [
                {"decision": []}, {"decision": "other"}, {"evaluated_at": 123},
                {"rollback_deadline": None}, {"reasons": 1}, {"reasons": [True]},
            ]),
        ]:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                read_report(payload)

    def test_invalid_input_outputs_no_manifest(self):
        for filename in ("missing.json", "recorded-rollback.json"):
            with self.subTest(filename=filename):
                arguments = self.arguments(EXAMPLES / filename, "json")
                if filename != "missing.json":
                    arguments[arguments.index("--engine") + 1] = str(EXAMPLES / "checks.json")
                with contextlib.redirect_stderr(io.StringIO()) as error, contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(main(arguments), 2)
                self.assertIn("Invalid evidence", error.getvalue())
                self.assertEqual(output.getvalue(), "")

    def test_engine_rejection_and_mismatched_exit_code(self):
        recorded = EXAMPLES / "recorded-rollback.json"
        for result, expected in [
            (subprocess.CompletedProcess([], 2, b"", b"bad timestamp"), "rejected"),
            (subprocess.CompletedProcess([], 0, recorded.read_bytes(), b""), "exit code"),
        ]:
            with self.subTest(expected=expected), patch("verifier.subprocess.run", return_value=result):
                with self.assertRaisesRegex(ValueError, expected):
                    verify(EXAMPLES, recorded, ENGINE)

    def test_identifies_other_changed_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "recorded.json"
            report = json.loads((EXAMPLES / "recorded-rollback.json").read_text())
            report.update(rollback_deadline="2026-12-20T03:40:00+00:00", reasons=["Manually changed"])
            path.write_text(json.dumps(report))
            self.assertEqual(verify(EXAMPLES, path, ENGINE)["differences"], ["rollback_deadline", "reasons"])
