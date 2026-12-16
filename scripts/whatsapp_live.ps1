<#
.SYNOPSIS
    Start the OrderDesk WhatsApp Web bridge and expose it over a free HTTPS tunnel
    for live visitor testing against the public Vercel backend.

.EXAMPLE
    .\scripts\whatsapp_live.ps1 -AutoConfigure
#>
param(
    [string]$ApiBaseUrl = "https://orderdesk-api-tau.vercel.app/api/v1",
    [int]$Port = 8787,
    [string]$BridgeSecret = $env:BRIDGE_SECRET,
    [switch]$AutoConfigure,
    [string]$Email = "owner@orderdesk.demo",
    [string]$Password = "demo123"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$BridgeDir = Join-Path $RepoRoot "apps\whatsapp-bridge"

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    throw "Node.js (>= 20) is required to run the WhatsApp Web bridge."
}

if (-not (Test-Path (Join-Path $BridgeDir "node_modules"))) {
    Write-Host "Installing WhatsApp bridge dependencies..." -ForegroundColor Cyan
    Push-Location $BridgeDir
    try {
        npm install --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw "npm install failed in apps/whatsapp-bridge" }
    } finally {
        Pop-Location
    }
}

if ([string]::IsNullOrWhiteSpace($BridgeSecret)) {
    $BridgeSecret = -join ((1..16) | ForEach-Object { "{0:x2}" -f (Get-Random -Maximum 256) })
}

$ApiBaseUrl = $ApiBaseUrl.TrimEnd("/")
$WebhookUrl = "$ApiBaseUrl/webhooks/whatsapp"

$env:BRIDGE_PORT = "$Port"
$env:BRIDGE_HOST = "127.0.0.1"
$env:BRIDGE_SECRET = $BridgeSecret
$env:ORDERDESK_WEBHOOK_URL = $WebhookUrl

Write-Host ""
Write-Host "=== OrderDesk Live WhatsApp Bridge ===" -ForegroundColor Cyan
Write-Host "Webhook target : $WebhookUrl"
Write-Host "Bridge secret  : $BridgeSecret"
Write-Host ""

$BridgeProc = Start-Process -FilePath "node" -ArgumentList "src/index.js" -WorkingDirectory $BridgeDir -PassThru -NoNewWindow
$TunnelProc = $null
$TunnelLog = Join-Path $env:TEMP ("orderdesk-cloudflared-" + [guid]::NewGuid().ToString("N") + ".log")

try {
    Start-Sleep -Seconds 2
    $Cloudflared = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($Cloudflared) {
        Write-Host "Starting Cloudflare Quick Tunnel to http://127.0.0.1:$Port ..." -ForegroundColor Cyan
        $TunnelProc = Start-Process -FilePath $Cloudflared.Source -ArgumentList @("tunnel", "--url", "http://127.0.0.1:$Port", "--no-autoupdate") -RedirectStandardError $TunnelLog -PassThru -NoNewWindow

        $TunnelUrl = $null
        for ($i = 0; $i -lt 30; $i++) {
            Start-Sleep -Seconds 1
            if (Test-Path $TunnelLog) {
                $Content = Get-Content $TunnelLog -Raw -ErrorAction SilentlyContinue
                if ($Content -match "https://[a-z0-9-]+\.trycloudflare\.com") {
                    $TunnelUrl = $Matches[0]
                    break
                }
            }
        }

        if ($TunnelUrl) {
            Write-Host "Public Bridge URL : $TunnelUrl" -ForegroundColor Green
            if ($AutoConfigure) {
                try {
                    $LoginBody = @{ email = $Email; password = $Password } | ConvertTo-Json
                    $LoginRes = Invoke-RestMethod -Method Post -Uri "$ApiBaseUrl/auth/login" -ContentType "application/json" -Body $LoginBody
                    $Token = $LoginRes.data.access_token
                    $UpdateBody = @{
                        whatsapp_mode = "web_bridge"
                        bridge_url = $TunnelUrl
                        bridge_secret = $BridgeSecret
                    } | ConvertTo-Json
                    Invoke-RestMethod -Method Put -Uri "$ApiBaseUrl/dashboard/whatsapp-live" -Headers @{ Authorization = "Bearer $Token" } -ContentType "application/json" -Body $UpdateBody | Out-Null
                    Write-Host "Dashboard updated automatically! Open https://orderdesk-web.vercel.app -> Simulasi Chat WA -> WhatsApp Nyata (HP) to scan QR." -ForegroundColor Green
                } catch {
                    Write-Warning "Auto-configure failed: $_. Paste the Bridge URL and Secret manually in Dashboard -> Settings -> WhatsApp Langsung."
                }
            } else {
                Write-Host "Paste Bridge URL & Secret above into Dashboard -> Settings -> WhatsApp Langsung (or run with -AutoConfigure)." -ForegroundColor Yellow
            }
        } else {
            Write-Warning "Timed out waiting for Cloudflare Quick Tunnel URL. Check $TunnelLog."
        }
    } else {
        Write-Host "Bridge is running locally on http://127.0.0.1:$Port" -ForegroundColor Yellow
        Write-Host "cloudflared not found. Expose it with either:"
        Write-Host "  winget install Cloudflare.cloudflared"
        Write-Host "  cloudflared tunnel --url http://127.0.0.1:$Port"
    }

    Write-Host ""
    Write-Host "Press Ctrl+C to stop the bridge and tunnel." -ForegroundColor DarkGray
    Wait-Process -Id $BridgeProc.Id
} finally {
    if ($TunnelProc -and -not $TunnelProc.HasExited) { Stop-Process -Id $TunnelProc.Id -Force -ErrorAction SilentlyContinue }
    if ($BridgeProc -and -not $BridgeProc.HasExited) { Stop-Process -Id $BridgeProc.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path $TunnelLog) { Remove-Item -Force $TunnelLog -ErrorAction SilentlyContinue }
}
