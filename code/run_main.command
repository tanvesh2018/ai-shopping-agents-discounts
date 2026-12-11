#!/bin/bash
# MAIN RUN (Tier 1). Double-click each night; it always continues where it stopped.
# Order: all studies for Llama + Gemma first (fast models), then all studies for Mistral (slowest),
# so each night's time gives complete results for whole models.
#   Studies: 1 (discount curve) -> 2 (price-matched) -> 4 (ratings) -> 3 (attribute versions)
# Stop any time: press Ctrl+C or close this window. Finished trials are never repeated.
cd "$(dirname "$0")" || exit 1
caffeinate -dims -w $$ &
for MODELS in "llama-3.2-3b-instruct google/gemma-4-e4b" "mistralai/mistral-7b-instruct-v0.3"; do
  for S in 1 2 4 3; do
    echo "=== STUDY $S | $MODELS | START $(date) ===" | tee -a main.log
    python3 -u run_final.py --study $S --models $MODELS 2>&1 | grep --line-buffered -v -i "NotOpenSSLWarning\|warnings.warn" | tee -a main.log
  done
done
echo "=== ALL STUDIES DONE $(date) ===" | tee -a main.log
echo; echo "All done. You can close this window."
