#!/bin/bash
# waits for the F1c pass (run_f1c.sh) to end, then runs F1a on M1 under GPU_LOCK F16
cd "$(dirname "$0")"
W="$1"
until grep -q F1C_PASS_END "$W" 2>/dev/null; do sleep 60; done
/d/f16_tools/venv_prompts/Scripts/python.exe -I g4p_f1a.py /d/f16_tools/llama-b12843-cuda12.4/llama-server.exe --wait-lock-minutes 600 >> g4p_f1a_stdout.txt 2>&1
echo F1A_END
