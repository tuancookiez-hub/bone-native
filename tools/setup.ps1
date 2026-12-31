# Bone Native on a new Windows computer, in PowerShell:
#
#   irm https://raw.githubusercontent.com/tuancookiez-hub/bone-native/main/tools/setup.ps1 | iex
#
# Fetches a Python and Bone Native into one folder, and then calls `bone setup`, which says what else is missing and asks. Nothing is installed: the folder
# %LOCALAPPDATA%\BoneNative can be deleted, and all is gone but one entry of your PATH, which `bone setup --off-path` takes away before.
# It needs no administrator. With options:
#
#   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/tuancookiez-hub/bone-native/main/tools/setup.ps1))) -Yes -Android
param([string]$To = "$env:LOCALAPPDATA\BoneNative", [switch]$Yes, [switch]$NoPath, [switch]$Android, [string]$Version = "", [string]$From = "")

function Get-BoneNative {
    $ErrorActionPreference = "Stop"
    # Its bar makes a download many times slower in the PowerShell that comes with Windows.
    $ProgressPreference = "SilentlyContinue"
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    # Of the machine and not of this program, which may be a 32 bit one.
    if ((Get-CimInstance Win32_Processor | Select-Object -First 1).Architecture -ne 9) { throw "Blood has no version for this processor yet: it needs Windows on x64." }
    $to = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($To)
    if ((Test-Path $to) -and (Get-ChildItem $to -Force | Select-Object -First 1) -and -not (Test-Path "$to\bone-setup.json") -and -not (Test-Path "$to\python-*")) { throw "$to has other things in it. Name an empty folder with -To." }
    $new = "$to\new"
    if (Test-Path $new) { Remove-Item $new -Recurse -Force }
    New-Item $new -ItemType Directory -Force | Out-Null

    function Get-Checked($url, $file, $sum) {
        Invoke-WebRequest $url -OutFile $file -UseBasicParsing
        $is = (Get-FileHash $file -Algorithm SHA256).Hash
        if ($is -ne $sum) { Remove-Item $file; throw "$url is not the file it should be: its SHA-256 is $is, not $sum. Nothing of it was used." }
    }

    # The same file as in tools/setup.json.
    $python = "$to\python-3.14.11"
    if (-not (Test-Path "$python\python.exe")) {
        Write-Host "Python, for the tools of Bone Native: 24 MB"
        Get-Checked "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.14.11%2B20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz" "$new\python.tar.gz" "2f672c11688b2da2978d8cdad544ae6b8260e015a913f0890b57855da0d7a69d"
        # The tar of Windows itself, and not one of Git that may stand before it on the PATH.
        & "$env:SystemRoot\System32\tar.exe" -xzf "$new\python.tar.gz" -C $new
        if ($LASTEXITCODE) { throw "Python could not be unpacked." }
        Move-Item "$new\python" $python
    }

    $bone = "$to\bone-native"
    if (Test-Path "$bone\tools\bone.py") {
        Write-Host "Bone Native is there already and stays as it is."
    } else {
        if ($From) {
            # A package on this computer, as tools/pack.sh makes it.
            Copy-Item $From "$new\bone.zip"
        } else {
            $site = "https://github.com/tuancookiez-hub/bone-native/releases"
            if (-not $Version) {
                $Version = (Invoke-RestMethod "https://api.github.com/repos/tuancookiez-hub/bone-native/releases/latest" -UseBasicParsing).tag_name.TrimStart("v")
            }
            Write-Host "Bone Native $Version"
            $sums = Invoke-WebRequest "$site/download/v$Version/bone-native-$Version.zip.sha256" -UseBasicParsing
            # Windows PowerShell gives bytes for this file, the newer one a text.
            $sums = if ($sums.Content -is [byte[]]) { [Text.Encoding]::ASCII.GetString($sums.Content) } else { [string]$sums.Content }
            Get-Checked "$site/download/v$Version/bone-native-$Version.zip" "$new\bone.zip" $sums.Trim().Split(" ")[0]
        }
        & "$env:SystemRoot\System32\tar.exe" -xf "$new\bone.zip" -C $new
        if ($LASTEXITCODE) { throw "Bone Native could not be unpacked." }
        $folder = Get-ChildItem $new -Directory -Filter "bone-native-*" | Select-Object -First 1
        if (-not (Test-Path "$($folder.FullName)\tools\setup.py")) { throw "This version of Bone Native has no 'bone setup' yet. Take a later one." }
        Move-Item $folder.FullName $bone
    }
    Remove-Item $new -Recurse -Force

    $words = @("--to", $to)
    if ($Yes) { $words += "--yes" }
    if ($NoPath) { $words += "--no-path" }
    if ($Android) { $words += "--android" }
    & "$python\python.exe" "$bone\tools\bone.py" setup @words
    if ($LASTEXITCODE -eq 0) { Write-Host "`nReady. In a new terminal: bone new my-app --browser" }
}
Get-BoneNative
