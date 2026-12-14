param([string]$Python = 'py', [string]$Cli = 'D:\photocraft-cli.exe')
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if (-not (Test-Path -LiteralPath $Cli -PathType Leaf)) { throw 'Set -Cli to PhotoCraft CLI 0.10.0.' }
$version = & $Cli --version
if ($LASTEXITCODE -ne 0 -or "$version" -notmatch '^photocraft-cli 0\.10\.0 \(8407d9ccb,') {
    throw "Expected PhotoCraft CLI 0.10.0 build 8407d9ccb."
}
$venv = Join-Path $root '.venv'
if ($Python -eq 'py') { & py -3 -m venv $venv }
else { & $Python -m venv $venv }
if ($LASTEXITCODE -ne 0) { throw 'Could not create local Python virtual environment.' }
$bin = Join-Path $venv 'Scripts/python.exe'
& $bin -m pip install -r (Join-Path $root 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency setup failed.' }
Write-Output $version
Write-Output "Use this Python executable for MCP examples: $bin"
