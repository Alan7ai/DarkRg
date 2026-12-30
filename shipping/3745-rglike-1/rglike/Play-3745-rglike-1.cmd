@echo off
setlocal
title 3745-rglike-1
if not exist "%~dp0..\framework\launch\Start-Floor3745.cmd" exit /b 2
if /I "%~1"=="--check" (
    call "%~dp0..\framework\launch\Start-Floor3745.cmd" --check
    if errorlevel 1 exit /b 1
    exit /b 0
)
if not "%~1"=="" exit /b 2
echo 3745-rglike-1  /  Barbarian  /  Arena
call "%~dp0..\framework\launch\Start-Floor3745.cmd" --run
exit /b %errorlevel%
