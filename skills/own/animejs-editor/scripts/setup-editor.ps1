<#
.SYNOPSIS
  给一个前端项目接入 Anime.js v5 可视化编辑器（@animatorkit/editor）。

.DESCRIPTION
  幂等：已装依赖会跳过，已有 editor.config.json 不覆盖。
  有 Vite 配置时按插件接法处理（-ApplyVite 才会改配置文件，否则只打印要贴的代码）；
  没有 Vite 配置时写 editor 脚本，走独立保存服务器。

.PARAMETER ProjectPath
  项目根目录，默认当前目录。

.PARAMETER Port
  独立保存服务器端口，默认 7348。Vite 项目忽略此参数。

.PARAMETER ApplyVite
  自动把 editor() 合并进现有 vite.config.*。不带此开关只打印片段。

.PARAMETER Start
  接入完成后直接启动开发服务器。

.EXAMPLE
  pwsh -File setup-editor.ps1 -ProjectPath 'D:\work\site' -ApplyVite -Start
#>
[CmdletBinding()]
param(
  [string]$ProjectPath = '.',
  [int]$Port = 7348,
  [switch]$ApplyVite,
  [switch]$Start
)

$ErrorActionPreference = 'Stop'

function Step($msg) { Write-Host "==> $msg" -ForegroundColor Cyan }
function Warn($msg) { Write-Host "[!] $msg" -ForegroundColor Yellow }
function Ok($msg) { Write-Host "[ok] $msg" -ForegroundColor Green }

$root = (Resolve-Path -LiteralPath $ProjectPath).Path
if (-not (Test-Path -LiteralPath (Join-Path $root 'package.json'))) {
  throw "不是 Node 项目：$root 下没有 package.json。先 npm init -y 或指到真正的项目根。"
}
Set-Location $root

Step "项目根 $root"
$node = (node -v); $npm = (npm -v)
Ok "node $node / npm $npm"
$majorNode = [int]($node.TrimStart('v').Split('.')[0])
if ($majorNode -lt 18) { Warn "Node $node 偏旧，Vite 5+ 建议 18/20 以上。" }

# 1. 依赖
$pkg = Get-Content -LiteralPath (Join-Path $root 'package.json') -Raw | ConvertFrom-Json
$deps = @{}
foreach ($sect in 'dependencies', 'devDependencies', 'peerDependencies') {
  if ($pkg.PSObject.Properties.Name -contains $sect) {
    $pkg.$sect.PSObject.Properties | ForEach-Object { $deps[$_.Name] = $_.Value }
  }
}

if ($deps.ContainsKey('animejs')) {
  if ($deps['animejs'] -notmatch '(\^|~)?5\.') { Warn "animejs 版本是 $($deps['animejs'])，编辑器要求 ^5.0.0，请升到 5.x。" }
  Ok "animejs 已在依赖里：$($deps['animejs'])"
} else {
  Step '安装 animejs@^5'
  npm install animejs@^5 2>&1 | Select-Object -Last 3
  Ok 'animejs 已安装'
}

if ($deps.ContainsKey('@animatorkit/editor')) {
  Ok "@animatorkit/editor 已存在：$($deps['@animatorkit/editor'])"
} else {
  Step '安装 @animatorkit/editor（devDependency）'
  npm install -D '@animatorkit/editor@latest' 2>&1 | Select-Object -Last 3
  Ok '编辑器已安装'
}

$editorVer = (Get-Content -LiteralPath (Join-Path $root 'node_modules/@animatorkit/editor/package.json') -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json).version
if ($editorVer) { Ok "@animatorkit/editor 实际版本 $editorVer" }

$kitInstalled = Test-Path -LiteralPath (Join-Path $root 'node_modules/@animatorkit/editor-kit/package.json')
if ($kitInstalled) { Ok '检测到 Editor Kit（stagger/onScroll/spring 可可视化调参）' }
else { Warn '未装 Editor Kit：stagger、onScroll、spring 等只能播放与保存，不能可视化调参。需要时 npx @animatorkit/editor kit' }

