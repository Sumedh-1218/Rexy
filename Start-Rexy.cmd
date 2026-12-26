@echo off
setlocal
title Rexy - Server and Browser
where.exe node.exe >nul 2>&1
if errorlevel 1 (
    echo Install Node.js LTS from https://nodejs.org/ and reopen this launcher.
    pause
    exit /b 1
)
node.exe "%~dp0scripts\start-rexy.cjs" all
if errorlevel 1 (
    echo Check the first error above.
    pause
    exit /b 1
)
exit /b 0
