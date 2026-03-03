@echo off
setlocal enabledelayedexpansion

echo ###########################################################      
echo # AI Batch Transcriber Standalone Package Creator
echo ###########################################################      
echo Note: Build process may take several minutes.
echo (Estimate: 5-15 mins depending on PC specs and network speed)
echo ###########################################################      

cd /d "%~dp0"

:: 1. Environment Check
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv not found.
    echo Please run 'python -m venv .venv' as described in README.
    pause
    exit /b 1
)

set PYTHON=".venv\Scripts\python.exe"
set PIP=".venv\Scripts\pip.exe"

:: 2. Install dependencies
echo [1/4] Checking/Installing dependencies...
%PIP% install -r requirements.txt

:: 3. Prepare FFmpeg
echo [2/4] Checking FFmpeg...
%PYTHON% download_ffmpeg.py

:: 4. Select build type
echo.
echo ===========================================================
echo [A] Light Version (Whisper only / Recommended / ~500MB)
echo     - Build time: Relatively fast
echo [B] Full Version  (Whisper + Moonshine / Multi-GB)
echo     - Build time: Much longer (due to large dependencies)
echo ===========================================================
set /p choice="Please select build type (A/B): "

if /i "%choice%"=="A" (
    echo [3/4] Running PyInstaller build (Light)...
    echo * This will take several minutes. Please wait...
    %PYTHON% build.py --light
    set BUILD_TYPE=Light
) else if /i "%choice%"=="B" (
    echo [3/4] Running PyInstaller build (Full)...
    echo * This will take a long time. Please be patient...
    %PYTHON% build.py
    set BUILD_TYPE=Full
) else (
    echo [ERROR] Invalid selection.
    pause
    exit /b 1
)

if %ERRORLEVEL% neq 0 (
    echo [ERROR] Build failed.
    pause
    exit /b 1
)

:: 5. ZIP Packaging
echo [4/4] Creating ZIP package...
set ZIP_NAME=AI-Batch-Transcriber_%BUILD_TYPE%_Portable.zip

if exist "%ZIP_NAME%" del "%ZIP_NAME%"

powershell -Command "Compress-Archive -Path 'dist/AI一括文字起こし*/*', 'ffmpeg', 'README.md', 'AI_model_memo.md' -DestinationPath '%ZIP_NAME%'"

if %ERRORLEVEL% neq 0 (
    echo [ERROR] ZIP creation failed.
    pause
    exit /b 1
)

echo ###########################################################      
echo # Success!
echo # Package created: %ZIP_NAME%
echo ###########################################################      
pause
