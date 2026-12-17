@echo off
title Ambient OS
cd /d "%~dp0"
python main.py
if errorlevel 1 pause
