#requires -version 5.1
<#
.SYNOPSIS
  Markdown 转 Word(.docx) / PDF，本地离线，中文论文样式。

.DESCRIPTION
  1) pandoc:   .md -> .docx（套用 styles\ 下的中文样式模板）
  2) python:   表格改五号 + 三线表（有 python-docx 才做）
  3) LibreOffice: .docx -> .pdf（保证两份文件排版一致）

.EXAMPLE
  .\md2office.ps1 开题报告.md
  生成 开题报告.docx 和 开题报告.pdf（与 md 同目录）

.EXAMPLE
  .\md2office.ps1 论文.md -To pdf -ChapterBreak -Toc -OutDir D:\out
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true, Position = 0, ValueFromRemainingArguments = $true)]
    [string[]]$InputPath,

    [ValidateSet('docx', 'pdf', 'both')]
    [string]$To = 'both',

    [string]$OutDir,

    [switch]$Toc,
    [int]$TocDepth = 3,

    # 一级标题另起一页（论文用；报告类文档不要开）
    [switch]$ChapterBreak,

    # To=pdf 时也保留中间生成的 docx
    [switch]$KeepDocx,

    # 表格保持网格线（默认改成论文常用的三线表）
    [switch]$GridTables,

    # 不做表格后处理（没装 python-docx 时用这个跳过）
    [switch]$NoTableFix,

    [switch]$Quiet
)

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
try { $OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

$script:Root = $PSScriptRoot
$script:Workspace = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$script:Node = $null
$script:KitLib = $null
$script:KitBridge = Join-Path $PSScriptRoot 'docx2pdf.mjs'
$script:TableFix = Join-Path $PSScriptRoot 'fix_tables.py'
$script:Python = $null
$script:Soffice = $null
$script:Fails = @()

function Write-Info {
    param([string]$Message, [ConsoleColor]$Color = [ConsoleColor]::Gray)
    if (-not $Quiet) { Write-Host $Message -ForegroundColor $Color }
}

# 跑外部程序：临时放开 ErrorActionPreference。PS 5.1 在 2>&1 时会把程序的 stderr
# 当成致命错误，pandoc 打个 Deprecated 警告就会中断整批转换。
function Invoke-Tool {
    param(
        [Parameter(Mandatory = $true)][string]$Exe,
        [string[]]$Arguments = @()
    )
    $saved = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $lines = @(& $Exe @Arguments 2>&1)
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $saved
    }
    return [pscustomobject]@{ Lines = $lines; Code = $code }
}

function Show-ToolOutput {
    param($Result)
    if ($Quiet) { return }
    foreach ($line in $Result.Lines) {
        $text = "$line"
        if ($text.Trim()) { Write-Host ("      " + $text) -ForegroundColor DarkGray }
    }
}

function Find-Pandoc {
    # 按版本号挑最新的（字符串排序会把 3.9 排在 3.13 前面）
    $best = $null
    $bestVer = $null
    foreach ($dir in Get-ChildItem (Join-Path $script:Root 'bin') -Directory -Filter 'pandoc-*' -ErrorAction SilentlyContinue) {
        $exe = Join-Path $dir.FullName 'pandoc.exe'
        if (-not (Test-Path $exe)) { continue }
        $ver = [version]'0.0'
        if ($dir.Name -match 'pandoc-(\d+(\.\d+)*)') {
            try { $ver = [version]$Matches[1] } catch { }
        }
        if (-not $bestVer -or $ver -gt $bestVer) { $best = $exe; $bestVer = $ver }
    }
    if ($best) { return $best }

    $cmd = Get-Command pandoc -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return $null
}

function Find-Node {
    if ($env:MD2OFFICE_NODE -and (Test-Path $env:MD2OFFICE_NODE)) { return $env:MD2OFFICE_NODE }
    $cmd = Get-Command node -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $dshNode = Join-Path $env:LOCALAPPDATA 'Programs\DeepSeek Harness\resources\runtime\primary-runtime\dependencies\node\bin\node.exe'
    if (Test-Path $dshNode) { return $dshNode }
    return $null
}

function Find-LibreOfficeKit {
    if ($env:MD2OFFICE_LO_KIT -and (Test-Path $env:MD2OFFICE_LO_KIT)) { return $env:MD2OFFICE_LO_KIT }
    $rel = 'resources\app.asar.unpacked\dsh\node_modules\@deepseek-ai\libreoffice-kit\lib\index.js'
    $candidates = @(
        (Join-Path $script:Root 'libreoffice-kit\lib\index.js')
    )
    $programs = Join-Path $env:LOCALAPPDATA 'Programs'
    if (Test-Path $programs) {
        $candidates += Get-ChildItem $programs -Directory -ErrorAction SilentlyContinue |
            ForEach-Object { Join-Path $_.FullName $rel }
    }
    foreach ($c in $candidates) { if (Test-Path $c) { return $c } }
    return $null
}

