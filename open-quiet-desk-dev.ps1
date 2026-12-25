# Launch Quiet Desk from source for local use.
# If the source-mode backend and Vite server are already healthy, just open the page.
# Otherwise start the repository's start-dev.ps1 in a hidden window, then open the page.

$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$devUrl = 'http://127.0.0.1:5173/'
$healthUrl = 'http://127.0.0.1:8765/api/health'
$sourceDataDir = Join-Path $projectRoot 'backend\data'

function Test-QuietDeskSource {
    try {
        $page = Invoke-WebRequest -Uri $devUrl -UseBasicParsing -TimeoutSec 1
        $health = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 1
        return (
            $page.StatusCode -eq 200 -and
            $health.status -eq 'ok' -and
            [System.IO.Path]::GetFullPath($health.data_dir) -eq [System.IO.Path]::GetFullPath($sourceDataDir)
        )
    }
    catch {
        return $false
    }
}

if (-not (Test-QuietDeskSource)) {
    $pwsh = (Get-Command pwsh.exe -ErrorAction Stop).Source
    $devScript = Join-Path $projectRoot 'start-dev.ps1'
    if (-not (Test-Path -LiteralPath $devScript -PathType Leaf)) {
        throw "缺少源码启动脚本：$devScript"
    }
    Start-Process `
        -FilePath $pwsh `
        -ArgumentList @('-NoLogo', '-NoProfile', '-WindowStyle', 'Hidden', '-File', ('"' + $devScript + '"')) `
        -WorkingDirectory $projectRoot `
        -WindowStyle Hidden

    for ($i = 0; $i -lt 100; $i++) {
        if (Test-QuietDeskSource) { break }
        Start-Sleep -Milliseconds 500
    }
}

if (Test-QuietDeskSource) {
    Start-Process -FilePath $devUrl
}
else {
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show(
        '源码开发服务未能就绪。请确认端口 8765 与 5173 空闲，然后在项目目录运行 .\start-dev.ps1 查看输出。',
        '英语刷题机 · Quiet Desk 源码模式',
        'OK',
        'Warning'
    ) | Out-Null
}