# 2. Vite 还是独立服务器
$viteConfig = Get-ChildItem -LiteralPath $root -File -ErrorAction SilentlyContinue |
  Where-Object { $_.Name -match '^vite\.config\.(js|mjs|cjs|ts|mts|cts)$' } |
  Select-Object -First 1

if ($viteConfig) {
  $cfgPath = $viteConfig.FullName
  $cfg = Get-Content -LiteralPath $cfgPath -Raw
  Step "检测到 Vite 配置：$($viteConfig.Name)"

  if ($cfg -match '@animatorkit/editor/vite') {
    Ok 'Vite 插件已经接入，无需改动。'
  } elseif ($ApplyVite) {
    $backup = "$cfgPath.bak-$(Get-Date -Format 'yyyyMMddHHmmss')"
    Copy-Item -LiteralPath $cfgPath -Destination $backup
    $patched = $cfg
    if ($patched -notmatch "import\s+editor\s+from\s+'@animatorkit/editor/vite'") {
      $patched = "import editor from '@animatorkit/editor/vite';`r`n" + $patched
    }
    if ($patched -match 'plugins:\s*\[') {
      $patched = [regex]::Replace($patched, 'plugins:\s*\[', 'plugins: [editor(), ', 1)
    } else {
      Warn "没找到 plugins: [ 数组，无法自动插入。已回滚，请手改（备份 $backup）。"
      Copy-Item -LiteralPath $backup -Destination $cfgPath -Force
      $patched = $null
    }
    if ($patched) {
      Set-Content -LiteralPath $cfgPath -Value $patched -Encoding utf8NoBOM
      Ok "已合并插件（备份：$(Split-Path $backup -Leaf)）。请核对 diff 后启动 dev。"
    }
  } else {
    Warn '未加 -ApplyVite，只打印要贴的代码：'
    Write-Host "  import editor from '@animatorkit/editor/vite';" -ForegroundColor Gray
    Write-Host '  export default defineConfig({ plugins: [editor()] }); // 合并进已有 plugins' -ForegroundColor Gray
  }
  $startCmd = 'npm run dev'
} else {
  Step '没有 Vite 配置，按独立保存服务器接入'
  npm pkg set "scripts.editor=animejs-editor" 2>&1 | Out-Null
  Ok "已写入 npm 脚本 editor（端口默认 7348，可用 npm run editor $Port 换端口）"
  Warn '还需在“仅开发用”的入口里、动画模块之前加一行：'
  Write-Host "  import '@animatorkit/editor';" -ForegroundColor Gray
  Warn '生产页面不要引这一行；用 docked 模式时在开发页 head 最前面加：'
  Write-Host "  <script src=`"http://localhost:$Port/__docked__/iframe.js`"></script>" -ForegroundColor Gray
  $startCmd = "npm run editor $Port"
}

# 3. editor.config.json
$cfgJson = Join-Path $root 'editor.config.json'
if (Test-Path -LiteralPath $cfgJson) {
  Ok 'editor.config.json 已存在，保持不动（只建议核对 scan.roots 是否收窄到源码目录）。'
} else {
  $body = @'
{
  "$schema": "./node_modules/@animatorkit/editor/editor.config.schema.json",
  "scan": {
    "roots": ["src"],
    "exclude": ["dist", "build", "assets", "node_modules"]
  }
}
'@
  Set-Content -LiteralPath $cfgJson -Value $body -Encoding utf8NoBOM
  Ok '已生成 editor.config.json（roots=src，按实际源码目录调整）'
}

Step "启动命令：$startCmd"
if ($Start) {
  Start-Process -FilePath 'powershell' -ArgumentList "-NoExit", "-Command", "Set-Location '$root'; $startCmd" | Out-Null
  Ok '已在新窗口启动，等编译完成后打开页面，编辑器会以浮层出现。'
} else {
  Write-Host "  在 $root 下执行：$startCmd" -ForegroundColor Gray
}

Write-Host ''
Write-Host '验收：打开真实页面 → 选一个带 id 的动画 → 暂停/擦洗/改值 → 保存 → 读源码 diff → 等构建 → 刷新。' -ForegroundColor DarkGray
Write-Host '规则细节：references/editable-code.md；排错：references/verify-troubleshooting.md' -ForegroundColor DarkGray