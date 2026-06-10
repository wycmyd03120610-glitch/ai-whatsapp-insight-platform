$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $projectRoot "backend"
$frontendDir = Join-Path $projectRoot "frontend"
$appUrl = "http://localhost:5179/ai-whatsapp-insight"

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

    $processIds = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique |
        Where-Object { $_ -and $_ -ne 0 }

    if (-not $processIds) {
        return
    }

    Write-Host "正在释放端口 $Port..."

    foreach ($processId in $processIds) {
        Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
    }

    $remainingProcessIds = @()
    for ($attempt = 0; $attempt -lt 10; $attempt += 1) {
        Start-Sleep -Milliseconds 300
        $remainingProcessIds = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty OwningProcess -Unique |
            Where-Object { $_ -and $_ -ne 0 }
        if (-not $remainingProcessIds) {
            break
        }
    }

    if ($remainingProcessIds) {
        throw "端口 $Port 释放失败"
    }

    Write-Host "端口释放成功"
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

    throw "找不到可用的 Python，请先安装 Python 3。"
}

if (-not (Test-Path $backendDir)) {
    throw "找不到 backend 目录：$backendDir"
}

if (-not (Test-Path $frontendDir)) {
    throw "找不到 frontend 目录：$frontendDir"
}

Free-Port -Port 8721
Free-Port -Port 5179

$quotedBackendDir = ConvertTo-SingleQuotedPowerShellString -Value $backendDir
$quotedFrontendDir = ConvertTo-SingleQuotedPowerShellString -Value $frontendDir
$pythonCommand = Resolve-PythonCommand

$backendCommand = @"
Set-Location -LiteralPath $quotedBackendDir
function Test-LocalPython {
    try {
        & '.\.venv\Scripts\python.exe' --version *> `$null
        return `$LASTEXITCODE -eq 0
    }
    catch {
        return `$false
    }
}
if ((Test-Path '.venv') -and -not (Test-LocalPython)) {
    Write-Host '检测到 backend .venv 已失效，正在重建...'
    Remove-Item -LiteralPath '.venv' -Recurse -Force
}
if (-not (Test-Path '.venv')) {
    $pythonCommand -m venv .venv
}
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
& '.\.venv\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8721 --reload
"@

$frontendCommand = @"
Set-Location -LiteralPath $quotedFrontendDir
if (-not (Test-Path 'node_modules')) {
    npm install
}
npm run dev -- --host localhost --port 5179 --strictPort
"@

Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $backendCommand
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $frontendCommand

Write-Host "后端窗口已启动：http://localhost:8721"
Write-Host "前端窗口已启动：$appUrl"
Write-Host "正在等待前端页面可访问，最多等待 60 秒..."

$deadline = (Get-Date).AddSeconds(60)
$isReady = $false

while ((Get-Date) -lt $deadline) {
    try {
        $response = Invoke-WebRequest -Uri $appUrl -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
        if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
            $isReady = $true
            break
        }
    }
    catch {
        Start-Sleep -Seconds 2
    }
}

if ($isReady) {
    Write-Host "前端页面已可访问，正在打开浏览器..."
    Start-Process $appUrl
}
else {
    Write-Warning "60 秒内未检测到 $appUrl 可访问，请查看前端 PowerShell 窗口日志。"
}


