#!/bin/sh
# Re-copy the source into the container (restart), then run the suite.
cd "$(dirname "$0")/../docker" && docker compose -p repair_docforge restart web >/dev/null 2>&1 && sleep 3
cd .. && /usr/bin/python3 tests/regression.py "$@"
