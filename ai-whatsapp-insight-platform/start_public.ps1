$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $projectRoot "backend"
$frontendDir = Join-Path $projectRoot "frontend"
$localFrontendUrl = "http://localhost:5179"
$appPath = "/ai-whatsapp-insight"
$appUrl = "$localFrontendUrl$appPath"
$logDir = Join-Path $projectRoot ".tmp"
$cloudflaredLog = Join-Path $logDir "cloudflared.log"

function ConvertTo-SingleQuotedPowerShellString {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Value
    )

    return "'" + ($Value -replace "'", "''") + "'"
}

function Free-Port {
    param(
        [Parameter(Mandatory = $true)]
        [int]$Port
    )

    $processIds = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique |
        Where-Object { $_ -and $_ -ne 0 }

    if (-not $processIds) {
        return
    }

    Write-Host "Freeing port $Port..."

    foreach ($processId in $processIds) {
        & taskkill /PID $processId /F | Out-Null
    }

    Start-Sleep -Milliseconds 500

    $remainingProcessIds = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique |
        Where-Object { $_ -and $_ -ne 0 }

    if ($remainingProcessIds) {
        throw "Failed to free port $Port"
    }

    Write-Host "Port freed"
}

function Resolve-CloudflaredPath {
    $candidatePaths = @(
        (Join-Path $projectRoot "cloudflared.exe"),
        (Join-Path $projectRoot "cloudflared\cloudflared.exe"),
        "C:\cloudflared\cloudflared.exe"
    )

    foreach ($candidatePath in $candidatePaths) {
        if ($candidatePath -and (Test-Path $candidatePath)) {
            return (Resolve-Path $candidatePath).Path
        }
    }

    $pathCommand = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($pathCommand) {
        return $pathCommand.Source
    }

    return $null
}

function Resolve-PythonCommand {
    $candidatePaths = @(
        (Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe")
    )

    foreach ($candidatePath in $candidatePaths) {
        if ($candidatePath -and (Test-Path $candidatePath)) {
            return "& " + (ConvertTo-SingleQuotedPowerShellString -Value (Resolve-Path $candidatePath).Path)
        }
    }

    if (Get-Command py -ErrorAction SilentlyContinue) {
        return "py -3"
    }

    if (Get-Command python -ErrorAction SilentlyContinue) {
        return "python"
    }

    throw "Python 3 was not found. Please install Python 3 first."
}

if (-not (Test-Path $backendDir)) {
    throw "Backend directory not found: $backendDir"
}

if (-not (Test-Path $frontendDir)) {
    throw "Frontend directory not found: $frontendDir"
}

$cloudflaredPath = Resolve-CloudflaredPath
if (-not $cloudflaredPath) {
    throw @"
未找到 cloudflared.exe，请下载：
https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe

并重命名为：
cloudflared.exe
"@
}

Write-Host "Detected cloudflared path: $cloudflaredPath"

New-Item -ItemType Directory -Force -Path $logDir | Out-Null
Set-Content -Path $cloudflaredLog -Value "" -Encoding UTF8

Free-Port -Port 8721
Free-Port -Port 5179

$quotedBackendDir = ConvertTo-SingleQuotedPowerShellString -Value $backendDir
$quotedFrontendDir = ConvertTo-SingleQuotedPowerShellString -Value $frontendDir
$quotedCloudflaredPath = ConvertTo-SingleQuotedPowerShellString -Value $cloudflaredPath
$quotedCloudflaredLog = ConvertTo-SingleQuotedPowerShellString -Value $cloudflaredLog
$pythonCommand = Resolve-PythonCommand

$backendCommand = @"
Set-Location -LiteralPath $quotedBackendDir
if ((Test-Path '.venv') -and -not (& '.\.venv\Scripts\python.exe' --version 2>`$null)) {
    Write-Host 'Detected invalid backend .venv, rebuilding...'
    Remove-Item -LiteralPath '.venv' -Recurse -Force
}
if (-not (Test-Path '.venv')) {
    $pythonCommand -m venv .venv
}
& '.\.venv\Scripts\Activate.ps1'
python -m pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8721 --reload
"@

$frontendCommand = @"
Set-Location -LiteralPath $quotedFrontendDir
if (-not (Test-Path 'node_modules')) {
    npm install
}
npm run dev -- --host localhost --port 5179 --strictPort
"@

$cloudflaredCommand = @"
& $quotedCloudflaredPath tunnel --url $localFrontendUrl 2>&1 | Tee-Object -FilePath $quotedCloudflaredLog
"@

Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $backendCommand
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $frontendCommand

Write-Host "Backend window started: http://localhost:8721"
Write-Host "Frontend window started: $appUrl"
Write-Host "Waiting for frontend, up to 60 seconds..."

$frontendDeadline = (Get-Date).AddSeconds(60)
$isFrontendReady = $false

while ((Get-Date) -lt $frontendDeadline) {
    try {
        $response = Invoke-WebRequest -Uri $appUrl -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
        if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
            $isFrontendReady = $true
            break
        }
    }
    catch {
        Start-Sleep -Seconds 2
    }
}

if (-not $isFrontendReady) {
    Write-Warning "Could not reach $appUrl within 60 seconds. Check the frontend PowerShell window logs."
}

Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cloudflaredCommand
Write-Host "Cloudflare Tunnel started. Waiting for the public URL, up to 60 seconds..."

$tunnelDeadline = (Get-Date).AddSeconds(60)
$publicUrl = $null

while ((Get-Date) -lt $tunnelDeadline) {
    if (Test-Path $cloudflaredLog) {
        $logText = Get-Content -Raw -Path $cloudflaredLog -ErrorAction SilentlyContinue
        $match = [regex]::Match($logText, "https://[-a-zA-Z0-9]+\.trycloudflare\.com")
        if ($match.Success) {
            $publicUrl = $match.Value
            break
        }
    }

    Start-Sleep -Seconds 2
}

if ($publicUrl) {
    Write-Host ""
    Write-Host "Public URL: $publicUrl$appPath"
    Write-Host "Tunnel root URL: $publicUrl"
    Write-Host ""
}
else {
    Write-Warning "Could not detect the public URL within 60 seconds. Check the Cloudflare Tunnel PowerShell window log: $cloudflaredLog"
}

