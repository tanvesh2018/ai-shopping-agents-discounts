#!/bin/bash
# PILOT (~670 calls, about 1 hour): a small sample of every study, saved to results_pilot.csv.
# Checks parsing, timing, the rating step, and that Aurelle is still the favourite as "unisex".
cd "$(dirname "$0")" || exit 1
caffeinate -dims -w $$ &
echo "=== PILOT START $(date) ===" | tee -a pilot.log
curl -s -o /dev/null -w "LM Studio HTTP %{http_code}\n" http://localhost:1234/v1/models | tee -a pilot.log
python3 -u run_final.py --study pilot 2>&1 | grep --line-buffered -v -i "NotOpenSSLWarning\|warnings.warn" | tee -a pilot.log
echo "=== PILOT END $(date) ===" | tee -a pilot.log
echo; echo "Done. You can close this window."
