@echo off
REM One-Touch Ingestion - one-click launcher
cd /d "%USERPROFILE%\one_touch_app"
start "One-Touch server" /min cmd /c "python -m streamlit run app.py --server.headless true --server.port 8501"
timeout /t 8 /nobreak >nul
start "" http://localhost:8501
exit
