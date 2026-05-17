param(
  [string]$Blender = "",
  [string]$AssetRoot = "outputs/generated_game_assets",
  [string]$Panorama = "outputs/generated_game_assets/images/panorama/field_panorama.png",
  [string]$GroundTexture = "outputs/generated_game_assets/images/textures/solarpunk_ground_texture.png",
  [string]$GroundNormal = "outputs/generated_game_assets/images/textures/solarpunk_ground_normal.png",
  [string]$Output = "outputs/generated_game_assets/workfiles/solarpunk_town_360.blend",
  [switch]$RenderPanorama,
  [string]$RenderOutput = "outputs/generated_game_assets/renders/solarpunk_town_360.png"
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$candidates = @()
if ($Blender) {
  $candidates += $Blender
}
$cmd = Get-Command blender -ErrorAction SilentlyContinue
if ($cmd) {
  $candidates += $cmd.Source
}
$knownPaths = @(
  "$env:ProgramFiles\Blender Foundation\Blender 5.1\blender.exe",
  "$env:ProgramFiles\Blender Foundation\Blender 5.1.1\blender.exe",
  "$env:LOCALAPPDATA\Microsoft\WindowsApps\blender-launcher.exe"
)
$candidates += $knownPaths | Where-Object { Test-Path $_ }

$resolvedBlender = $candidates | Select-Object -First 1
if (-not $resolvedBlender) {
  throw "Blender executable was not found. Pass -Blender with the full path to Blender 5.1.1 blender.exe."
}

$scriptPath = Join-Path $repoRoot "scripts\generate_solarpunk_town_world.py"
$assetRootPath = [System.IO.Path]::GetFullPath($AssetRoot)
$panoramaPath = [System.IO.Path]::GetFullPath($Panorama)
$groundTexturePath = [System.IO.Path]::GetFullPath($GroundTexture)
$groundNormalPath = [System.IO.Path]::GetFullPath($GroundNormal)
$outputPath = [System.IO.Path]::GetFullPath($Output)
$scriptArgs = @(
  "--asset-root", $assetRootPath,
  "--panorama", $panoramaPath,
  "--ground-texture", $groundTexturePath,
  "--ground-normal", $groundNormalPath,
  "--output", $outputPath
)
if ($RenderPanorama) {
  $renderOutputPath = [System.IO.Path]::GetFullPath($RenderOutput)
  $scriptArgs += @("--render-panorama-output", $renderOutputPath)
}

if ([System.IO.Path]::GetFileName($resolvedBlender) -ieq "blender-launcher.exe") {
  $pythonArgList = ($scriptArgs | ForEach-Object { "r'$($_ -replace "'", "\\'")'" }) -join ","
  $expr = "import sys; sys.argv=['generate_solarpunk_town_world.py',$pythonArgList]; exec(open(r'$scriptPath', encoding='utf-8').read())"
  & $resolvedBlender --background --python-expr "$expr"
} else {
  & $resolvedBlender --background --python $scriptPath -- @scriptArgs
}

if (-not (Test-Path $Output)) {
  throw "Blender finished without creating $Output. If this used blender-launcher.exe, pass the full path to Blender 5.1.1 blender.exe instead."
}
