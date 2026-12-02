#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf build/lambda
mkdir -p build/lambda
cp -R src/chronos build/lambda/chronos
find build/lambda -type d -name __pycache__ -prune -exec rm -rf {} +
cp aws_demo/handler.py build/lambda/handler.py
python -m compileall -q build/lambda
echo "Lambda bundle staged at build/lambda/ (standard-library query engine)"
