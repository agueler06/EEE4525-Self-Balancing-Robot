@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" "simulator\run_sim.py" --mode passive --init-angle 0.08 --duration 5.0
pause
