@echo off
cd /d "%~dp0"
if exist "D:\jieshiqi\envs\yolo\python.exe" (
  "D:\jieshiqi\envs\yolo\python.exe" -X utf8 launch.py
) else (
 python -X utf8 launch.py
)
