@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" "simulator\run_sim.py" --mode pp_obs --init-angle 0.08 --x-ref 0.5 --push-time 4.0 --push-force 2.0 --duration 7.0
pause
