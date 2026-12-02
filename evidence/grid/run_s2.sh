#!/bin/bash
cd "$(dirname "$0")"
S=/d/f16_tools/llama-b12843-cuda12.4/llama-server.exe
/d/f16_tools/venv_prompts/Scripts/python.exe -I g4p_run.py "$S" --model M1 --wait-lock-minutes 30 >> g4p_run_M1_stdout.txt 2>&1
/d/f16_tools/venv_prompts/Scripts/python.exe -I g4p_run.py "$S" --model M4 --wait-lock-minutes 30 >> g4p_run_M4_stdout.txt 2>&1
