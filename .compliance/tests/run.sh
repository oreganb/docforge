#!/bin/sh
# Re-copy the source into the container (restart), then run the suite.
cd "$(dirname "$0")/../docker" && docker compose -p repair_docforge restart web >/dev/null 2>&1
for i in $(seq 1 30); do curl -s -o /dev/null http://127.0.0.1:18200/ && break; sleep 1; done; sleep 1
cd .. && /usr/bin/python3 tests/regression.py "$@"
