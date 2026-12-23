@echo off
cd /d "%~dp0"
start "" pyw "%~dp0leitor_selecao.py" --mostrar
if errorlevel 1 start "" pythonw "%~dp0leitor_selecao.py" --mostrar
