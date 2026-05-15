@echo off
setlocal

echo Instalando dependencias...
python -m pip install -r requirements.txt
python -m pip install pyinstaller

echo Compilando .exe...
python -m PyInstaller --onefile ^
  --noconfirm ^
  --clean ^
  --name Extractor ^
  --add-data "app\templates;templates" ^
  --add-data "app\static;static" ^
  --hidden-import easyocr ^
  --hidden-import pdfplumber ^
  --hidden-import fitz ^
  app\main.py

echo.
echo Concluido. O .exe esta em dist\Extractor.exe
pause
