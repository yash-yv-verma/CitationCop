#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
.venv/bin/python -c "import sys; assert sys.version_info >= (3,11), 'Python 3.11 or newer is required'"
.venv/bin/python -m pip install -e .
if [ ! -f .env ]; then cp .env.example .env; fi
exec .venv/bin/python -m citationcop
