@echo off
title MeetTime - Smart Google Meet Scheduler
echo Checking running MeetTime instances...
taskkill /F /IM MeetTime.exe >nul 2>&1
timeout /t 1 /nobreak >nul
echo Starting MeetTime...
python main.py
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Application exited with error code %ERRORLEVEL%.
    pause
)
