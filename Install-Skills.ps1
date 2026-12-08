#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$PythonPath,
    [string]$AntigravityDir = (Join-Path $env:USERPROFILE '.gemini\config\skills'),
    [string]$CodexDir = (Join-Path $env:USERPROFILE '.codex\skills'),
    [string]$RulesDir = (Join-Path $env:USERPROFILE '.gemini\config\rules'),
    [ValidateSet('antigravity-codex-orchestrator', 'antigravity-codex-verifier', 'antigravity-codex-memory', 'antigravity-codex-desktop-test')]
    [string[]]$Skill,
    [switch]$NoRouting,
    [switch]$Json
)
$ErrorActionPreference = 'Stop'
try {
    $taskPython = $null
    $taskCandidates = @()
    if ($PythonPath) { $taskCandidates += $PythonPath }
    foreach ($taskName in @('python.exe', 'python3.exe', 'py.exe')) {
        $taskCommand = Get-Command $taskName -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($taskCommand) { $taskCandidates += $taskCommand.Source }
    }
    foreach ($taskCandidate in @($taskCandidates | Select-Object -Unique)) {
        if ($taskCandidate -match '\\Microsoft\\WindowsApps\\python[0-9.]*\.exe$') { continue }
        $taskPrefix = @()
        if ([IO.Path]::GetFileName($taskCandidate) -eq 'py.exe') { $taskPrefix = @('-3') }
        try {
            $taskProbe = & $taskCandidate @taskPrefix -c 'import sys;print(sys.executable) if sys.version_info >= (3,10) else sys.exit(1)' 2>$null
            if ($LASTEXITCODE -eq 0 -and $taskProbe) { $taskPython = ([string]$taskProbe).Trim(); break }
        } catch { }
    }
    if (-not $taskPython) { throw 'Python 3.10+ is required. Pass -PythonPath <full path to python.exe>.' }
    $taskArguments = @('-B', (Join-Path $PSScriptRoot 'install_skills.py'), '--antigravity-dir', $AntigravityDir,
        '--codex-dir', $CodexDir, '--rules-dir', $RulesDir)
    if ($NoRouting) { $taskArguments += '--no-routing' }
    foreach ($taskSkill in $Skill) { $taskArguments += @('--skill', $taskSkill) }
    $taskOutput = & $taskPython @taskArguments
    if ($LASTEXITCODE -ne 0) { throw 'Skill installation failed; see the error above.' }
    if ($Json) { Write-Output $taskOutput } else {
        $taskResult = $taskOutput | ConvertFrom-Json
        Write-Host ('Installed ' + $taskResult.installed_skills.Count + ' skills for Antigravity and Codex.')
        Write-Host ('Antigravity: ' + $taskResult.antigravity_dir)
        Write-Host ('Codex: ' + $taskResult.codex_dir)
        Write-Host 'Reload Antigravity skills/rules or restart the app.'
    }
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
