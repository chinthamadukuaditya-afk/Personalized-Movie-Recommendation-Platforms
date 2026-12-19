@echo off
title CineWood - Mood-Based Movie & TV Discovery
echo ========================================================
echo               CineWood Recommendation System
echo ========================================================
echo.
echo Starting Flask backend server on http://localhost:5000 ...
cd /d "%~dp0"
start "" http://localhost:5000
python run.py
pause
