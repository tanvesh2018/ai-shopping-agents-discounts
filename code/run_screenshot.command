#!/bin/bash
# Appendix check: Gemma sees the live ACES shop as screenshots (48 trials, about 1.5 hours).
# Needs LM Studio running with its server on. Keeps the Mac awake while running.
cd "$(dirname "$0")/../.." || exit 1
caffeinate -dims -w $$ &
LOG="discount_study/final/screenshot.log"
{
  echo "=== SCREENSHOT CHECK START $(date) ==="
  curl -s -o /dev/null -w "LM Studio HTTP %{http_code}\n" http://localhost:1234/v1/models || echo "LM Studio NOT reachable on :1234 - start it and run again"
  if command -v uv >/dev/null 2>&1; then PY="uv run"; elif [ -x "$HOME/.local/bin/uv" ]; then PY="$HOME/.local/bin/uv run"; else PY=".venv/bin/python"; fi
  export ACES_PORT=5050 MAX_CONCURRENT_MODELS=1 PYTHONUNBUFFERED=1
  $PY run.py --runtime-type simple --local-dataset discount_study/final/screenshot_final.csv --include lmstudio-gemma-4-e4b
  echo "=== SCREENSHOT CHECK END $(date) ==="
} 2>&1 | tee -a "$LOG"
echo; echo "All done. You can close this window."
