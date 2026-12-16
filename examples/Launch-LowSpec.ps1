param(
    [ValidateSet('Both','Memory','Mesh','Baseline')]
    [string]$Profile = 'Both'
)
$ErrorActionPreference = 'Stop'
$launcher = Join-Path $PSScriptRoot 'vodka-launcher.exe'
if (-not (Test-Path -LiteralPath $launcher -PathType Leaf)) {
    throw 'Extract the complete LowSpec package before launching.'
}
$names = @('LARP_LOWSPEC_4GB','LARP_LOWSPEC_MEMORY','LARP_LOWSPEC_MESH')
$old = @{}
foreach ($name in $names) { $old[$name] = [Environment]::GetEnvironmentVariable($name,'Process') }
try {
    $env:LARP_LOWSPEC_4GB = '0'
    $env:LARP_LOWSPEC_MEMORY = if ($Profile -in @('Both','Memory')) { '1' } else { '0' }
    $env:LARP_LOWSPEC_MESH = if ($Profile -in @('Both','Mesh')) { '1' } else { '0' }
    Write-Host "LowSpec experimental profile: $Profile (close any existing launcher first)"
    Start-Process -FilePath $launcher -WorkingDirectory $PSScriptRoot
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name,$old[$name],'Process') }
}
