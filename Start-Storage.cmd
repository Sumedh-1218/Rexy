@echo off
setlocal
title Rexy - Optional storage
cd /d "%~dp0" || exit /b 1
where.exe docker.exe >nul 2>&1
if errorlevel 1 (
    echo Docker was not found. Open Docker Desktop or use Start-Rexy.cmd without storage.
    pause
    exit /b 1
)
docker.exe info >nul 2>&1
if errorlevel 1 (
    echo Open Docker Desktop, wait for the engine to start, then reopen Start-Storage.cmd.
    pause
    exit /b 1
)
docker.exe compose up -d --wait
if errorlevel 1 (
    echo Check the Docker error above. You can use Start-Rexy.cmd without storage.
    pause
    exit /b 1
)
docker.exe compose ps
echo Rexy storage started. The server will reconnect automatically.
pause
