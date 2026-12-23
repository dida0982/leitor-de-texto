@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo  Instalando o Leitor de Selecao para Windows...
echo.
py -m pip install --user --disable-pip-version-check -r requirements.txt
if errorlevel 1 python -m pip install --user --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo.
  echo  Nao consegui instalar. Confira se o Python esta instalado: https://www.python.org/downloads/
  pause
  exit /b 1
)
py "%~dp0traducao.py" --baixar
if errorlevel 1 python "%~dp0traducao.py" --baixar
echo.
echo  Pronto! Abrindo o leitor. Ele tambem vai abrir sozinho quando o Windows iniciar.
start "" pyw "%~dp0leitor_selecao.py" --mostrar --iniciar-com-windows
if errorlevel 1 start "" pythonw "%~dp0leitor_selecao.py" --mostrar --iniciar-com-windows
timeout /t 3 >nul
