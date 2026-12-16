<#
.SYNOPSIS
    Start the OrderDesk demo locally with one command.

.DESCRIPTION
    Wraps `python -m scripts.demo` so the demo can be started from PowerShell on
    Windows. Use `uv run` when the `uv` tool is available.

.EXAMPLE
    .\scripts\demo_up.ps1
    .\scripts\demo_up.ps1 -Bridge
    .\scripts\demo_up.ps1 -Down
#>
[CmdletBinding()]
param(
    [switch]$Bridge,
    [switch]$Down,
    [switch]$Status,
    [switch]$NoFrontend,
    [int]$ApiPort = 8000,
    [int]$FrontendPort = 3000
)

$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')

if ($Down) {
    $command = 'down'
}
elseif ($Status) {
    $command = 'status'
}
else {
    $command = 'up'
}

$arguments = @('-m', 'scripts.demo', $command, '--api-port', $ApiPort, '--frontend-port', $FrontendPort)
if ($Bridge) { $arguments += '--bridge' }
if ($NoFrontend) { $arguments += '--no-frontend' }

if (Get-Command uv -ErrorAction SilentlyContinue) {
    & uv run python @arguments
    exit $LASTEXITCODE
}

& python @arguments
exit $LASTEXITCODE
