#!/bin/bash
cd "$(dirname "$0")"
S=/d/f16_tools/llama-b12843-cuda12.4/llama-server.exe
for M in M1 M4 M2; do
/d/f16_tools/venv_prompts/Scripts/python.exe -I g4p_run.py "$S" --model $M --wait-lock-minutes 720 >> g4p_run_${M}_stdout.txt 2>&1
done
echo F1C_PASS_END
