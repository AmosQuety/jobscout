@echo off
:: start_scraper.bat — Launch the JobScout scraper daemon in the background
:: Double-click this file, or pin it to Task Scheduler to auto-start on login.

cd /d "%~dp0backend"

echo [JobScout] Starting scraper daemon...

:: Activate the virtual environment
call myenv\Scripts\activate.bat

:: Run the daemon — logs go to backend\logs\scraper_daemon.log
:: Remove "start" to run in the foreground instead
start "JobScout Scraper" python run_scraper_daemon.py --interval 4

echo [JobScout] Daemon launched. Check logs\scraper_daemon.log for output.
pause
