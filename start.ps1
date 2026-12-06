[CmdletBinding()]
param(
    [switch]$NoBrowser,
    [switch]$Stop
)

$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$runtimeDir = Join-Path $projectRoot '.cache\launcher'
$statePath = Join-Path $runtimeDir 'processes.json'
$appUrl = 'http://127.0.0.1:5173'
$owned = @()

function Get-JsonEndpoint([string]$Url) {
    try { return Invoke-RestMethod -Uri $Url -TimeoutSec 5 } catch { return $null }
}

function Test-Port([int]$Port) {
    $client = New-Object Net.Sockets.TcpClient
    try {
        $pending = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
        if (-not $pending.AsyncWaitHandle.WaitOne(500)) { return $false }
        $client.EndConnect($pending)
        return $true
    } catch { return $false } finally { $client.Dispose() }
}

function Save-State {
    ConvertTo-Json -InputObject @($script:owned) -Depth 4 | Set-Content -LiteralPath $statePath -Encoding UTF8
}

function Get-OwnedProcess($Record) {
    if (-not $Record -or -not $Record.Id -or -not $Record.Started -or -not $Record.Executable) { return $null }
    $serviceProcess = Get-Process -Id $Record.Id -ErrorAction SilentlyContinue
    if ($serviceProcess -and
        $serviceProcess.StartTime.ToUniversalTime().ToString('o') -eq $Record.Started -and
        $serviceProcess.Path -eq $Record.Executable) { return $serviceProcess }
    return $null
}

function Start-ServiceProcess([string]$Name, [string]$Executable, [string[]]$Arguments) {
    $serviceProcess = Start-Process -FilePath $Executable -ArgumentList $Arguments `
        -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $runtimeDir "$Name.log") `
        -RedirectStandardError (Join-Path $runtimeDir "$Name.error.log")
    $script:owned += [pscustomobject]@{
        Name = $Name
        Id = $serviceProcess.Id
        Started = $serviceProcess.StartTime.ToUniversalTime().ToString('o')
        Executable = $serviceProcess.Path
    }
    Save-State
    Write-Host "Started $Name."
    return $serviceProcess
}

function Wait-Ready([string]$Name, [scriptblock]$Probe, $ServiceProcess) {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while ($timer.Elapsed.TotalSeconds -lt 90) {
        if (& $Probe) { Write-Host "$Name is ready."; return }
        if ($ServiceProcess -and $ServiceProcess.HasExited) {
            throw "$Name exited. Check $runtimeDir\$Name.error.log"
        }
        Start-Sleep -Milliseconds 1000
    }
    throw "$Name did not become ready within 90 seconds. Check the logs in $runtimeDir."
}

function Test-Frontend {
    try {
        $page = Invoke-WebRequest -UseBasicParsing -Uri "$appUrl/src/App.tsx" -TimeoutSec 5
        return $page.Content -match 'MISRA AI'
    } catch { return $false }
}

try {
    if (Test-Path -LiteralPath $statePath) {
        $savedRecords = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
        $owned = @(foreach ($record in $savedRecords) {
            if (Get-OwnedProcess $record) { $record }
        })
    }
    if ($Stop) {
        foreach ($record in $owned) {
            if (Get-OwnedProcess $record) {
                # Kill only a verified launcher-owned process and its worker children.
                & taskkill.exe /PID $record.Id /T /F | Out-Null
                if ($LASTEXITCODE -ne 0) { throw "Could not stop $($record.Name)." }
                Write-Host "Stopped $($record.Name)."
            }
        }
        if (Test-Path -LiteralPath $statePath) { Remove-Item -LiteralPath $statePath }
        Write-Host 'Done. Services started outside this launcher were left running.'
        exit 0
    }

    New-Item -ItemType Directory -Path $runtimeDir -Force | Out-Null
    Save-State
    $pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $pythonPath)) { $pythonPath = (Get-Command python.exe -ErrorAction Stop).Source }
    $nodePath = (Get-Command node.exe -ErrorAction Stop).Source
    $ollamaPath = (Get-Command ollama.exe -ErrorAction Stop).Source
    $vitePath = Join-Path $projectRoot 'frontend\node_modules\vite\bin\vite.js'
    if (-not (Test-Path -LiteralPath $vitePath)) { throw 'Frontend dependencies are missing. Run: npm.cmd --prefix frontend ci' }
    & $pythonPath -c 'import uvicorn, fastapi, mcp, pycparser, requests, multipart' 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Python dependencies are missing. Run: & '$pythonPath' -m pip install -r requirements.txt" }

    $ollamaProcess = $null
    if (-not (Test-Port 11434)) { $ollamaProcess = Start-ServiceProcess 'ollama' $ollamaPath @('serve') }
    Wait-Ready 'ollama' { $tags = Get-JsonEndpoint 'http://127.0.0.1:11434/api/tags'; $null -ne $tags.models } $ollamaProcess
    $tags = Get-JsonEndpoint 'http://127.0.0.1:11434/api/tags'
    if (-not ($tags.models | Where-Object { $_.name -eq 'tinyllama:latest' })) {
        throw 'TinyLlama is not installed. Run: ollama pull tinyllama:latest, then run this launcher again.'
    }

    $backendProcess = $null
    if (Test-Port 8000) {
        $api = Get-JsonEndpoint 'http://127.0.0.1:8000/openapi.json'
        if ($api.info.title -ne 'MISRA C:2012 Analysis Platform') { throw 'Port 8000 is occupied by another service. Free that port and retry.' }
        Write-Host 'Reusing the running MISRA backend.'
    } else {
        $backendProcess = Start-ServiceProcess 'backend' $pythonPath @('-m','uvicorn','backend.api.main:app','--host','127.0.0.1','--port','8000')
    }
    Wait-Ready 'backend' {
        $status = Get-JsonEndpoint 'http://127.0.0.1:8000/api/agent-status'
        $status.mcp_connected -and $status.ollama_connected -and $status.model_available -and $status.static_analyzer_available
    } $backendProcess

    $frontendProcess = $null
    if (Test-Port 5173) {
        if (-not (Test-Frontend)) { throw 'Port 5173 is occupied by another application. Free that port and retry.' }
        Write-Host 'Reusing the running MISRA frontend.'
    } else {
        $frontendRoot = Join-Path $projectRoot 'frontend'
        $frontendProcess = Start-ServiceProcess 'frontend' $nodePath @(('"' + $vitePath + '"'), ('"' + $frontendRoot + '"'), '--host','127.0.0.1','--port','5173','--strictPort')
    }
    Wait-Ready 'frontend' { Test-Frontend } $frontendProcess
    Write-Host "`nMISRA is ready: $appUrl" -ForegroundColor Green
    Write-Host "Logs: $runtimeDir"
    Write-Host 'Stop services started by this launcher with: .\start.cmd -Stop'
    if (-not $NoBrowser) { Start-Process $appUrl }
    exit 0
} catch {
    Write-Host "`nStartup failed: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'Fix the issue and rerun. To stop services this launcher started, use: .\start.cmd -Stop'
    exit 1
}
