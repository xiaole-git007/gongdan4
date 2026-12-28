@echo off
cd /d "%~dp0"
"D:\jieshiqi\envs\yolo\python.exe" -X utf8 tests/isolated_release.py --browser-python "D:\jieshiqi\python.exe"
pause
