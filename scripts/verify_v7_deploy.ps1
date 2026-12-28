<#
.SYNOPSIS
    Automated pre-flight, BM25S rebuild, 68-case full benchmark, and live smoke
    verifier for HVHQ RAG v7.2 on Windows LAN 8 GB RAM (CPU-only, Zero-PyTorch).

.DESCRIPTION
    1. Checks system RAM and physical CPU cores.
    2. Verifies .venv Python packages and confirms PyTorch is NOT imported.
    3. Validates llama-server.exe flags, GGUF model file, and ONNX INT8 + tokenizer.json.
    4. Rebuilds .bm25s indexes (zero pickle, CONTEXTUAL_INDEXING_ENABLED=true) unless -SkipRebuild.
    5. Runs scripts\benchmark_v7.py --mode full on 68-case catalog unless -SkipBenchmark.
    6. Probes live FastAPI endpoints when -CheckLive is specified.
#>
[CmdletBinding()]
param(
    [string]$LlamaServerExe = ".\bin\llama-server.exe",
    [string]$GgufModel = ".\models\model\Qwen3.5-2B-Q4_K_M.gguf",
    [string]$EmbModelDir = ".\models\embedding\bekko-embedding-v1-a25m",
    [string]$RerankerModelDir = ".\models\reranker\gte-multilingual-reranker-base",
    [string[]]$Kbs = @("daotao", "chucdanh"),
    [string]$Profiles = "hybrid_rerank,hybrid_fast_path,parent_child_fast_path",
    [string]$ServerUrl = "http://127.0.0.1:8000",
    [string]$AdminToken = "",
    [switch]$SkipRebuild,
    [switch]$SkipBenchmark,
    [switch]$CheckLive,
    [switch]$LiteMode
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$CatalogPath = Join-Path $RepoRoot "tests\_golden\rag_accuracy\catalog_v7_extended.json"
$BenchmarkScript = Join-Path $RepoRoot "scripts\benchmark_v7.py"
$ReportDir = Join-Path $RepoRoot "plans\reports"

$Results = New-Object System.Collections.Generic.List[object]

function Add-Check {
    param(
        [string]$Step,
        [ValidateSet("PASS", "WARN", "FAIL", "SKIP")]
        [string]$Status,
        [string]$Detail
    )
    $Results.Add([PSCustomObject]@{ Step = $Step; Status = $Status; Detail = $Detail })
    $Prefix = "[$Status]"
    switch ($Status) {
        "PASS" { Write-Host "$Prefix $Step - $Detail" -ForegroundColor Green }
        "WARN" { Write-Host "$Prefix $Step - $Detail" -ForegroundColor Yellow }
        "FAIL" { Write-Host "$Prefix $Step - $Detail" -ForegroundColor Red }
        "SKIP" { Write-Host "$Prefix $Step - $Detail" -ForegroundColor DarkGray }
    }
}

function Resolve-RepoPath {
    param([string]$InputPath)
    if ([System.IO.Path]::IsPathRooted($InputPath)) {
        return $InputPath
    }
    return (Join-Path $RepoRoot $InputPath)
}

Push-Location $RepoRoot
try {
    Write-Host "=== HVHQ RAG v7.2 Windows 8GB LAN Deployment Verifier ===" -ForegroundColor Cyan

    # 1. Hardware & RAM check
    try {
        $os = Get-CimInstance -ClassName Win32_OperatingSystem
        $totalGb = [Math]::Round($os.TotalVisibleMemorySize / 1MB, 2)
        $freeGb = [Math]::Round($os.FreePhysicalMemory / 1MB, 2)
        $cores = [int]((Get-CimInstance -ClassName Win32_Processor | Measure-Object -Property NumberOfCores -Sum).Sum)
        if ($cores -le 0) { $cores = [Environment]::ProcessorCount }
        $hwDetail = "RAM total=${totalGb}GB free=${freeGb}GB cores=$cores"
        if ($totalGb -lt 7.5 -and -not $LiteMode) {
            Add-Check -Step "Hardware & RAM" -Status "WARN" -Detail "$hwDetail (consider -LiteMode for <8GB RAM)"
        } elseif ($freeGb -lt 3.0 -and -not $LiteMode) {
            Add-Check -Step "Hardware & RAM" -Status "WARN" -Detail "$hwDetail (free RAM low; close unused apps before loading LLM)"
        } else {
            Add-Check -Step "Hardware & RAM" -Status "PASS" -Detail $hwDetail
        }
    } catch {
        Add-Check -Step "Hardware & RAM" -Status "WARN" -Detail "Could not query WMI/CIM: $_"
    }

    # 2. Python .venv & Zero-PyTorch check
    if (-not (Test-Path -LiteralPath $PythonExe)) {
        Add-Check -Step "Python venv" -Status "FAIL" -Detail "Missing $PythonExe (install requirements-zero-torch.txt first)"
    } else {
        $pkgCheck = & $PythonExe -c "import sys, onnxruntime, tokenizers, bm25s, faiss, nh3, httpx, docx, pypdf; import core.onnx_embedding, core.onnx_reranker; print('TORCH_LOADED=' + str('torch' in sys.modules)); print('VERSIONS=' + onnxruntime.__version__ + '/' + tokenizers.__version__ + '/' + bm25s.__version__)" 2>&1
        if ($LASTEXITCODE -eq 0 -and ($pkgCheck -join "`n") -match "TORCH_LOADED=False") {
            Add-Check -Step "Zero-PyTorch venv" -Status "PASS" -Detail (($pkgCheck | Where-Object { $_ -like "VERSIONS=*" }) -join " ")
        } else {
            Add-Check -Step "Zero-PyTorch venv" -Status "FAIL" -Detail ($pkgCheck -join " | ")
        }
    }

    # 3. llama-server.exe & Model Artifacts check
    $LlamaFull = Resolve-RepoPath $LlamaServerExe
    $GgufFull = Resolve-RepoPath $GgufModel
    $EmbFull = Resolve-RepoPath $EmbModelDir
    $RerankFull = Resolve-RepoPath $RerankerModelDir

    if (Test-Path -LiteralPath $LlamaFull) {
        $helpText = (& $LlamaFull --help 2>&1) -join "`n"
        # Every flag start_v7_zero_torch.ps1 passes. One unknown flag makes the server exit.
        $needed = @("--parallel", "--cache-ram", "--ctx-checkpoints", "--no-chat-input-special", "-ctk", "-ctv")
        $missing = @($needed | Where-Object { $helpText -notmatch [regex]::Escape($_) })
        if ($missing.Count -eq 0) {
            Add-Check -Step "llama-server.exe" -Status "PASS" -Detail "All launcher flags supported"
        } else {
            Add-Check -Step "llama-server.exe" -Status "FAIL" -Detail "Update llama.cpp (v1.2.0+); unsupported flags: $($missing -join ', ')"
        }
    } else {
        Add-Check -Step "llama-server.exe" -Status "FAIL" -Detail "Not found: $LlamaFull"
    }

    if (Test-Path -LiteralPath $GgufFull) {
        $sizeMb = [Math]::Round(((Get-Item -LiteralPath $GgufFull).Length / 1MB), 1)
        Add-Check -Step "GGUF LLM model" -Status "PASS" -Detail "$(Split-Path -Leaf $GgufFull) (${sizeMb} MB)"
    } else {
        Add-Check -Step "GGUF LLM model" -Status "FAIL" -Detail "Not found: $GgufFull"
    }

    if (Test-Path -LiteralPath $PythonExe) {
        $embCheck = & $PythonExe -c "import sys; from core.onnx_embedding import has_onnx_model, resolve_onnx_model_file; p = sys.argv[1]; f = resolve_onnx_model_file(p, 'int8'); ok = has_onnx_model(p); print(f'OK={ok} FILE={f.name if f else None}')" $EmbFull 2>&1
        if ($LASTEXITCODE -eq 0 -and ($embCheck -join " ") -match "OK=True") {
            Add-Check -Step "ONNX Embedding" -Status "PASS" -Detail ($embCheck -join " ")
        } else {
            Add-Check -Step "ONNX Embedding" -Status "FAIL" -Detail "Missing .onnx or tokenizer.json in $EmbFull ($($embCheck -join ' '))"
        }

        if ($LiteMode) {
            Add-Check -Step "ONNX Reranker" -Status "SKIP" -Detail "Skipped in -LiteMode (reranker disabled)"
        } else {
            $rrCheck = & $PythonExe -c "import sys; from core.onnx_embedding import has_onnx_model, resolve_onnx_model_file; p = sys.argv[1]; f = resolve_onnx_model_file(p, 'int8'); ok = has_onnx_model(p); print(f'OK={ok} FILE={f.name if f else None}')" $RerankFull 2>&1
            if ($LASTEXITCODE -eq 0 -and ($rrCheck -join " ") -match "OK=True") {
                Add-Check -Step "ONNX Reranker" -Status "PASS" -Detail ($rrCheck -join " ")
            } else {
                Add-Check -Step "ONNX Reranker" -Status "FAIL" -Detail "Missing .onnx or tokenizer.json in $RerankFull ($($rrCheck -join ' '))"
            }
        }
    }

    # Export consistent V7.1 environment for rebuild & benchmark
    $env:LLM_BACKEND = "llama_server"
    $env:LLM_MODEL_PROFILE = [System.IO.Path]::GetFileNameWithoutExtension($GgufFull)
    $env:EMBEDDING_BACKEND = "onnx"
    $env:EMB_MODEL = $EmbFull
    $env:ONNX_QUANT_PREFERENCE = "int8"
    $env:CONTEXTUAL_INDEXING_ENABLED = "true"
    $env:PARENT_CHILD_EXPANSION_ENABLED = "true"
    $env:ADAPTIVE_FAST_PATH_ENABLED = "true"
    $env:ALLOW_LEGACY_BM25_PICKLE = "0"
    if ($LiteMode) {
        $env:RERANKER_BACKEND = "auto"
        $env:PRELOAD_RERANKER = "false"
        $env:ORT_DISABLE_MEM_ARENA = "1"
    } else {
        $env:RERANKER_BACKEND = "onnx"
        $env:RERANKER_PATH = $RerankFull
    }

    # 4. Rebuild .bm25s indexes (no pickle)
    if ($SkipRebuild) {
        Add-Check -Step "Rebuild .bm25s" -Status "SKIP" -Detail "Skipped via -SkipRebuild"
    } elseif (-not (Test-Path -LiteralPath $PythonExe)) {
        Add-Check -Step "Rebuild .bm25s" -Status "FAIL" -Detail "Python venv unavailable"
    } else {
        foreach ($kb in $Kbs) {
            $buildOut = & $PythonExe -c "import sys; from pathlib import Path; from index_and_run import build_index_for_kb, kb_paths; from core.bm25_index import bm25s_dir_for; kb = sys.argv[1]; n = build_index_for_kb(kb); fi, mj, bm = kb_paths(kb); bdir = bm25s_dir_for(bm); meta = bdir / 'meta.json'; assert fi.exists() and mj.exists() and meta.exists(), f'Missing artifacts for {kb}'; print(f'CHUNKS={n} BM25S={bdir} META=OK')" $kb 2>&1
            if ($LASTEXITCODE -eq 0 -and ($buildOut -join " ") -match "META=OK") {
                Add-Check -Step "Rebuild .bm25s ($kb)" -Status "PASS" -Detail (($buildOut | Select-Object -Last 1) -join " ")
            } else {
                Add-Check -Step "Rebuild .bm25s ($kb)" -Status "FAIL" -Detail ($buildOut -join " | ")
            }
        }
    }

    # 5. Full 68-case benchmark
    if ($SkipBenchmark) {
        Add-Check -Step "Benchmark full (68c)" -Status "SKIP" -Detail "Skipped via -SkipBenchmark"
    } elseif (-not (Test-Path -LiteralPath $BenchmarkScript) -or -not (Test-Path -LiteralPath $CatalogPath)) {
        Add-Check -Step "Benchmark full (68c)" -Status "FAIL" -Detail "Missing benchmark_v7.py or catalog_v7_extended.json"
    } else {
        $benchProfiles = if ($LiteMode) { "no_rerank,hybrid_fast_path" } else { $Profiles }
        Write-Host "[INFO] Running scripts\benchmark_v7.py --mode full --profiles $benchProfiles ..." -ForegroundColor Cyan
        & $PythonExe $BenchmarkScript --mode full --catalog $CatalogPath --profiles $benchProfiles --output-dir $ReportDir
        if ($LASTEXITCODE -eq 0) {
            Add-Check -Step "Benchmark full (68c)" -Status "PASS" -Detail "Completed with exit 0; report saved in $ReportDir"
        } else {
            Add-Check -Step "Benchmark full (68c)" -Status "FAIL" -Detail "benchmark_v7.py exited with code $LASTEXITCODE"
        }
    }

    # 6. Live FastAPI service probe
    if ($CheckLive) {
        $Base = $ServerUrl.TrimEnd("/")
        try {
            $live = Invoke-WebRequest -Uri "$Base/api/v1/health/live" -UseBasicParsing -TimeoutSec 10
            $nosniff = $live.Headers["X-Content-Type-Options"]
            if ($live.StatusCode -eq 200 -and $nosniff -eq "nosniff") {
                Add-Check -Step "Live /health/live" -Status "PASS" -Detail "HTTP 200, X-Content-Type-Options=nosniff"
            } elseif ($live.StatusCode -eq 200) {
                Add-Check -Step "Live /health/live" -Status "WARN" -Detail "HTTP 200, missing X-Content-Type-Options=nosniff"
            } else {
                Add-Check -Step "Live /health/live" -Status "FAIL" -Detail "HTTP $($live.StatusCode)"
            }
        } catch {
            Add-Check -Step "Live /health/live" -Status "FAIL" -Detail "Request failed: $_"
        }

        try {
            $ready = Invoke-WebRequest -Uri "$Base/api/v1/health/ready" -UseBasicParsing -TimeoutSec 10
            if ($ready.StatusCode -eq 200) {
                Add-Check -Step "Live /health/ready" -Status "PASS" -Detail "HTTP 200"
            } else {
                Add-Check -Step "Live /health/ready" -Status "FAIL" -Detail "HTTP $($ready.StatusCode)"
            }
        } catch {
            Add-Check -Step "Live /health/ready" -Status "FAIL" -Detail "Not ready or unreachable: $_"
        }

        try {
            $modelsResp = Invoke-WebRequest -Uri "$Base/models" -UseBasicParsing -TimeoutSec 10
            if ($modelsResp.StatusCode -eq 200) {
                Add-Check -Step "Live /models" -Status "PASS" -Detail "HTTP 200"
            } else {
                Add-Check -Step "Live /models" -Status "FAIL" -Detail "HTTP $($modelsResp.StatusCode)"
            }
        } catch {
            Add-Check -Step "Live /models" -Status "FAIL" -Detail "Request failed: $_"
        }

        if (-not [string]::IsNullOrWhiteSpace($AdminToken)) {
            try {
                $admHeaders = @{ Authorization = "Bearer $AdminToken" }
                $admHealth = Invoke-WebRequest -Uri "$Base/api/v1/health" -Headers $admHeaders -UseBasicParsing -TimeoutSec 10
                Add-Check -Step "Admin /api/v1/health" -Status ($(if ($admHealth.StatusCode -eq 200) { "PASS" } else { "FAIL" })) -Detail "HTTP $($admHealth.StatusCode)"
            } catch {
                Add-Check -Step "Admin /api/v1/health" -Status "FAIL" -Detail "Request failed: $_"
            }
        }

        try {
            $askBody = @{
                question = "Điều 9 quy định điều kiện dự thi kết thúc học phần như thế nào?"
                kb = "daotao"
                top_k = 5
                use_hybrid = $true
                use_reranker = (-not $LiteMode)
            } | ConvertTo-Json -Compress
            $askResp = Invoke-RestMethod -Method Post -Uri "$Base/ask" -ContentType "application/json; charset=utf-8" -Body ([System.Text.Encoding]::UTF8.GetBytes($askBody)) -TimeoutSec 120
            if ($askResp -and $askResp.answer) {
                Add-Check -Step "Smoke POST /ask" -Status "PASS" -Detail "Answer len=$($askResp.answer.Length), citations=$($askResp.citations.Count)"
            } else {
                Add-Check -Step "Smoke POST /ask" -Status "FAIL" -Detail "Empty answer returned"
            }
        } catch {
            Add-Check -Step "Smoke POST /ask" -Status "FAIL" -Detail "Request failed: $_"
        }
    } else {
        Add-Check -Step "Live endpoints" -Status "SKIP" -Detail "Pass -CheckLive after starting start_v7_zero_torch.ps1"
    }

    Write-Host "`n=== Verification Summary ===" -ForegroundColor Cyan
    $Results | Format-Table -AutoSize
    $FailCount = @($Results | Where-Object { $_.Status -eq "FAIL" }).Count
    if ($FailCount -gt 0) {
        Write-Host "[ERROR] Verification completed with $FailCount failed check(s)." -ForegroundColor Red
        exit 1
    }
    Write-Host "[OK] All checks passed (or skipped)." -ForegroundColor Green
    exit 0
}
finally {
    Pop-Location
}
