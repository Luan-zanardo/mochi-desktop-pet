@echo off
rem Inicia o Bitu sem janela de console
where pyw >nul 2>nul
if %errorlevel%==0 (
    start "" pyw "%~dp0ajudante.pyw"
) else (
    start "" pythonw "%~dp0ajudante.pyw"
)
