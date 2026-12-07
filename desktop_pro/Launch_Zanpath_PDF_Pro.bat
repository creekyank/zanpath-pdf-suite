@echo off
cd /d %~dp0
python zanpath_pdf_pro.py
if errorlevel 1 pause
