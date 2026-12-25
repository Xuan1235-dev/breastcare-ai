@echo off
setlocal
cd /d "%~dp0"
title BreastCare AI - CAU_HINH_RENDER
chcp 65001 >nul
if not exist ".venv\Scripts\python.exe" (
  echo Khong tim thay Python trong .venv
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -X utf8 -u launch_ai.py --setup
if errorlevel 1 pause
