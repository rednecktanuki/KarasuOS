@echo off
rem Puts Karasu AI on your desktop. Nothing here needs administrator rights.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Karasu-AI.ps1" -Install
pause
