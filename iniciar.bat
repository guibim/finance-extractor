@echo off
setlocal

where ollama > nul 2> nul
if errorlevel 1 (
  echo Ollama nao encontrado no PATH.
  echo Instale o Ollama e rode "ollama pull phi4-mini" antes de extrair documentos.
) else (
  echo Iniciando Ollama com phi4-mini...
  start "" ollama serve

  echo Aguardando Ollama inicializar (5s)...
  timeout /t 5 /nobreak > nul
)

set "EXTRACTOR_EXE=dist\Extractor.exe"
if not exist "%EXTRACTOR_EXE%" if exist "dist\extrator-financeiro.exe" set "EXTRACTOR_EXE=dist\extrator-financeiro.exe"

if not exist "%EXTRACTOR_EXE%" (
  echo.
  echo Executavel nao encontrado em dist\Extractor.exe
  echo Rode build.bat antes do primeiro uso.
  pause
  exit /b 1
)

echo Iniciando Extrator Financeiro...
start "" "%EXTRACTOR_EXE%"

echo.
echo Acesse: http://localhost:5000
echo Para encerrar: feche a janela do app e execute "ollama stop phi4-mini" no terminal.
