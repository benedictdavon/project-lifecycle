#!/usr/bin/env bash
# Copies the scenario repository into the run's working directory, plus the current checker.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../../.." && pwd)"
cp -R "$ROOT/evals/scaffolds/medium-spike/." .
mkdir -p scripts
cp "$HERE/../../scripts/lifecycle_check.py" scripts/lifecycle_check.py
