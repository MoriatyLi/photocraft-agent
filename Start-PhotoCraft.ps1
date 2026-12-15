# Scope PhotoCraft to this Codex CLI session. No writes to user configuration.
param(
    [string]$Photo,
    [string]$Cli = 'D:\photocraft-cli.exe',
    [string]$Python,
    [switch]$Check
)
$ErrorActionPreference = 'Stop'
if (!$Python) {
    $Python = Join-Path $PSScriptRoot 'local\win312-pilot\Scripts\python.exe'
    if (!(Test-Path -LiteralPath $Python -PathType Leaf)) {
        $Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    }
}
function Get-PhotoCraftFile([string]$Path) {
    $item = Get-Item -LiteralPath $Path -ErrorAction Stop
    if ($item.PSProvider.Name -ne 'FileSystem' -or $item.PSIsContainer -or
        $item.FullName -match "['\x00-\x1f]") {
        throw "Use a normal file path without apostrophes or control characters."
    }
    return $item.FullName
}
$bin = Get-PhotoCraftFile $Python
$editor = Get-PhotoCraftFile (Join-Path $PSScriptRoot 'editor.py')
$engine = Get-PhotoCraftFile $Cli
$files = "'$editor','$engine'"
if ($Photo) {
    $source = Get-PhotoCraftFile $Photo
    if ([IO.Path]::GetExtension($source) -in '.cr3','.cr2','.arw','.dng','.nef') {
        & $bin -B -c 'import rawpy, numpy'
        if ($LASTEXITCODE) { throw 'Use -Python with the optional requirements-raw.txt environment.' }
    }
    $files += ",'$source'"
}
$setting = "mcp_servers.photocraft_agent={command='$bin',args=[$files],startup_timeout_sec=60,tool_timeout_sec=120}"
if ($Check) {
    & codex -c $setting mcp get photocraft_agent
} else {
    & codex -c $setting
}
if ($LASTEXITCODE) { throw "Codex exited with code $LASTEXITCODE" }
