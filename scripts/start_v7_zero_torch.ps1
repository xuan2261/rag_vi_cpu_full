<#
.SYNOPSIS
    Launch HVHQ RAG v7 in zero-PyTorch CPU-friendly mode (llama-server + ONNX INT8)
    for target 8 GB RAM Windows LAN PCs.

.DESCRIPTION
    1. Validates llama-server binary, GGUF model, ONNX embedding/reranker directories,
       and Python venv.
    2. Starts llama-server.exe in the background with KV-cache quantization (-ctk q8_0 -ctv q8_0), one slot and a small prompt cache (llama-server defaults to 4 slots and an 8 GB cache).
    3. Polls http://127.0.0.1:<LlamaPort>/health until HTTP 200.
    4. Exports v7 runtime environment variables and starts index_and_run.py.
    5. Cleanly terminates llama-server in a finally block when FastAPI stops.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$LlamaServerExe,

    [Parameter(Mandatory = $true)]
    [string]$GgufModel,

    [Parameter(Mandatory = $true)]
    [string]$EmbModelDir,

    # Leave empty on 4-6 GB machines to run without a reranker.
    [string]$RerankerModelDir = "",

    [string]$HostAddr = "0.0.0.0",
    [int]$Port = 8000,
    [int]$LlamaPort = 8081,
    [int]$CtxLen = 4096,
    [int]$Threads = 0,
    [int]$CacheRamMiB = 256,
    [int]$HealthTimeoutSec = 90
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Assert-PathExists {
    param(
        [string]$PathValue,
        [string]$Label
    )
    if ([string]::IsNullOrWhiteSpace($PathValue) -or -not (Test-Path -LiteralPath $PathValue)) {
        Write-Error "$Label not found: '$PathValue'"
        exit 1
    }
}

$RepoRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$EntryScript = Join-Path $RepoRoot "index_and_run.py"

Assert-PathExists -PathValue $LlamaServerExe -Label "llama-server executable"
Assert-PathExists -PathValue $GgufModel -Label "GGUF model file"
Assert-PathExists -PathValue $EmbModelDir -Label "ONNX embedding model directory"
if (-not [string]::IsNullOrWhiteSpace($RerankerModelDir)) {
    Assert-PathExists -PathValue $RerankerModelDir -Label "ONNX reranker model directory"
}
Assert-PathExists -PathValue $PythonExe -Label "Project venv Python"
Assert-PathExists -PathValue $EntryScript -Label "index_and_run.py"

if ($Threads -le 0) {
    try {
        $cpuInfo = Get-CimInstance -ClassName Win32_Processor | Measure-Object -Property NumberOfCores -Sum
        $Threads = [int]$cpuInfo.Sum
    } catch {
        $Threads = [Environment]::ProcessorCount
    }
    if ($Threads -le 0) {
        $Threads = 4
    }
    Write-Host "[INFO] Auto-detected physical CPU cores: $Threads"
}

$LlamaArgs = @(
    "-m", $GgufModel,
    "--host", "127.0.0.1",
    "--port", "$LlamaPort",
    "-c", "$CtxLen",
    "-b", "512",
    "-t", "$Threads",
    "-ngl", "0",
    "-ctk", "q8_0",
    "-ctv", "q8_0",
    "--parallel", "1",
    "--cache-ram", "$CacheRamMiB",
    "--ctx-checkpoints", "4",
    "--no-chat-input-special"
)

$HealthUrl = "http://127.0.0.1:$LlamaPort/health"
$LlamaProcess = $null

try {
    Write-Host "[INFO] Starting llama-server on $HealthUrl (ctx=$CtxLen, threads=$Threads)..."
    $LlamaProcess = Start-Process -FilePath $LlamaServerExe -ArgumentList $LlamaArgs -PassThru -NoNewWindow

    $Deadline = (Get-Date).AddSeconds($HealthTimeoutSec)
    $Healthy = $false
    while ((Get-Date) -lt $Deadline) {
        if ($LlamaProcess.HasExited) {
            throw "llama-server exited prematurely with code $($LlamaProcess.ExitCode)."
        }
        try {
            $Resp = Invoke-WebRequest -Uri $HealthUrl -UseBasicParsing -TimeoutSec 2
            if ($Resp.StatusCode -eq 200) {
                $Healthy = $true
                break
            }
        } catch {
            # Server still warming up.
        }
        Start-Sleep -Milliseconds 500
    }

    if (-not $Healthy) {
        throw "Timed out waiting for llama-server health check at $HealthUrl after ${HealthTimeoutSec}s."
    }
    Write-Host "[INFO] llama-server is healthy."

    # Export v7 zero-PyTorch runtime configuration
    $env:LLM_BACKEND = "llama_server"
    $env:LLAMA_SERVER_URL = "http://127.0.0.1:$LlamaPort"
    $env:LLM_MODEL_PROFILE = [System.IO.Path]::GetFileNameWithoutExtension($GgufModel)
    $env:ORT_NUM_THREADS = [Math]::Max(1, [Math]::Min(4, [Math]::Floor($Threads / 2)))
    $env:EMBEDDING_BACKEND = "onnx"
    $env:RERANKER_BACKEND = "onnx"
    $env:ONNX_QUANT_PREFERENCE = "int8"
    $env:PARENT_CHILD_EXPANSION_ENABLED = "true"
    $env:ADAPTIVE_FAST_PATH_ENABLED = "true"
    $env:EMB_MODEL = $EmbModelDir
    if ([string]::IsNullOrWhiteSpace($RerankerModelDir)) {
        $env:RERANKER_BACKEND = "none"
        $env:PRELOAD_RERANKER = "false"
    } else {
        $env:RERANKER_PATH = $RerankerModelDir
    }
    $env:HOST = $HostAddr
    $env:PORT = "$Port"

    Write-Host "[INFO] Launching FastAPI app on ${HostAddr}:${Port} (LLM_BACKEND=llama_server, EMBEDDING_BACKEND=onnx, RERANKER_BACKEND=onnx)..."
    Push-Location $RepoRoot
    try {
        & $PythonExe $EntryScript
    } finally {
        Pop-Location
    }
}
finally {
    if ($null -ne $LlamaProcess -and -not $LlamaProcess.HasExited) {
        Write-Host "[INFO] Stopping llama-server (PID $($LlamaProcess.Id))..."
        try {
            Stop-Process -Id $LlamaProcess.Id -Force -ErrorAction SilentlyContinue
            $LlamaProcess.WaitForExit(5000) | Out-Null
        } catch {
            Write-Warning "Failed to terminate llama-server cleanly: $_"
        }
    }
}
