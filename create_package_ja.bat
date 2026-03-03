@echo off
setlocal enabledelayedexpansion

echo ###########################################################      
echo # AI一括文字起こし Standalone Package Creator
echo ###########################################################      
echo ※パッケージの作成には時間がかかります。
echo (目安: 5分～15分程度。PCの性能やネットワーク速度によります)
echo ###########################################################      

cd /d "%~dp0"

:: 1. 環境確認
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv が見つかりません。
    echo READMEの手順に従って python -m venv .venv を実行してください。
    pause
    exit /b 1
)

set PYTHON=".venv\Scripts\python.exe"
set PIP=".venv\Scripts\pip.exe"

:: 2. 依存関係のインストール
echo [1/4] 依存ライブラリのチェック・インストール...
%PIP% install -r requirements.txt

:: 3. FFmpegの準備
echo [2/4] FFmpegの確認・ダウンロード...
%PYTHON% download_ffmpeg.py

:: 4. ビルドの種類の選択
echo.
echo ===========================================================
echo [A] Light版 (Whisperのみ / 推奨 / 約500MB)
echo     - ビルド時間: 短め
echo [B] Full版  (Whisper + Moonshine / 数GB)
echo     - ビルド時間: 長め (巨大なライブラリを含むため)
echo ===========================================================
set /p choice="ビルドする種類を選択してください (A/B): "

if /i "%choice%"=="A" (
    echo [3/4] Running PyInstaller build (Light)...
    echo ※数分かかります。そのままお待ちください...
    %PYTHON% build.py --light
    set BUILD_TYPE=Light
) else if /i "%choice%"=="B" (
    echo [3/4] Running PyInstaller build (Full)...
    echo ※非常に時間がかかります。そのままお待ちください...
    %PYTHON% build.py
    set BUILD_TYPE=Full
) else (
    echo [ERROR] 無効な選択です。
    pause
    exit /b 1
)

if %ERRORLEVEL% neq 0 (
    echo [ERROR] ビルドに失敗しました。
    pause
    exit /b 1
)

:: 5. ZIPパッケージ化
echo [4/4] ZIPパッケージを作成中...
set ZIP_NAME=AI-Batch-Transcriber_%BUILD_TYPE%_Portable.zip

if exist "%ZIP_NAME%" del "%ZIP_NAME%"

powershell -Command "Compress-Archive -Path 'dist/AI一括文字起こし*/*', 'ffmpeg', 'README.md', 'AI_model_memo.md' -DestinationPath '%ZIP_NAME%'"

if %ERRORLEVEL% neq 0 (
    echo [ERROR] ZIP作成に失敗しました。
    pause
    exit /b 1
)

echo ###########################################################      
echo # 完了しました！
echo # 作成されたファイル: %ZIP_NAME%
echo ###########################################################      
pause