function Find-Python {
    # 表格后处理要 python-docx；找不到就返回 $null，主流程照常跑
    if ($env:MD2OFFICE_PYTHON -and (Test-Path $env:MD2OFFICE_PYTHON)) { return $env:MD2OFFICE_PYTHON }
    foreach ($name in @('python', 'python3', 'py')) {
        $cmd = Get-Command $name -ErrorAction SilentlyContinue
        if (-not $cmd) { continue }
        $probe = Invoke-Tool -Exe $cmd.Source -Arguments @('-c', 'import docx')
        if ($probe.Code -eq 0) { return $cmd.Source }
    }
    return $null
}

function Find-Soffice {
    $candidates = @(
        'C:\Program Files\LibreOffice\program\soffice.exe',
        'C:\Program Files (x86)\LibreOffice\program\soffice.exe'
    )
    foreach ($c in $candidates) { if (Test-Path $c) { return $c } }
    $cmd = Get-Command soffice -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return $null
}

function Get-ReferenceDoc {
    param([bool]$ChapterBreak)
    $name = if ($ChapterBreak) { 'thesis-a4-chapters.docx' } else { 'thesis-a4.docx' }
    $path = Join-Path $script:Root ('styles\' + $name)
    if (-not (Test-Path $path)) {
        $fallback = Join-Path $script:Root 'styles\thesis-a4.docx'
        if (Test-Path $fallback) { return $fallback }
        return $null
    }
    return $path
}

function Convert-DocxToPdf {
    param([string]$DocxPath, [string]$PdfPath)

    # LibreOffice Kit 遇到同名输出会报 EEXIST，先删掉旧的
    if (Test-Path $PdfPath) { Remove-Item -Force $PdfPath -ErrorAction SilentlyContinue }

    if ($script:KitLib -and $script:Node -and (Test-Path $script:KitBridge)) {
        $r = Invoke-Tool -Exe $script:Node -Arguments @($script:KitBridge, $script:KitLib, $DocxPath, $PdfPath)
        Show-ToolOutput $r
        if ($r.Code -ne 0) { throw "LibreOffice Kit 转换失败 (exit $($r.Code))" }
        return
    }

    if ($script:Soffice) {
        $outDir = Split-Path -Parent $PdfPath
        $r = Invoke-Tool -Exe $script:Soffice -Arguments @('--headless', '--norestore', '--convert-to', 'pdf', '--outdir', $outDir, $DocxPath)
        Show-ToolOutput $r
        $produced = Join-Path $outDir ([IO.Path]::GetFileNameWithoutExtension($DocxPath) + '.pdf')
        if (-not (Test-Path $produced)) { throw "soffice 转换失败: $DocxPath" }
        if ($produced -ne $PdfPath) { Move-Item -Force $produced $PdfPath }
        return
    }

    throw "找不到 PDF 引擎：既没有 LibreOffice Kit，也没有系统 LibreOffice"
}

function Assert-Pdf {
    param([string]$Path)
    $bytes = [System.IO.File]::ReadAllBytes($Path)
    if ($bytes.Length -lt 5) { throw "PDF 是空文件: $Path" }
    $head = [System.Text.Encoding]::ASCII.GetString($bytes, 0, 5)
    if ($head -ne '%PDF-') { throw "输出不是合法 PDF: $Path" }
}

function Format-Size {
    param([string]$Path)
    $len = (Get-Item $Path).Length
    if ($len -ge 1048576) { return ('{0:N1} MB' -f ($len / 1MB)) }
    return ('{0:N1} KB' -f ($len / 1KB))
}

# ---------- 环境检查 ----------
$pandoc = Find-Pandoc
if (-not $pandoc) {
    throw "找不到 pandoc。请把 pandoc 放到 $script:Root\bin\pandoc-*\pandoc.exe，或装好 pandoc 并加入 PATH。"
}

$verResult = Invoke-Tool -Exe $pandoc -Arguments @('--version')
$pandocVersionLine = "$(@($verResult.Lines)[0])"
$pandocVersion = '0.0'
if ($pandocVersionLine -match '(\d+)\.(\d+)') { $pandocVersion = "$($Matches[1]).$($Matches[2])" }
$verParts = $pandocVersion.Split('.')
$isNewPandoc = ([int]$verParts[0] -gt 3) -or ([int]$verParts[0] -eq 3 -and [int]$verParts[1] -ge 9)

if ($To -ne 'docx') {
    $script:Node = Find-Node
    $script:KitLib = Find-LibreOfficeKit
    $script:Soffice = Find-Soffice
    if (-not $script:KitLib -and -not $script:Soffice) {
        throw "转 PDF 需要 LibreOffice：未找到 DSH 的 LibreOffice Kit，也没找到系统 LibreOffice。"
    }
}

$refDoc = Get-ReferenceDoc -ChapterBreak:$ChapterBreak.IsPresent
if (-not $NoTableFix) { $script:Python = Find-Python }

Write-Info "pandoc  : $pandoc  ($pandocVersionLine)" DarkGray
if ($To -ne 'docx') {
    if ($script:KitLib) { Write-Info "PDF 引擎: LibreOffice Kit" DarkGray }
    else { Write-Info "PDF 引擎: $script:Soffice" DarkGray }
}
if (-not $NoTableFix) {
    if ($script:Python) { Write-Info "表格整理: 开（python-docx）" DarkGray }
    else { Write-Info "表格整理: 关（没找到带 python-docx 的 python）" DarkGray }
}
Write-Info ""

$pwdPath = (Get-Location).Path

foreach ($item in $InputPath) {
    $resolved = Resolve-Path -LiteralPath $item -ErrorAction SilentlyContinue
    if (-not $resolved) {
        Write-Host "跳过（文件不存在）: $item" -ForegroundColor Yellow
        $script:Fails += $item
        continue
    }
    $md = $resolved.Path
    if ([IO.Path]::GetExtension($md) -notin '.md', '.markdown', '.mdown') {
        Write-Host "跳过（不是 Markdown）: $md" -ForegroundColor Yellow
        continue
    }

    $mdDir = Split-Path -Parent $md
    $stem = [IO.Path]::GetFileNameWithoutExtension($md)
    $targetDir = if ($OutDir) {
        if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Force -Path $OutDir | Out-Null }
        (Resolve-Path -LiteralPath $OutDir).Path
    } else { $mdDir }

    $docxPath = Join-Path $targetDir ($stem + '.docx')
    $pdfPath = Join-Path $targetDir ($stem + '.pdf')
    $wantDocx = $To -in 'docx', 'both'
    $wantPdf = $To -in 'pdf', 'both'

    $tempDocx = $null
    if ($wantPdf -and -not $wantDocx -and -not $KeepDocx) {
        $tempDocx = Join-Path $env:TEMP ('md2office-' + [guid]::NewGuid().ToString('N') + '.docx')
        $docxOut = $tempDocx
    } else {
        $docxOut = $docxPath
    }

    Write-Host ("== " + [IO.Path]::GetFileName($md)) -ForegroundColor Cyan

    try {
        if (Test-Path $docxOut) { Remove-Item -Force $docxOut -ErrorAction SilentlyContinue }

        $pandocArgs = @(
            $md
            '-f', 'markdown+east_asian_line_breaks'
            '-t', 'docx'
            '-o', $docxOut
            '--resource-path', ($mdDir + ';' + $script:Workspace + ';' + $pwdPath + ';.')
        )
        if ($isNewPandoc) { $pandocArgs += @('--syntax-highlighting', 'tango') }
        else { $pandocArgs += @('--highlight-style', 'tango') }
        if ($refDoc) { $pandocArgs += @('--reference-doc', $refDoc) }
        if ($Toc) { $pandocArgs += @('--toc', '--toc-depth', "$TocDepth", '-M', 'toc-title=目录') }

        $r = Invoke-Tool -Exe $pandoc -Arguments $pandocArgs
        Show-ToolOutput $r
        if ($r.Code -ne 0) { throw "pandoc 生成 docx 失败 (exit $($r.Code))" }
        if (-not (Test-Path $docxOut)) { throw "pandoc 没有输出 docx" }

        if ($script:Python -and (Test-Path $script:TableFix)) {
            $fixArgs = @($script:TableFix, $docxOut)
            if ($GridTables) { $fixArgs += '--grid' }
            $fr = Invoke-Tool -Exe $script:Python -Arguments $fixArgs
            Show-ToolOutput $fr
            if ($fr.Code -ne 0) { Write-Host "      表格整理失败，保留原始表格" -ForegroundColor Yellow }
        }

        if ($wantDocx) {
            Write-Host ("   -> docx  " + (Format-Size $docxPath) + "  " + $docxPath) -ForegroundColor Green
        }

        if ($wantPdf) {
            Convert-DocxToPdf -DocxPath $docxOut -PdfPath $pdfPath
            Assert-Pdf -Path $pdfPath
            Write-Host ("   -> pdf   " + (Format-Size $pdfPath) + "  " + $pdfPath) -ForegroundColor Green
        }
    } catch {
        Write-Host ("   失败: " + $_.Exception.Message) -ForegroundColor Red
        $script:Fails += $md
    } finally {
        if ($tempDocx -and (Test-Path $tempDocx)) { Remove-Item -Force $tempDocx -ErrorAction SilentlyContinue }
    }
}

Write-Info ""
if ($Toc) {
    Write-Host "提示：目录是 Word 域，转出来的 PDF 里不会自动展开条目；要在 Word 里右键目录 → 更新域，再导出 PDF。" -ForegroundColor Yellow
}
if ($script:Fails.Count -gt 0) {
    Write-Host ("完成，但有 " + $script:Fails.Count + " 个失败。") -ForegroundColor Red
    exit 1
}
Write-Host "全部完成。" -ForegroundColor Green
exit 0