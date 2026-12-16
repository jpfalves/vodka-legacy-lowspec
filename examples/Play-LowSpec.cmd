@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Launch-LowSpec.ps1" %*
if errorlevel 1 pause
