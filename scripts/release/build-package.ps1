param(
    [Parameter(Mandatory = $true)]
    [string]$Version,

    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"

if ($Version -notmatch '^\d+\.\d+\.\d+(-[a-zA-Z0-9.]+)?$') {
    throw "Version '$Version' is not semver. Expected: X.Y.Z or X.Y.Z-prerelease"
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$distDir = Join-Path $repoRoot "dist"
$packageDir = Join-Path $distDir "Antigravity-Codex-Skills"
$latestZip = Join-Path $distDir "Antigravity-Codex-Skills.zip"
$versionedZip = Join-Path $distDir "Antigravity-Codex-Skills-v$Version.zip"

function Assert-UnderRoot {
    param([string]$PathToCheck, [string]$Root)
    $resolvedRoot = (Resolve-Path -LiteralPath $Root).Path.TrimEnd('\', '/')
    $candidate = [System.IO.Path]::GetFullPath($PathToCheck).TrimEnd('\', '/')
    if (-not $candidate.StartsWith($resolvedRoot + [System.IO.Path]::DirectorySeparatorChar, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to modify a path outside the repository: $candidate"
    }
}

if (-not (Test-Path -LiteralPath $distDir)) {
    New-Item -ItemType Directory -Force -Path $distDir | Out-Null
}

foreach ($path in @($packageDir, $latestZip, $versionedZip)) {
    Assert-UnderRoot $path $repoRoot
}

if (Test-Path -LiteralPath $packageDir) { Remove-Item -Recurse -Force -LiteralPath $packageDir }
if (Test-Path -LiteralPath $latestZip) { Remove-Item -Force -LiteralPath $latestZip }
if (Test-Path -LiteralPath $versionedZip) { Remove-Item -Force -LiteralPath $versionedZip }

Push-Location $repoRoot
try {
    & $Python -B build_pack.py $packageDir
    if ($LASTEXITCODE -ne 0) { throw "build_pack.py failed with exit code $LASTEXITCODE" }
} finally {
    Pop-Location
}

$builtZip = Join-Path $distDir "Antigravity-Codex-Skills.zip"
if (-not (Test-Path -LiteralPath $builtZip -PathType Leaf)) {
    throw "Package builder did not create $builtZip"
}
Copy-Item -LiteralPath $builtZip -Destination $versionedZip

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::OpenRead($versionedZip)
try {
    $entries = @($zip.Entries | ForEach-Object { $_.FullName })
    if (-not ($entries -contains "Antigravity-Codex-Skills/README.md")) {
        throw "Release ZIP does not contain the package README at its archive root."
    }
    if (@($entries | Where-Object { $_ -match '(^|/)(tests|\.github|\.git|dist)(/|$)' }).Count -gt 0) {
        throw "Release ZIP contains repository-only files."
    }
    if (@($entries | Where-Object { $_.Contains("\") }).Count -gt 0) {
        throw "Release ZIP contains non-portable backslash entry names."
    }
} finally {
    $zip.Dispose()
}

$sha = (Get-FileHash -LiteralPath $versionedZip -Algorithm SHA256).Hash.ToLower()
$size = [Math]::Round((Get-Item -LiteralPath $versionedZip).Length / 1KB, 1)
Write-Output "Built: $versionedZip"
Write-Output "Alias: $latestZip"
Write-Output "Size:  $size KB"
Write-Output "SHA256: $sha"
