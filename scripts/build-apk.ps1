<#
.SYNOPSIS
  PanelGo Android ilovasini (APK) Gradle'siz, Android SDK build-tools bilan yig'adi.
.DESCRIPTION
  Kerak: JDK (javac, keytool) va Android SDK (build-tools, platforms\android-XX).
  Natija: dist\PanelGo.apk
  Imzolash kaliti birinchi marta android\panelgo.keystore sifatida yaratiladi (git'ga tushmaydi).
  Keyingi yangilanishlar shu kalit bilan imzolanishi kerak, aks holda telefon ularni o'rnatmaydi.
#>
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$app = Join-Path $root 'android'
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { Join-Path $env:LOCALAPPDATA 'Android\Sdk' }
$bt = Get-ChildItem (Join-Path $sdk 'build-tools') -Directory | Sort-Object { [version]($_.Name -replace '[^0-9.]', '') } | Select-Object -Last 1
$platform = Get-ChildItem (Join-Path $sdk 'platforms') -Directory | Where-Object Name -match '^android-\d+$' | Sort-Object { [int]($_.Name -replace '\D', '') } | Select-Object -Last 1
$androidJar = Join-Path $platform.FullName 'android.jar'
# JDK: JAVA_HOME yoki Program Files ichidagi eng yangi jdk (Oracle'ning javapath yorlig'ida keytool yo'q)
$jdk = if ($env:JAVA_HOME -and (Test-Path "$env:JAVA_HOME\bin\keytool.exe")) { $env:JAVA_HOME } else {
  Get-ChildItem 'C:\Program Files\Java', 'C:\Program Files\Eclipse Adoptium', 'C:\Program Files\Microsoft', 'C:\Program Files\Android\Android Studio' -Directory -ErrorAction SilentlyContinue |
    ForEach-Object { if ($_.Name -eq 'Android Studio') { Join-Path $_.FullName 'jbr' } else { $_.FullName } } |
    Where-Object { Test-Path (Join-Path $_ 'bin\keytool.exe') } | Sort-Object | Select-Object -Last 1
}
if (-not $jdk) { throw 'JDK topilmadi (javac va keytool kerak)' }
$javac = Join-Path $jdk 'bin\javac.exe'
$keytool = Join-Path $jdk 'bin\keytool.exe'
"build-tools $($bt.Name), $($platform.Name)"

$out = Join-Path $root 'build\apk'
Remove-Item -Recurse -Force $out -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "$out\res", "$out\classes", "$out\dex" | Out-Null
$dist = Join-Path $root 'dist'
New-Item -ItemType Directory -Force $dist | Out-Null

# Windows PowerShell 5.1 tashqi dasturning stderr'idagi oddiy eslatmani ham xato deb hisoblaydi,
# shuning uchun natijani faqat chiqish kodi bo'yicha tekshiramiz.
function Invoke-Tool {
  param([string]$exe)
  $rest = $args
  $ErrorActionPreference = 'Continue'
  & $exe @rest 2>&1 | ForEach-Object { "$_" } | Where-Object { $_ -and $_ -notmatch '^Note: |deprecat|recompile with -Xlint' }
  if ($LASTEXITCODE) { throw "$exe xato bilan tugadi ($LASTEXITCODE)" }
}

# 1) resurslar
Invoke-Tool "$($bt.FullName)\aapt2.exe" compile --dir (Join-Path $app 'res') -o "$out\res.zip"
Invoke-Tool "$($bt.FullName)\aapt2.exe" link -o "$out\unsigned.apk" -I $androidJar --manifest (Join-Path $app 'AndroidManifest.xml') `
  --min-sdk-version 24 --target-sdk-version 34 "$out\res.zip"

# 2) Java -> class -> dex
$sources = Get-ChildItem (Join-Path $app 'src') -Recurse -Filter *.java | ForEach-Object FullName
Invoke-Tool $javac -nowarn -encoding UTF-8 --release 11 -classpath $androidJar -d "$out\classes" @sources
$classes = Get-ChildItem "$out\classes" -Recurse -Filter *.class | ForEach-Object FullName
Invoke-Tool "$($bt.FullName)\d8.bat" --release --min-api 24 --lib $androidJar --output "$out\dex" @classes

# 3) dex'ni APK ichiga qo'shish
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::Open("$out\unsigned.apk", 'Update')
[System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, "$out\dex\classes.dex", 'classes.dex') | Out-Null
$zip.Dispose()

# 4) tekislash va imzolash
Invoke-Tool "$($bt.FullName)\zipalign.exe" -f -p 4 "$out\unsigned.apk" "$out\aligned.apk"
$ks = Join-Path $app 'panelgo.keystore'
$ksPassFile = Join-Path $app 'keystore.pass'
if (-not (Test-Path $ks)) {
  $pass = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 24 | ForEach-Object { [char]$_ })
  Set-Content $ksPassFile $pass -NoNewline -Encoding ascii
  Invoke-Tool $keytool -genkeypair -keystore $ks -storepass $pass -keypass $pass -alias panelgo -keyalg RSA -keysize 2048 `
    -validity 10000 -dname 'CN=PanelGo' | Out-Null
  'Yangi imzolash kaliti yaratildi: android\panelgo.keystore (uni saqlab qo''ying)'
}
$pass = Get-Content $ksPassFile -Raw
Invoke-Tool "$($bt.FullName)\apksigner.bat" sign --ks $ks --ks-pass "pass:$pass" --out (Join-Path $dist 'PanelGo.apk') "$out\aligned.apk"
Invoke-Tool "$($bt.FullName)\apksigner.bat" verify (Join-Path $dist 'PanelGo.apk')
$size = [math]::Round((Get-Item (Join-Path $dist 'PanelGo.apk')).Length / 1KB)
"Tayyor: dist\PanelGo.apk ($size KB)"
