@echo off
rem Libera a porta UDP do Bitu no Firewall do Windows (precisa rodar como administrador)
net session >nul 2>&1
if not %errorlevel%==0 (
    echo Clique com o botao direito neste arquivo e escolha "Executar como administrador".
    pause
    exit /b 1
)
netsh advfirewall firewall delete rule name="Bitu bichinho de tela" >nul 2>&1
netsh advfirewall firewall add rule name="Bitu bichinho de tela" dir=in action=allow protocol=UDP localport=47474 profile=domain,private
echo Pronto! Porta UDP 47474 liberada para o Bitu.
pause
