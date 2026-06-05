$ErrorActionPreference = "Stop"

$ports = 8721, 5179

foreach ($port in $ports) {
    $connections = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
    $processIds = $connections |
        Select-Object -ExpandProperty OwningProcess -Unique |
        Where-Object { $_ -and $_ -ne 0 }

    foreach ($processId in $processIds) {
        try {
            Stop-Process -Id $processId -Force
            Write-Host "已停止端口 $port 对应的进程 PID=$processId"
        }
        catch {
            Write-Warning "无法停止端口 $port 对应的进程 PID=$processId：$($_.Exception.Message)"
        }
    }

    if (-not $processIds) {
        Write-Host "端口 $port 当前没有监听进程"
    }
}

