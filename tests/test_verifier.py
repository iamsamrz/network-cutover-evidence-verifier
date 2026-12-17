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
