# Writes API keys into the project .env (same as Research → Save to .env).
# Usage (from repo root):
#   .\scripts\save_api_keys_to_env.ps1 -OpenAI "sk-..." -Anthropic "sk-ant-..."
# Or set env vars and run with no args to merge DEEPSPACE_* from the current session:
#   $env:DEEPSPACE_OPENAI_API_KEY = "sk-..."
#   .\scripts\save_api_keys_to_env.ps1

param(
    [string]$OpenAI,
    [string]$Anthropic,
    [string]$DeepSeek,
    [string]$OllamaBaseUrl
)

$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$body = @{ keys = @{} }
if ($OpenAI) { $body.keys["DEEPSPACE_OPENAI_API_KEY"] = $OpenAI }
if ($Anthropic) { $body.keys["DEEPSPACE_ANTHROPIC_API_KEY"] = $Anthropic }
if ($DeepSeek) { $body.keys["DEEPSPACE_DEEPSEEK_API_KEY"] = $DeepSeek }
if ($OllamaBaseUrl) { $body.keys["DEEPSPACE_OLLAMA_BASE_URL"] = $OllamaBaseUrl }
foreach ($name in @("DEEPSPACE_OPENAI_API_KEY","DEEPSPACE_ANTHROPIC_API_KEY","DEEPSPACE_DEEPSEEK_API_KEY","DEEPSPACE_OLLAMA_BASE_URL")) {
    if (-not $body.keys[$name] -and $env:$name) { $body.keys[$name] = $env:$name }
}
if ($body.keys.Count -eq 0) {
    Write-Error "No keys supplied. Pass -OpenAI etc. or set DEEPSPACE_* environment variables."
    exit 1
}
$json = $body | ConvertTo-Json -Compress
Invoke-RestMethod -Uri "http://127.0.0.1:8765/api/settings/env" -Method POST -ContentType "application/json" -Body $json
Write-Host "Updated .env at $root\.env (restart not required — server reloads .env on next chat)."