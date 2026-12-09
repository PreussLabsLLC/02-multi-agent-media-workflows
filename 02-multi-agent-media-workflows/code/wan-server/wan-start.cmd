rem @echo off
call conda activate ai-studio
if errorlevel 1 exit /b 1

cd /d D:\AI-Studio

set HF_HOME=D:\HuggingFace
set HF_HUB_CACHE=D:\HuggingFace\hub
set HF_HUB_OFFLINE=1

start "WAN Server" /b /belownormal python -u wan-server.py > wan-server.log 2>&1

echo WAN server started in background.