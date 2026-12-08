@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install-Skills.ps1" %*
exit /b %errorlevel%
