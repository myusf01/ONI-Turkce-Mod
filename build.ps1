$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host '1) strings.po kontrol ediliyor...'
$po = Join-Path $root 'mod-lang\strings.po'
if (-not (Test-Path $po)) {
    python (Join-Path $root 'src\make_po.py')
} else {
    Write-Host '   Mevcut ceviriler korunuyor.'
}

Write-Host '2) Font DLL derleniyor...'
dotnet build (Join-Path $root 'src\OniTurkceFont.csproj') -c Release --nologo /clp:ErrorsOnly

Write-Host '3) Oyun stili Turkce font, orijinal atlas ve ekran fontu yamalari uretiliyor...'
python (Join-Path $root 'src\make_custom_font.py')
python (Join-Path $root 'src\extract_atlas.py')
python -X utf8 (Join-Path $root 'src\make_display_patches.py')

Write-Host '4) Font modu hazirlaniyor...'
$font = Join-Path $root 'mod-font'
New-Item -ItemType Directory -Force -Path $font | Out-Null
Copy-Item (Join-Path $root 'src\LiberationSansAtlas.bin') (Join-Path $font 'LiberationSansAtlas.bin') -Force
Copy-Item (Join-Path $root 'src\font_mod_info.yaml') (Join-Path $font 'mod_info.yaml') -Force
Copy-Item (Join-Path $root 'src\font_mod.yaml') (Join-Path $font 'mod.yaml') -Force

Write-Host '5) Dil modu hazirlaniyor...'
$lang = Join-Path $root 'mod-lang'
New-Item -ItemType Directory -Force -Path $lang | Out-Null
Copy-Item (Join-Path $root 'src\lang_mod_info.yaml') (Join-Path $lang 'mod_info.yaml') -Force
Copy-Item (Join-Path $root 'src\lang_mod.yaml') (Join-Path $lang 'mod.yaml') -Force

Write-Host '6) Iki mod oyun klasorune kuruluyor...'
$base = Join-Path $env:USERPROFILE 'Documents\Klei\OxygenNotIncluded\mods\local'
$fontDest = Join-Path $base 'ONI-Turkce-Orijinal-Font'
$langDest = Join-Path $base 'ONI-Turkce-Dil'
New-Item -ItemType Directory -Force -Path $fontDest | Out-Null
New-Item -ItemType Directory -Force -Path $langDest | Out-Null
foreach ($name in @('OniTurkceFont.dll','LiberationSans-Regular-TR.ttf','LiberationSansAtlas.bin','mod_info.yaml','mod.yaml')) {
    Copy-Item (Join-Path $font $name) (Join-Path $fontDest $name) -Force
}
$patchSrc = Join-Path $font 'patches'
$patchDst = Join-Path $fontDest 'patches'
if (Test-Path $patchSrc) {
    New-Item -ItemType Directory -Force -Path $patchDst | Out-Null
    Get-ChildItem $patchSrc -File | Copy-Item -Destination $patchDst -Force
}
foreach ($name in @('strings.po','mod_info.yaml','mod.yaml')) {
    Copy-Item (Join-Path $lang $name) (Join-Path $langDest $name) -Force
}

Write-Host 'Bitti.'
Write-Host "Font modu : $fontDest"
Write-Host "Dil modu  : $langDest"
