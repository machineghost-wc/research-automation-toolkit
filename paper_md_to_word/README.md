# paper_md_to_word

`paper_md_to_word` 用 Pandoc 把 Markdown 论文草稿转换成 Word `.docx`，并尽量保持 LaTeX 数学公式按 Word 公式对象生成。`v0.2.0` 的重点是把命令行流程做稳，同时补一个轻量交互入口，方便日常手动选择文件。

## 为什么保留 CLI

CLI 仍然是核心入口，因为它更适合下面这些场景：

- 可复现：同一组参数可以稳定重跑。
- 可批量：适合整个论文目录或章节目录统一转换。
- 可自动化：方便接入批处理脚本、任务调度、后续流水线。

## 为什么交互入口只是包装层

`launch_md_to_word.py` 只负责：

- 选择单个 `.md` 文件或整个 Markdown 文件夹。
- 选择输出目录。
- 选择是否 `overwrite` 和是否 `recursive`。
- 调用 `md_to_docx.py` 里的核心转换函数。

这样做是为了保证 GUI 不复制转换逻辑，后续维护只需要改一套核心代码。

## 安装 Pandoc

本工具继续依赖 Pandoc 完成 Markdown 和 LaTeX math 到 `.docx` 的转换，不自己实现公式转换。

推荐安装方式：

```bash
conda install -c conda-forge pandoc
```

也可以从 [pandoc.org](https://pandoc.org/) 下载官方安装包。

安装完成后，建议先确认当前终端环境能找到它：

```bash
pandoc --version
```

## 使用方式

### 1. 命令行单文件转换

```bash
python paper_md_to_word/md_to_docx.py ^
  --input_md .\drafts\chapter3.md ^
  --output_dir .\paper_md_to_word\outputs
```

如果你希望明确指定输出文件名，也可以：

```bash
python paper_md_to_word/md_to_docx.py ^
  --input_md .\drafts\chapter3.md ^
  --output_docx .\paper_md_to_word\outputs\chapter3.docx
```

### 2. 命令行批量转换

批量转换一个目录下的所有 `.md`：

```bash
python paper_md_to_word/md_to_docx.py ^
  --input_dir .\drafts ^
  --output_dir .\paper_md_to_word\outputs
```

递归转换子目录中的 `.md`：

```bash
python paper_md_to_word/md_to_docx.py ^
  --input_dir .\drafts ^
  --output_dir .\paper_md_to_word\outputs ^
  --recursive
```

如果输出文件已存在，默认会跳过；只有显式加上 `--overwrite` 才会覆盖：

```bash
python paper_md_to_word/md_to_docx.py ^
  --input_dir .\drafts ^
  --output_dir .\paper_md_to_word\outputs ^
  --recursive ^
  --overwrite
```

### 3. 交互入口

```bash
python paper_md_to_word/launch_md_to_word.py
```

弹窗流程会让你依次选择：

- 单个 Markdown 文件，或 Markdown 文件夹批量转换
- 输入文件 / 输入目录
- 输出目录
- 是否覆盖现有 `.docx`
- 批量模式下是否递归处理子目录

## 输出内容

每次运行会在输出目录生成这些文件：

- `.docx`：Pandoc 生成的 Word 文件
- `*_cleaned.md`：转换前清理过的 Markdown 副本
- `conversion_report.md`：本次执行的转换报告

`cleaned.md` 只做一件事：清理块级 `$$ ... $$` 公式前后的空行，不改公式内部内容。

`conversion_report.md` 会记录：

- 输入文件
- 输出 `.docx`
- `cleaned.md`
- 公式数量
- 图注数量
- 表注数量
- warning
- 转换是否成功

## 常见错误

### 1. `pandoc not found`

说明当前终端环境找不到 Pandoc。

排查方式：

- 先执行 `pandoc --version`
- 如果失败，重新安装 Pandoc
- 如果你是用 conda 安装的，确认当前终端已经激活对应环境

### 2. conda 环境未激活

如果 Pandoc 装在某个 conda 环境里，但当前终端没激活该环境，Python 能运行，Pandoc 依然可能找不到。

先激活环境，再运行：

```bash
conda activate your_env_name
python paper_md_to_word/md_to_docx.py --input_md .\drafts\chapter3.md
```

### 3. `$$` 不成对

如果 Markdown 里的块级公式分隔符不成对，Pandoc 转换结果可能异常。工具会在 `conversion_report.md` 里给出 warning，但不会自动修改公式内部内容。

推荐写法：

```markdown
$$
z_i = f_\theta(x_i)
$$
```

### 4. 输出文件已存在

默认不会覆盖现有 `.docx`。如果同名输出已经存在，这次任务会被跳过，并在 `conversion_report.md` 里记录 warning。

需要覆盖时请显式加：

```bash
--overwrite
```

## 当前范围

`v0.2.0` 只解决“从 Markdown 稳定重生 Word 文档”的问题，不尝试：

- 修复已经粘坏的 `.docx`
- 在 GUI 中重复实现核心转换逻辑
- 处理复杂桌面 GUI 依赖
- 接管引用管理、交叉引用、最终期刊排版
