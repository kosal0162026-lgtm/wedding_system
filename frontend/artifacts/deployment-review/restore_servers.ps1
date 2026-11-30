$ErrorActionPreference = 'Stop'
$frontendRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$previewRoot = Join-Path $PSScriptRoot 'production-preview'
$previewBuild = Join-Path $previewRoot '.next'
New-Item -ItemType Directory -Force $previewBuild | Out-Null

# Keep production output separate from the development server's .next writes.
Get-ChildItem -LiteralPath (Join-Path $frontendRoot '.next') -Force |
    Where-Object { $_.Name -ne 'cache' } |
    ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $previewBuild -Recurse -Force }
Copy-Item -LiteralPath (Join-Path $frontendRoot 'next.config.mjs') -Destination $previewRoot -Force
Copy-Item -LiteralPath (Join-Path $frontendRoot 'package.json') -Destination $previewRoot -Force
if (-not (Test-Path -LiteralPath (Join-Path $previewRoot 'public'))) {
    New-Item -ItemType Junction -Path (Join-Path $previewRoot 'public') -Target (Join-Path $frontendRoot 'public') | Out-Null
}
$node = (Get-Command node.exe).Source
$next = Join-Path $frontendRoot 'node_modules\next\dist\bin\next'
$production = Start-Process -FilePath $node -ArgumentList @($next, 'start', $previewRoot, '--hostname', '127.0.0.1', '--port', '3100') -WorkingDirectory $previewRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $PSScriptRoot 'production.log') -RedirectStandardError (Join-Path $PSScriptRoot 'production-error.log') -PassThru
$development = Start-Process -FilePath $node -ArgumentList @($next, 'dev') -WorkingDirectory $frontendRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $PSScriptRoot 'development.log') -RedirectStandardError (Join-Path $PSScriptRoot 'development-error.log') -PassThru
Write-Output "Production preview PID: $($production.Id); development server PID: $($development.Id)"
