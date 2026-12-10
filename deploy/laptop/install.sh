#!/bin/sh
# Thin wrapper: all logic lives in install.py (same directory).
exec python3 "$(dirname "$0")/install.py" "$@"
