# Network Cutover Evidence Verifier

[![Tests](https://github.com/iamsamrz/network-cutover-evidence-verifier/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/iamsamrz/network-cutover-evidence-verifier/actions/workflows/tests.yml)
[![Latest release](https://img.shields.io/github/v/release/iamsamrz/network-cutover-evidence-verifier)](https://github.com/iamsamrz/network-cutover-evidence-verifier/releases/latest)
[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](#quick-start)
[![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fiamsamrz%2Fnetwork-cutover-evidence-verifier%2Fcoverage-badge%2Fcoverage-badge.json)](https://github.com/iamsamrz/network-cutover-evidence-verifier/actions/workflows/tests.yml)

Verify that a recorded shift decision matches a replay of the planner, rollback rehearsal, and observed checks. The CLI runs the released Go/No-Go engine offline against the input bytes and records SHA-256 hashes for later comparison.

## Quick start

From the verifier repository root, use Python 3.9 or later. Fetch the tested engine in a sibling directory.

```sh
git clone --branch v1.0.0 --depth 1 https://github.com/iamsamrz/network-cutover-go-no-go.git ../network-cutover-go-no-go
python3 verifier.py --evidence examples --recorded examples/recorded-rollback.json \
  --engine ../network-cutover-go-no-go/cutover.py --format markdown
python3 verifier.py --evidence examples --recorded examples/recorded-proceed.json \
  --engine ../network-cutover-go-no-go/cutover.py > mismatch-manifest.json
```

Site B’s routing neighbor was still down at the 10:35 p.m. rollback cutoff in this fictional two-site migration. The recorded ROLL BACK decision verifies with exit 0. The edited PROCEED record produces a mismatch with exit 1 and identifies `decision` as the differing field. Invalid evidence exits 2 and prints an error to stderr.

## Evidence and manifest

The evidence directory must contain `planner-report.json`, `rollback-report.json`, and `checks.json`. Supply the recorded Go/No-Go JSON separately. The verifier compares the decision, evaluation time, rollback cutoff, and reasons. Supply `--engine` from a trusted checkout of [Go/No-Go v1.0.0](https://github.com/iamsamrz/network-cutover-go-no-go/releases/tag/v1.0.0), which the verifier executes locally.

JSON output lists mismatch fields and hashes the three evidence files, the recorded report, and the engine. Save a verified manifest separately so reviewers can compare against an earlier set of hashes. Verification establishes whether the supplied record agrees with replayed evidence. Establish who collected the evidence and when through your change records.

See the [changelog](CHANGELOG.md) and [contributing guide](CONTRIBUTING.md).
