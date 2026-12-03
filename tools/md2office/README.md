# md2office — Markdown 转 Word / PDF（本地离线）

把 `.md` 一键转成 Word（`.docx`）和 PDF，套的是中文论文样式：A4、宋体小四、1.5 倍行距、
首行缩进两字符、黑体标题、三线表五号、页脚页码。两边排版一致，因为 PDF 就是从同一份 docx 转的。

全部本地跑，不联网、不上传。

## 一、怎么用

**1. 拖拽**：把 `.md` 文件拖到 `md2office.cmd` 上，同目录得到同名 `.docx` 和 `.pdf`。

**2. 命令行**（在 PowerShell 里）：

```powershell
# 同时出 docx 和 pdf，放在 md 同目录
.\md2office.cmd 开题报告.md

# 只要 PDF
.\md2office.cmd 开题报告.md -To pdf

# 论文用：每章另起一页 + 带目录 + 输出到指定目录
.\md2office.cmd 论文.md -ChapterBreak -Toc -OutDir D:\论文

# 批量
.\md2office.cmd docs\*.md -OutDir D:\out
```

**3. 在 VS Code 里**（可选）：终端面板跑上面的命令即可。

## 二、参数

| 参数 | 作用 |
|---|---|
| `-To docx\|pdf\|both` | 要哪种格式，默认 `both` |
| `-OutDir <目录>` | 输出目录，默认跟 md 同一个目录 |
| `-ChapterBreak` | 一级标题另起一页（论文打开；报告类别开） |
| `-Toc` / `-TocDepth 3` | 生成目录（Word 域，见下面「坑」） |
| `-GridTables` | 表格保留网格线（默认改成三线表） |
| `-NoTableFix` | 不做表格后处理 |
| `-KeepDocx` | 只转 PDF 时也留下中间 docx |
| `-Quiet` | 少打印 |

## 三、目录结构

```
tools/md2office/
├─ md2office.cmd        拖拽入口 / 命令行入口
├─ md2office.ps1        主流程（pandoc → 表格整理 → LibreOffice）
├─ make_reference.py    生成 styles\ 里的样式模板（改样式就改它）
├─ fix_tables.py        docx 表格后处理：五号、三线表、表头跨页重复
├─ docx2pdf.mjs        docx → pdf，调 LibreOffice Kit
├─ styles/
│  ├─ thesis-a4.docx            样式模板（一级标题不另起页）
│  └─ thesis-a4-chapters.docx   样式模板（一级标题另起页）
├─ bin/pandoc-3.13/pandoc.exe   便携版 pandoc，不进版本库
└─ 示例/                        跑出来的样子，可以先看这个
```

## 四、依赖（都已装好）

| 组件 | 来源 | 说明 |
|---|---|---|
| pandoc 3.13 | `bin\pandoc-3.13\` | 官方 Windows 便携版，229 MB 单文件（静态链接，不用装 DLL），已 gitignore；系统里原来那个 anaconda pandoc 2.12 不动它 |
| LibreOffice | DSH 自带的 LibreOffice Kit | 只用来 docx → pdf，不用装 Office |
| python-docx | 本机 python | 只给表格后处理用；没有就自动跳过，照样出文件 |

换机器时脚本会自己找；找不到可以设环境变量覆盖：
`MD2OFFICE_LO_KIT`（kit 的 `lib\index.js`）、`MD2OFFICE_NODE`、`MD2OFFICE_PYTHON`。

## 五、样式怎么改

- **改字号/字体/行距**：编辑 `make_reference.py` 里的数字，然后重新生成模板：

  ```powershell
  python make_reference.py --pandoc bin\pandoc-3.13\pandoc.exe
  ```

- **临时改一篇**：把 `styles\thesis-a4.docx` 复制一份，在 Word 里改样式再 `--reference-doc` 指过去。

- **表格要不要三线表**：默认三线表（论文常用）；要网格线加 `-GridTables`。

## 六、几个已知的坑

1. **目录在 PDF 里是空的**。`-Toc` 生成的是 Word 域，LibreOffice 转换时不会展开条目。
   要用目录：先出 docx，在 Word 里右键目录「更新域」，再另存 PDF。
2. **代码块里的图/表太宽会顶出版心**。Markdown 里的 ASCII 示意图、宽表格是等宽字符，
   转出来可能超出页面宽度，建议缩短，或用图片代替。
3. **图片宽度**：Markdown 里写 `![说明](x.png){width=80%}` 控制，默认按图片原始尺寸插入。
4. **段落间不要手动空行**。首行缩进和段间距由样式控制，源码里多敲的空行会变成空段落。
5. 表格单元格字号跟着 `Compact` 样式走；后处理会单独套一个 `Table Text` 样式（五号），
   不动正文里的列表。