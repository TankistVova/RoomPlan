#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11 or later is required"'
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
printf '\nSetup completed. Run: sh Start-macOS.sh\n'
