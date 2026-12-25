@echo off
setlocal
cd /d "%~dp0"
title BreastCare AI - DEMO_LOCAL
chcp 65001 >nul
if not exist ".venv\Scripts\python.exe" (
  echo Khong tim thay Python trong .venv
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -X utf8 -u launch_ai.py --local
if errorlevel 1 pause
