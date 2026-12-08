$ErrorActionPreference = "Stop"

function Fail {
    param([string]$Message)
    Write-Output "FAIL: $Message"
    exit 1
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$buildScript = Join-Path $repoRoot "scripts/release/build-package.ps1"
$validateScript = Join-Path $repoRoot "scripts/release/validate-release-readiness.ps1"
$changelog = Get-Content -LiteralPath (Join-Path $repoRoot "CHANGELOG.md")
$versionLine = $changelog | Where-Object { $_ -match '^##\s*\[\d+\.\d+\.\d+\]' } | Select-Object -First 1
if (-not $versionLine) { Fail "CHANGELOG.md has no released semver section" }
$version = [regex]::Match($versionLine, '^##\s*\[([^\]]+)\]').Groups[1].Value

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $buildScript -Version $version | Out-Null
if ($LASTEXITCODE -ne 0) { Fail "build-package.ps1 failed" }

$versionedZip = Join-Path $repoRoot "dist/Antigravity-Codex-Skills-v$version.zip"
$latestZip = Join-Path $repoRoot "dist/Antigravity-Codex-Skills.zip"
if (-not (Test-Path -LiteralPath $versionedZip -PathType Leaf)) { Fail "versioned ZIP was not created" }
if (-not (Test-Path -LiteralPath $latestZip -PathType Leaf)) { Fail "latest ZIP alias was not created" }

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $validateScript -Version $version -PackageZip $versionedZip | Out-Null
if ($LASTEXITCODE -ne 0) { Fail "validate-release-readiness failed against versioned ZIP" }

$versionedHash = (Get-FileHash -LiteralPath $versionedZip -Algorithm SHA256).Hash
$latestHash = (Get-FileHash -LiteralPath $latestZip -Algorithm SHA256).Hash
if ($versionedHash -ne $latestHash) { Fail "versioned ZIP and latest alias differ" }

Write-Output "test-release-package-ok"
exit 0
