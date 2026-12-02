#!/bin/bash
# ONE sequential F16 GPU queue (no parallel waiters: gpu_lock_f16 is re-entrant for F16, see PREREG D20).
# Each step resumes from its calls CSV/jsonl, skipping finished call_ids. Order: M2 rest (+F1c) -> M3 (+F1c) -> M1 F1c -> M4 F1c -> F1a (M1).
cd "$(dirname "$0")"
S=/d/f16_tools/llama-b12843-cuda12.4/llama-server.exe
PY=/d/f16_tools/venv_prompts/Scripts/python.exe
for M in M2 M3 M1 M4; do
  $PY -I g4p_run.py "$S" --model $M --wait-lock-minutes 30 >> g4p_run_${M}_stdout.txt 2>&1 || { echo "STEP_FAILED $M"; exit 1; }
done
$PY -I g4p_f1a.py "$S" --wait-lock-minutes 30 >> g4p_f1a_stdout.txt 2>&1 || { echo "STEP_FAILED F1a"; exit 1; }
echo QUEUE_END
