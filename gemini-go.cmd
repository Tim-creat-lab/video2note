@echo off
rem Gemini CLI 启动器:自动配好 PATH 和 Clash Verge 代理(端口 7897)
set "PATH=C:\Program Files\nodejs;%APPDATA%\npm;%PATH%"
set HTTPS_PROXY=http://127.0.0.1:7897
set HTTP_PROXY=http://127.0.0.1:7897
gemini %*
