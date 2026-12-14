@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" "simulator\compare_controllers.py"
start "" "results\comparison_pp_vs_lqr.png"
start "" "results\observer_estimation.png"
pause
