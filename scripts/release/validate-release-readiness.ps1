param(
    [Parameter(Mandatory = $true)]
    [string]$Version,

    [string]$RepoRoot = "",

    [string]$PackageZip = ""
)

$ErrorActionPreference = "Stop"

function Add-Problem {
    param(
        [System.Collections.Generic.List[string]]$Problems,
        [string]$Message
    )
    $Problems.Add($Message)
}

if ($Version -notmatch '^\d+\.\d+\.\d+(-[a-zA-Z0-9.]+)?$') {
    throw "Version '$Version' is not semver. Expected: X.Y.Z or X.Y.Z-prerelease"
}

$resolvedRepoRoot = if ([string]::IsNullOrWhiteSpace($RepoRoot)) {
    (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
} else {
    (Resolve-Path -LiteralPath $RepoRoot).Path
}
$problems = New-Object System.Collections.Generic.List[string]

$requiredFiles = @(
    "README.md", "README.vi.md", "CHANGELOG.md", "LICENSE", ".gitattributes", ".gitignore",
    "build_pack.py", "install_skills.py", "Install-Skills.ps1", "Install-Skills.cmd",
    "antigravity-codex-routing.md"
)
foreach ($name in $requiredFiles) {
    if (-not (Test-Path -LiteralPath (Join-Path $resolvedRepoRoot $name) -PathType Leaf)) {
        Add-Problem $problems "Missing required repository file: $name"
    }
}

$changelogPath = Join-Path $resolvedRepoRoot "CHANGELOG.md"
if (Test-Path -LiteralPath $changelogPath) {
    $changelog = Get-Content -LiteralPath $changelogPath -Raw
    if ($changelog -notmatch "(?m)^##\s*\[$([regex]::Escape($Version))\]") {
        Add-Problem $problems "CHANGELOG.md is missing section for version '## [$Version]'"
    }
}

$skillNames = @(
    "antigravity-codex-orchestrator",
    "antigravity-codex-verifier",
    "antigravity-codex-memory",
    "antigravity-codex-desktop-test"
)
foreach ($skill in $skillNames) {
    $skillPath = Join-Path $resolvedRepoRoot "skills/$skill"
    if (-not (Test-Path -LiteralPath (Join-Path $skillPath "SKILL.md") -PathType Leaf)) {
        Add-Problem $problems "Missing SKILL.md for $skill"
    }
}

if (-not [string]::IsNullOrWhiteSpace($PackageZip)) {
    $zipFull = if ([System.IO.Path]::IsPathRooted($PackageZip)) { $PackageZip } else { Join-Path $resolvedRepoRoot $PackageZip }
    if (-not (Test-Path -LiteralPath $zipFull -PathType Leaf)) {
        Add-Problem $problems "Package ZIP not found at $zipFull"
    } else {
        Add-Type -AssemblyName System.IO.Compression
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [System.IO.Compression.ZipFile]::OpenRead($zipFull)
        try {
            $entries = @($zip.Entries | ForEach-Object { $_.FullName })
            $prefix = ($entries | Where-Object { $_ -match '^([^/]+)/README\.md$' } | Select-Object -First 1)
            if (-not $prefix) {
                Add-Problem $problems "Package ZIP does not contain a top-level package README"
            } else {
                $root = $prefix -replace '/README\.md$', '/'
                foreach ($required in @("README.md", "README.vi.md", "LICENSE", "install_skills.py", "Install-Skills.ps1", "Install-Skills.cmd", "SHA256SUMS.txt")) {
                    if (-not ($entries -contains ($root + $required))) {
                        Add-Problem $problems "Package ZIP is missing $required"
                    }
                }
                foreach ($skill in $skillNames) {
                    if (-not ($entries -contains ($root + "skills/$skill/SKILL.md"))) {
                        Add-Problem $problems "Package ZIP is missing skills/$skill/SKILL.md"
                    }
                }
            }
            foreach ($entry in $entries) {
                if ($entry.Contains("\\")) {
                    Add-Problem $problems "Package ZIP contains non-portable backslash entry: $entry"
                }
                if ($entry -match '(^|/)(tests|\.github|\.git|dist)(/|$)') {
                    Add-Problem $problems "Package ZIP contains repository-only entry: $entry"
                }
            }
        } finally {
            $zip.Dispose()
        }
    }
}

if ($problems.Count -gt 0) {
    Write-Output "Release readiness validation FAILED with $($problems.Count) problem(s):"
    foreach ($problem in $problems) { Write-Output "  - $problem" }
    exit 1
}

Write-Output "Release readiness validation PASSED for version $Version."
exit 0
