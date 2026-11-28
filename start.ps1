# DeepSpace local terminal — keeps Flask running on 127.0.0.1:8765
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Get-NetTCPConnection -LocalPort 8765 -ErrorAction SilentlyContinue |
  ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }

Write-Host "DeepSpace screener → http://127.0.0.1:8765"
Write-Host "Press Ctrl+C to stop."
python app.py