$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host 'Создан .env. Заполните токен бота, Telegram ID и реквизиты, затем запустите снова.' -ForegroundColor Yellow; exit 1 }
if (-not (Test-Path node_modules)) { & node 'C:/Users/maksi/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/pnpm/bin/pnpm.cjs' install }
node server.mjs
