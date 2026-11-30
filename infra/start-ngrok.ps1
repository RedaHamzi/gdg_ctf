#Requires -Version 5.1
<#
.SYNOPSIS
    Starts ngrok in front of the Caddy edge proxy (default :8080).

.DESCRIPTION
    Requires `ngrok` on PATH and a configured authtoken (`ngrok config add-authtoken`).
    Optionally pass -Domain to use a reserved ngrok domain.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\infra\start-ngrok.ps1

.EXAMPLE
    .\infra\start-ngrok.ps1 -Port 8080 -Domain my-reserved-domain.ngrok.app
#>
[CmdletBinding()]
param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8080,

    [string]$Domain = $env:NGROK_DOMAIN
)

$ErrorActionPreference = 'Stop'

if (-not (Get-Command ngrok -ErrorAction SilentlyContinue)) {
    throw "ngrok was not found on PATH. Install it from https://ngrok.com/download and run 'ngrok config add-authtoken <token>'."
}

# Warn early if Caddy is not listening yet. This is advisory: ngrok can start
# first and return 502 until the proxy comes up.
try {
    $null = Invoke-WebRequest -Uri "http://localhost:$Port/healthz" -UseBasicParsing -TimeoutSec 2
}
catch {
    Write-Warning "Nothing answered on http://localhost:$Port/healthz. Start Caddy first: caddy run --config infra\Caddyfile"
}

$ngrokArgs = @('http', "$Port", '--log=stdout')
if (-not [string]::IsNullOrWhiteSpace($Domain)) {
    $ngrokArgs += "--domain=$Domain"
}

Write-Host "Starting ngrok on port $Port..." -ForegroundColor Cyan
& ngrok @ngrokArgs
exit $LASTEXITCODE
