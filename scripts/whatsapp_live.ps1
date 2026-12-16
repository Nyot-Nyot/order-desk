<#
.SYNOPSIS
    Start the OrderDesk WhatsApp Web bridge and expose it over a free HTTPS tunnel
    for live visitor testing against the public Vercel backend.

    Tunnel strategy: Cloudflare Quick Tunnel first; if its hostname never becomes
    publicly reachable (observed on some networks: DNS record never published),
    the script automatically falls back to a free Serveo SSH tunnel.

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

function Test-TunnelHealth {
    param([string]$Url)
    try {
        $Health = Invoke-RestMethod -Uri "$Url/health" -TimeoutSec 10
        return [bool]$Health.status
    } catch {
        return $false
    }
}

function Wait-TunnelHealth {
    param([string]$Url, [int]$Attempts = 45)
    for ($i = 0; $i -lt $Attempts; $i++) {
        if (Test-TunnelHealth -Url $Url) { return $true }
        Start-Sleep -Seconds 2
    }
    return $false
}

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
Write-Host "JANGAN TUTUP jendela ini selama demo - bridge & tunnel berhenti saat jendela ditutup." -ForegroundColor Yellow
Write-Host ""

$BridgeProc = Start-Process -FilePath "node" -ArgumentList "src/index.js" -WorkingDirectory $BridgeDir -PassThru -NoNewWindow
$TunnelProc = $null
$FallbackProc = $null
$TunnelUrl = $null
$PublicOk = $false
$TunnelLog = Join-Path $env:TEMP ("orderdesk-cloudflared-" + [guid]::NewGuid().ToString("N") + ".log")
$FallbackOutLog = Join-Path $env:TEMP ("orderdesk-serveo-out-" + [guid]::NewGuid().ToString("N") + ".log")
$FallbackErrLog = Join-Path $env:TEMP ("orderdesk-serveo-err-" + [guid]::NewGuid().ToString("N") + ".log")

