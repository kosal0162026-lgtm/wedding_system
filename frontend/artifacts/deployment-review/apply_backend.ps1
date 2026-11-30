$ErrorActionPreference = 'Stop'
$targetRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\..\backend')).Path
$sourceRoot = Join-Path $PSScriptRoot 'backend'
$backupRoot = Join-Path $PSScriptRoot 'before-backend-fixes'
$entries = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'backend-changes.json') -Raw | ConvertFrom-Json

# Verify the entire change set before touching any backend file.
foreach ($entry in $entries) {
    $target = [IO.Path]::GetFullPath((Join-Path $targetRoot $entry.Path))
    if (-not $target.StartsWith($targetRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Target is outside the backend: $target"
    }
    $source = Join-Path $sourceRoot $entry.Path
    if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -ne $entry.AfterHash) {
        throw "Staged file changed after validation: $($entry.Path)"
    }
    if ($entry.BeforeHash) {
        if (-not (Test-Path -LiteralPath $target) -or (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $entry.BeforeHash) {
            throw "Backend file changed since review: $($entry.Path)"
        }
    } elseif (Test-Path -LiteralPath $target) {
        throw "A file already exists where a new file was planned: $($entry.Path)"
    }
}

foreach ($entry in $entries) {
    $target = Join-Path $targetRoot $entry.Path
    if ($entry.BeforeHash) {
        $backup = Join-Path $backupRoot $entry.Path
        New-Item -ItemType Directory -Force (Split-Path -Parent $backup) | Out-Null
        Copy-Item -LiteralPath $target -Destination $backup
    }
    Copy-Item -LiteralPath (Join-Path $sourceRoot $entry.Path) -Destination $target -Force
    if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $entry.AfterHash) {
        throw "Copy verification failed: $($entry.Path)"
    }
    Write-Output "Applied $($entry.Path)"
}
