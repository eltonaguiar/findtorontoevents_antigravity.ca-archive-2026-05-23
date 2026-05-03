<#
.SYNOPSIS
    Fan-out swarm dispatcher: runs (PR x engine) review jobs in parallel,
    aggregates with merge-captain, optionally runs red-team pass.

.EXAMPLE
    pwsh tools/swarm/swarm_dispatch.ps1 -Prs 669,676,665 -Engines claude,gemini,deepseek

.PARAMETER Prs
    Comma-separated PR numbers.

.PARAMETER Engines
    Engines to fan out per PR. Default: claude,gemini,deepseek.
    Supported: claude,gemini,opencode,kilo,copilot,deepseek,cerebras,xai,inception,ollama_cloud

.PARAMETER MaxParallel
    Throttle on concurrent worker jobs. Default 4.

.PARAMETER SkipMerge
    Skip merge-captain aggregation step.

.PARAMETER SkipRedteam
    Skip red-team pass.

.PARAMETER PromptFile
    Override default prompt template. Default: tools/swarm/prompts/pr_review.md

.PARAMETER RunDir
    Override output dir. Default: swarm_runs/<UTC-timestamp>

.NOTES
    Workers are read-only. Comment posting is gated by comment_poster.ps1.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][int[]]$Prs,
    [string[]]$Engines = @('claude', 'gemini', 'deepseek'),
    [int]$MaxParallel = 4,
    [switch]$SkipMerge,
    [switch]$SkipRedteam,
    [string]$PromptFile = "$PSScriptRoot/prompts/pr_review.md",
    [string]$RunDir
)

$ErrorActionPreference = 'Stop'

$repoRoot = (Resolve-Path "$PSScriptRoot/../..").Path
$ts = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
if (-not $RunDir) { $RunDir = Join-Path $repoRoot "swarm_runs/$ts" }
New-Item -ItemType Directory -Path $RunDir -Force | Out-Null

$workerScript = Join-Path $repoRoot 'tools/swarm/worker_runner.py'
$validateScript = Join-Path $repoRoot 'tools/swarm/schema_validate.py'
$mergePrompt = Join-Path $repoRoot 'tools/swarm/prompts/merge_reviews.md'
$redteamPrompt = Join-Path $repoRoot 'tools/swarm/prompts/redteam.md'

Write-Host "[swarm] run dir: $RunDir"
Write-Host "[swarm] PRs: $($Prs -join ',')  engines: $($Engines -join ',')"

$plan = @()
foreach ($pr in $Prs) {
    foreach ($eng in $Engines) {
        $outFile = Join-Path $RunDir "pr_${pr}.${eng}.json"
        $plan += [pscustomobject]@{ Pr = $pr; Engine = $eng; OutFile = $outFile }
    }
}

Write-Host "[swarm] dispatching $($plan.Count) jobs (max-parallel=$MaxParallel)"

$jobs = @()
foreach ($task in $plan) {
    while (@($jobs | Where-Object { $_.State -eq 'Running' }).Count -ge $MaxParallel) {
        Start-Sleep -Milliseconds 500
    }
    $job = Start-Job -ScriptBlock {
        param($repoRoot, $worker, $engine, $promptFile, $outFile, $pr)
        Set-Location $repoRoot
        & python $worker `
            --engine $engine `
            --prompt-file $promptFile `
            --out-file $outFile `
            --pr $pr 2>&1
        if ($LASTEXITCODE -ne 0) {
            "[swarm-job] python exit $LASTEXITCODE for engine=$engine pr=$pr"
        }
    } -ArgumentList $repoRoot, $workerScript, $task.Engine, $PromptFile, $task.OutFile, $task.Pr -Name "swarm-pr$($task.Pr)-$($task.Engine)"
    $jobs += $job
}

Write-Host "[swarm] waiting for $($jobs.Count) workers..."
$jobs | Wait-Job | Out-Null
foreach ($j in $jobs) {
    Receive-Job -Job $j 2>&1 | Out-File -FilePath (Join-Path $RunDir "_job_$($j.Name).log") -Encoding utf8
    Remove-Job -Job $j -Force | Out-Null
}

# Schema-validate every output.
$validResults = @()
$invalidResults = @()
foreach ($task in $plan) {
    if (-not (Test-Path $task.OutFile)) {
        Write-Warning "[swarm] missing output: $($task.OutFile)"
        $invalidResults += $task.OutFile
        continue
    }
    $validateOut = & python $validateScript $task.OutFile 2>&1
    $rc = $LASTEXITCODE
    if ($rc -eq 0) {
        $validResults += $task.OutFile
    } else {
        Write-Warning "[swarm] schema-invalid: $($task.OutFile) :: $validateOut"
        $invalidResults += $task.OutFile
    }
}

Write-Host "[swarm] validation: $($validResults.Count) ok / $($invalidResults.Count) invalid"
$summary = [pscustomobject]@{
    ts = $ts
    run_dir = $RunDir
    prs = $Prs
    engines = $Engines
    valid_files = $validResults
    invalid_files = $invalidResults
    plan = $plan
}
$summary | ConvertTo-Json -Depth 8 | Out-File -FilePath (Join-Path $RunDir '_summary.json') -Encoding utf8

if ($SkipMerge) {
    Write-Host "[swarm] -SkipMerge set, exiting after fan-out"
    return
}
if ($validResults.Count -eq 0) {
    Write-Warning "[swarm] no valid worker outputs; cannot run merge-captain"
    return
}

# Build merge-captain payload.
$mergeInputPath = Join-Path $RunDir '_merge_input.md'
$fence = '```'
$mergeBody = New-Object System.Collections.Generic.List[string]
$mergeBody.Add((Get-Content $mergePrompt -Raw))
$mergeBody.Add("`n## Worker outputs to consolidate`n")
foreach ($f in $validResults) {
    $leaf = Split-Path $f -Leaf
    $mergeBody.Add("`n### $leaf`n${fence}json")
    $mergeBody.Add((Get-Content $f -Raw))
    $mergeBody.Add($fence)
}
($mergeBody -join "`n") | Out-File -FilePath $mergeInputPath -Encoding utf8

$mergeOut = Join-Path $RunDir 'final_merge_plan.json'
Write-Host "[swarm] running merge-captain (claude opus)..."
& python $workerScript `
    --engine claude `
    --prompt-file $mergeInputPath `
    --out-file $mergeOut `
    --model opus 2>&1 | Out-File (Join-Path $RunDir '_merge.log') -Encoding utf8

if (-not $SkipRedteam -and (Test-Path $mergeOut)) {
    $redteamInputPath = Join-Path $RunDir '_redteam_input.md'
    $redteamBody = @(
        (Get-Content $redteamPrompt -Raw),
        "`n## Aggregated plan to verify`n",
        "${fence}json",
        (Get-Content $mergeOut -Raw),
        $fence
    )
    ($redteamBody -join "`n") | Out-File -FilePath $redteamInputPath -Encoding utf8

    $redteamOut = Join-Path $RunDir 'redteam.json'
    Write-Host "[swarm] running fabrication-red-team (claude opus)..."
    & python $workerScript `
        --engine claude `
        --prompt-file $redteamInputPath `
        --out-file $redteamOut `
        --model opus 2>&1 | Out-File (Join-Path $RunDir '_redteam.log') -Encoding utf8
}

Write-Host "[swarm] done. Run dir: $RunDir"
Write-Host "[swarm] To post comments: pwsh tools/swarm/comment_poster.ps1 -RunDir '$RunDir'"
