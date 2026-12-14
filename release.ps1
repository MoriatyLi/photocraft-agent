param(
    [string]$Python = "py",
    [string]$Cli = "D:\photocraft-cli.exe",
    [string]$Wheels,
    [switch]$Uninstall
)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$local = Join-Path $root "local"
$target = Join-Path $local "win312-pilot"
$marker = Join-Path $target "photocraft-runtime.txt"
$identity = "photocraft-agent-win312-v1"
foreach ($item in @($local,$target,$marker)) {
    if (Test-Path -LiteralPath $item) {
        if ((Get-Item -Force -LiteralPath $item).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Linked release path."
        }
    }
}
if ($Uninstall) {
    if (!(Test-Path -LiteralPath $marker -PathType Leaf) -or
        (Get-Content -Raw -LiteralPath $marker).Trim() -ne $identity) { throw "No owned runtime." }
    $actual = (Resolve-Path -LiteralPath $target).Path
    if ($actual -ne (Join-Path $root "local\win312-pilot")) { throw "Unexpected runtime path." }
    $links = Get-ChildItem -Force -LiteralPath $actual -Recurse -Attributes ReparsePoint
    if ($links) { throw "Refusing to remove a linked runtime." }
    Remove-Item -LiteralPath $actual -Recurse -Force
    return
}
if (Test-Path -LiteralPath $target) { throw "Use an empty runtime path. Existing runtime left intact." }
$Cli = (Resolve-Path -LiteralPath $Cli).Path
if ((Get-FileHash -LiteralPath $Cli -Algorithm SHA256).Hash -ne "109A13782578B03F56D7F3180B3729D9555ECE5E936BAEB5672EC2DCB28FBF51") {
    throw "Expected the audited Windows binary."
}
& node -e "if(Number(process.versions.node.split('.')[0])<24 || !require('node:zlib').zstdDecompressSync)process.exit(1)"
if ($LASTEXITCODE) { throw "Node 24+ with zstd required." }
$opts = @()
if ($Python -eq "py") { $opts = @("-3.12") }
& $Python @opts -I -c "import sys,struct;sys.exit(0 if sys.version_info[:2]==(3,12) and struct.calcsize('P')==8 else 1)"
if ($LASTEXITCODE) { throw "Expected x64 CPython 3.12." }
New-Item -ItemType Directory -Path $target | Out-Null
Set-Content -LiteralPath $marker -Value $identity -Encoding ascii
& $Python @opts -I -m venv $target
if ($LASTEXITCODE) { throw "venv creation failed." }
$bin = Join-Path $target "Scripts\python.exe"
$offline = @()
if ($Wheels) { $offline = @("--no-index","--find-links",(Resolve-Path -LiteralPath $Wheels).Path) }
& $bin -I -m pip install --disable-pip-version-check --only-binary=:all: --require-hashes @offline -r (Join-Path $root "windows312.lock")
if ($LASTEXITCODE) { throw "Dependency verification failed." }
$env:PHOTOCRAFT_CLI = $Cli
Push-Location $root
try {
    & $bin -B -E -s -m unittest test_transport test_extension test_inventory test_workspace -v
    if ($LASTEXITCODE) { throw "Native smoke tests failed." }
} finally {
    Pop-Location
}
$probe = Join-Path $root "desktop_check.py"
$config = @{mcpServers=@{photocraft_probe=@{command=$bin;args=@($probe,$Cli,"probe")}}}
$json = ConvertTo-Json -InputObject $config -Depth 6
[IO.File]::WriteAllText((Join-Path $target "probe.json"),$json,[Text.UTF8Encoding]::new($false))
$toml = "[mcp_servers.photocraft_probe]" + [Environment]::NewLine + "command = " + (ConvertTo-Json -InputObject $bin -Compress) + [Environment]::NewLine + "args = " + (ConvertTo-Json -InputObject @($probe,$Cli,"probe") -Compress)
[IO.File]::WriteAllText((Join-Path $target "probe.toml"),$toml,[Text.UTF8Encoding]::new($false))
Write-Output "Probe configs only. No existing client settings have been changed. Runtime: $target"