try {
    Start-Sleep -Seconds 2
    $Cloudflared = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($Cloudflared) {
        Write-Host "Starting Cloudflare Quick Tunnel to http://127.0.0.1:$Port ..." -ForegroundColor Cyan
        $TunnelProc = Start-Process -FilePath $Cloudflared.Source -ArgumentList @("tunnel", "--url", "http://127.0.0.1:$Port", "--no-autoupdate") -RedirectStandardError $TunnelLog -PassThru -NoNewWindow

        for ($i = 0; $i -lt 60; $i++) {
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
            Write-Host "Tunnel URL diterima: $TunnelUrl - menunggu URL ini benar-benar terjangkau publik (DNS + routing)..." -ForegroundColor Cyan
            $PublicOk = Wait-TunnelHealth -Url $TunnelUrl
            if (-not $PublicOk) {
                Write-Warning "URL Cloudflare $TunnelUrl tidak terjangkau publik setelah ~90 detik (record DNS-nya tidak terbit di jaringan ini). Mencoba fallback tunnel Serveo..."
                $TunnelUrl = $null
            }
        } else {
            Write-Warning "Timeout menunggu URL Cloudflare Quick Tunnel. Mencoba fallback tunnel Serveo... (log: $TunnelLog)"
        }
    } else {
        Write-Warning "cloudflared tidak ditemukan. Mencoba fallback tunnel Serveo via SSH..."
    }

    if (-not $PublicOk) {
        $Ssh = Get-Command ssh -ErrorAction SilentlyContinue
        if ($Ssh) {
            Write-Host "Starting Serveo SSH tunnel (fallback gratis) to http://127.0.0.1:$Port ..." -ForegroundColor Cyan
            $FallbackProc = Start-Process -FilePath $Ssh.Source -ArgumentList @("-o", "StrictHostKeyChecking=no", "-o", "ServerAliveInterval=30", "-o", "ExitOnForwardFailure=yes", "-R", "80:127.0.0.1:$Port", "serveo.net") -RedirectStandardOutput $FallbackOutLog -RedirectStandardError $FallbackErrLog -PassThru -NoNewWindow

            for ($i = 0; $i -lt 50; $i++) {
                Start-Sleep -Seconds 1
                $Content = ""
                if (Test-Path $FallbackOutLog) { $Content += Get-Content $FallbackOutLog -Raw -ErrorAction SilentlyContinue }
                if (Test-Path $FallbackErrLog) { $Content += Get-Content $FallbackErrLog -Raw -ErrorAction SilentlyContinue }
                if ($Content -match "https://[a-z0-9-]+\.serveousercontent\.com") {
                    $TunnelUrl = $Matches[0]
                    break
                }
                if ($FallbackProc.HasExited) { break }
            }

            if ($TunnelUrl) {
                Write-Host "Tunnel Serveo diterima: $TunnelUrl - menunggu terjangkau publik..." -ForegroundColor Cyan
                $PublicOk = Wait-TunnelHealth -Url $TunnelUrl -Attempts 30
            }
        }
    }

    if ($TunnelUrl -and $PublicOk) {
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
                $LiveRes = Invoke-RestMethod -Method Get -Uri "$ApiBaseUrl/dashboard/whatsapp-live?include_qr=true" -Headers @{ Authorization = "Bearer $Token" }
                Write-Host "Dashboard updated! bridge_reachable=$($LiveRes.data.bridge_reachable) status=$($LiveRes.data.bridge_status) qr=$([bool]$LiveRes.data.qr_data_url)" -ForegroundColor Green
                if (-not $LiveRes.data.bridge_reachable) {
                    Write-Warning "Backend tetap belum bisa menjangkau bridge (last_error: $($LiveRes.data.last_error)). Pastikan jendela skrip ini tetap terbuka, lalu klik Muat Ulang di panel WhatsApp Langsung."
                } else {
                    Write-Host "Open https://orderdesk-web.vercel.app -> Pengaturan -> WhatsApp Langsung, lalu scan QR dengan HP demo." -ForegroundColor Green
                }
            } catch {
                Write-Warning "Auto-configure failed: $_. Paste KEDUAnya (URL Publik Bridge + Secret) di Dashboard -> Settings -> WhatsApp Langsung. Secret saja tidak cukup - URL localhost tidak bisa dijangkau backend cloud."
            }
        } else {
            Write-Host "Paste URL & Secret di atas ke Dashboard -> Settings -> WhatsApp Langsung (atau jalankan dengan -AutoConfigure)." -ForegroundColor Yellow
        }
    } else {
        Write-Warning "Tidak ada tunnel publik yang terjangkau. Periksa koneksi internet, lalu jalankan ulang skrip ini. Bridge lokal tetap jalan di http://127.0.0.1:$Port (hanya untuk backend lokal)."
        Write-Host "Manual fallback:  ssh -R 80:127.0.0.1:$Port serveo.net   (lalu salin URL https://...serveousercontent.com yang muncul)"
    }

    Write-Host ""
    Write-Host "Press Ctrl+C to stop the bridge and tunnel." -ForegroundColor DarkGray
    Wait-Process -Id $BridgeProc.Id
} finally {
    if ($TunnelProc -and -not $TunnelProc.HasExited) { Stop-Process -Id $TunnelProc.Id -Force -ErrorAction SilentlyContinue }
    if ($FallbackProc -and -not $FallbackProc.HasExited) { Stop-Process -Id $FallbackProc.Id -Force -ErrorAction SilentlyContinue }
    if ($BridgeProc -and -not $BridgeProc.HasExited) { Stop-Process -Id $BridgeProc.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path $TunnelLog) { Remove-Item -Force $TunnelLog -ErrorAction SilentlyContinue }
    if (Test-Path $FallbackOutLog) { Remove-Item -Force $FallbackOutLog -ErrorAction SilentlyContinue }
    if (Test-Path $FallbackErrLog) { Remove-Item -Force $FallbackErrLog -ErrorAction SilentlyContinue }
}
