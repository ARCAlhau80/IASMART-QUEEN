@echo off
title IASMART-QUEEN
cd /d "%~dp0"

echo [IASMART-QUEEN] Verificando Ollama...
ollama list >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Ollama nao encontrado. Certifique-se que o Ollama esta instalado e no PATH.
    pause
    exit /b 1
)

echo [IASMART-QUEEN] Ollama OK
echo [IASMART-QUEEN] Iniciando servidor FastAPI em http://localhost:8000
echo [IASMART-QUEEN] Docs: http://localhost:8000/docs
echo [IASMART-QUEEN] Pressione Ctrl+C para parar.
echo.

uvicorn src.iasmart_queen.main:app --host 0.0.0.0 --port 8000 --reload
