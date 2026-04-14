@echo off
setlocal
cd /d "%~dp0"

start "ThanhNien NLP Backend" cmd /k ""%~dp0run-backend.bat""
start "ThanhNien NLP Frontend" cmd /k ""%~dp0run-frontend.bat""
