# Run from a source checkout with Python 3.13 x64 and the .NET 10 SDK.
param([string]$PythonExe)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
# Prefer the SDK unpacked into .build/dotnet-sdk, then fall back to PATH.
$candidates=@(Join-Path (Get-Location) '.build/dotnet-sdk/dotnet.exe')
$onPath=Get-Command dotnet.exe -ErrorAction SilentlyContinue
if ($onPath) {$candidates+=$onPath.Source}
$Dotnet=$candidates | Where-Object {(Test-Path -LiteralPath $_) -and (& $_ --list-sdks 2>$null) -match '^10\.'} | Select-Object -First 1
if (!$Dotnet) {throw '.NET 10 SDK not found: unpack it to .build/dotnet-sdk or add it to PATH'}
if (!$PythonExe) {
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        $PythonExe = py -3.13 -E -c "import sys; print(sys.executable)"
    } else {
        $PythonExe = (Get-Command python.exe).Source
    }
}
& $PythonExe -E -c "import sys, tkinter; assert sys.version_info[:2] == (3,13) and sys.maxsize > 2**32"
if ($LASTEXITCODE) {throw 'Python 3.13 x64 with Tk is required'}
& $PythonExe -E -m pip install -r requirements.txt --target vendor --no-compile --upgrade --no-deps
if ($LASTEXITCODE) {throw 'Python dependencies failed'}
$root = (Get-Location).Path
$target = Join-Path $root 'vendor\HeroesDecode\tools\net10.0\any'
$project = Join-Path $root 'src\native\Bridge.csproj'
foreach ($helper in 'Lobby','Chat') {
    $obj = Join-Path $root ".build\obj\$helper"
    & $Dotnet build $project --configuration Release -p:Helper=$helper "-p:BaseIntermediateOutputPath=$obj/" -p:UseAppHost=false -o $target
    if ($LASTEXITCODE) {throw "$helper build failed"}
}
$compiler=Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
$overlaySource = @((Join-Path $root 'src\native\Overlay.cs'), (Join-Path $root 'src\native\ScoreHud.cs'))
$overlayTarget = Join-Path $root 'vendor\Overlay.exe'
& $compiler /nologo /utf8output /codepage:65001 /target:winexe /optimize+ "/out:$overlayTarget" /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:System.Web.Extensions.dll @overlaySource
if ($LASTEXITCODE) {throw 'Overlay build failed'}
& $PythonExe -E -B -X utf8 tests/smoke.py
if ($LASTEXITCODE) {throw 'Smoke test failed'}
& $PythonExe -E -B -X utf8 -m unittest discover -s tests
if ($LASTEXITCODE) {throw 'Tests failed'}
