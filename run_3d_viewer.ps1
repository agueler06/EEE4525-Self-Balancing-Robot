# Quick launcher for the 3D MuJoCo Self-Balancing Robot viewer
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
& "$ScriptDir\.venv\Scripts\python.exe" "$ScriptDir\simulator\run_sim.py" --mode passive --init-angle 0.08 --duration 5.0
