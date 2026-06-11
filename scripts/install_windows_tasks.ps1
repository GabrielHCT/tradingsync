$ProjectPath = Split-Path -Parent $PSScriptRoot
$Python = "python"

Write-Host "Criando tarefas agendadas do TradingSync..."

schtasks /Create /TN "TradingSync Scheduler" /TR "cmd /c cd /d `"$ProjectPath`" && $Python scheduler.py" /SC ONSTART /RL HIGHEST /F
schtasks /Create /TN "TradingSync Streamlit" /TR "cmd /c cd /d `"$ProjectPath`" && $Python -m streamlit run app.py" /SC ONSTART /RL HIGHEST /F
schtasks /Create /TN "TradingSync API" /TR "cmd /c cd /d `"$ProjectPath`" && $Python -m uvicorn api:app --host 0.0.0.0 --port 8000" /SC ONSTART /RL HIGHEST /F

Write-Host "Tarefas criadas. Reinicie o VPS ou rode manualmente:"
Write-Host "schtasks /Run /TN `"TradingSync Scheduler`""
Write-Host "schtasks /Run /TN `"TradingSync Streamlit`""
Write-Host "schtasks /Run /TN `"TradingSync API`""
