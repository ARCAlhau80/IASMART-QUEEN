@echo off
title IASMART-QUEEN
cd /d "%~dp0"

echo [IASMART-QUEEN] Verificando Ollama...

where ollama >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Ollama nao encontrado. Certifique-se que o Ollama esta instalado e no PATH.
    pause
    exit /b 1
)

curl -s http://localhost:11434/api/tags >nul 2>&1
if errorlevel 1 (
    echo [IASMART-QUEEN] Ollama nao esta rodando. Iniciando...
    start "Ollama" /B ollama serve
    echo [IASMART-QUEEN] Aguardando Ollama iniciar...
    :wait_loop
    timeout /t 2 /nobreak >nul
    curl -s http://localhost:11434/api/tags >nul 2>&1
    if errorlevel 1 goto wait_loop
    echo [IASMART-QUEEN] Ollama iniciado com sucesso!
) else (
    echo [IASMART-QUEEN] Ollama ja esta rodando.
)

echo [IASMART-QUEEN] Verificando modelo qwen2.5:14b...
ollama list | findstr "qwen2.5:14b" >nul 2>&1
if errorlevel 1 (
    echo [IASMART-QUEEN] Modelo qwen2.5:14b nao encontrado. Baixando...
    ollama pull qwen2.5:14b
) else (
    echo [IASMART-QUEEN] Modelo qwen2.5:14b OK
)

echo.
echo [IASMART-QUEEN] Iniciando servidor FastAPI em http://localhost:8000
echo [IASMART-QUEEN] Docs: http://localhost:8000/docs
echo [IASMART-QUEEN] Providers: http://localhost:8000/providers
echo.
echo [IASMART-QUEEN] Para usar providers externos, configure as variaveis de ambiente:
echo   - OPENCODE_ZEN_API_KEY   (OpenCode Zen)
echo   - OPENCODE_GO_API_KEY    (OpenCode Go)
echo   - OPENAI_API_KEY         (OpenAI)
echo   - ANTHROPIC_API_KEY      (Anthropic)
echo.
echo [IASMART-QUEEN] Pressione Ctrl+C para parar.
echo.

start "" "http://localhost:8000"
uvicorn src.iasmart_queen.main:app --host 0.0.0.0 --port 8000 --reload
