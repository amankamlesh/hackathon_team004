$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
& "$projectRoot\.venv\Scripts\python.exe" -m streamlit run app/main.py --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false
