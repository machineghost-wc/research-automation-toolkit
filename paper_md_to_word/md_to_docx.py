#!/usr/bin/env python3
"""Convert a Markdown paper draft with LaTeX display equations to Word docx."""

from __future__ import annotations

import argparse
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Sequence


TOOL_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT_DIR = TOOL_DIR / "outputs"
PANDOC_REQUIRED_MESSAGE = (
    "Pandoc is required. Please install it with conda install -c conda-forge pandoc "
    "or download from pandoc.org."
)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    # 第 1 步：定义命令行参数。用户运行脚本时传入 input、output、模板等选项。
    parser = argparse.ArgumentParser(
        description="Convert Markdown paper drafts with LaTeX equations into Word docx."
    )
    parser.add_argument("--input_md", required=True, help="Path to the input Markdown file.")
    parser.add_argument(
        "--output_docx",
        help="Path to the output .docx file. Defaults to paper_md_to_word/outputs/<input>.docx.",
    )
    parser.add_argument(
        "--reference_docx",
        help="Optional Word reference document used by Pandoc for styles.",
    )
    parser.add_argument(
        "--clean_md",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Write and convert a conservatively cleaned Markdown file. Default: true.",
    )
    parser.add_argument("--title", help="Optional document title passed to Pandoc metadata.")
    parser.add_argument("--verbose", action="store_true", help="Enable detailed logging.")
    return parser.parse_args()


def configure_logging(verbose: bool) -> None:
    """Configure console logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(levelname)s: %(message)s")


def clean_markdown_math(text: str) -> str:
    """Normalize newlines and add blank lines around display math blocks.

    This function intentionally does not edit LaTeX content inside formulas and does not
    touch inline math. It only recognizes display math when a stripped line starts with
    ``$$``.
    """
    # 第 2 步：做非常保守的 Markdown 预清洗。
    # 这里只整理块级公式前后的空行，不修改公式内部的 LaTeX 内容。
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    cleaned_lines: list[str] = []
    in_display_math = False

    for line in lines:
        stripped = line.strip()
        is_math_boundary = stripped.startswith("$$")
        is_single_line_block = (
            is_math_boundary
            and stripped.endswith("$$")
            and len(stripped) > 2
            and stripped.count("$$") >= 2
        )

        # 兼容这种单行块级公式：$$ z_i = f_\theta(x_i) $$。
        if is_single_line_block:
            append_blank_if_needed(cleaned_lines)
            cleaned_lines.append(line)
            append_blank_if_needed(cleaned_lines)
            continue

        # 兼容推荐写法：$$ 单独占一行，公式内容在中间。
        if stripped == "$$":
            if not in_display_math:
                append_blank_if_needed(cleaned_lines)
                cleaned_lines.append(line)
                in_display_math = True
            else:
                cleaned_lines.append(line)
                append_blank_if_needed(cleaned_lines)
                in_display_math = False
            continue

        cleaned_lines.append(line)

    cleaned_text = "\n".join(cleaned_lines).strip() + "\n"
    return collapse_excess_blank_lines_outside_math(cleaned_text)


def append_blank_if_needed(lines: list[str]) -> None:
    """Append one blank line unless the output already ends with one."""
    # 避免重复追加多个空行，让清洗后的 Markdown 更稳定。
    if lines and lines[-1].strip() != "":
        lines.append("")


def collapse_excess_blank_lines_outside_math(text: str) -> str:
    """Collapse long blank runs outside display math while preserving formula content."""
    # 只压缩公式外部的连续空行；公式内部的空行和换行原样保留。
    lines = text.split("\n")
    collapsed: list[str] = []
    in_display_math = False
    blank_count = 0

    for line in lines:
        stripped = line.strip()
        if stripped == "$$":
            collapsed.append(line)
            in_display_math = not in_display_math
            blank_count = 0
            continue

        if in_display_math:
            collapsed.append(line)
            continue

        if stripped == "":
            blank_count += 1
            if blank_count <= 1:
                collapsed.append(line)
            continue

        blank_count = 0
        collapsed.append(line)

    return "\n".join(collapsed).rstrip() + "\n"


def validate_input_path(input_md: Path) -> None:
    """Validate that the Markdown input exists."""
    # 第 3 步：先检查输入是否真实存在，避免 Pandoc 报出难读的路径错误。
    if not input_md.exists() or not input_md.is_file():
        raise FileNotFoundError(f"Input Markdown file does not exist: {input_md}")


def validate_reference_path(reference_docx: Path | None) -> None:
    """Validate that the optional reference docx exists."""
    if reference_docx and (not reference_docx.exists() or not reference_docx.is_file()):
        raise FileNotFoundError(f"Reference docx does not exist: {reference_docx}")


def ensure_pandoc_available() -> str:
    """Return the pandoc executable path or raise a clear error."""
    # 第 4 步：确认系统里能找到 Pandoc。真正的公式转换交给 Pandoc 完成。
    pandoc_path = shutil.which("pandoc")
    if not pandoc_path:
        raise RuntimeError(PANDOC_REQUIRED_MESSAGE)
    return pandoc_path


def resolve_output_docx(input_md: Path, output_docx: str | None) -> Path:
    """Resolve the output docx path and apply the default output directory."""
    # 如果用户没有指定输出路径，就放到当前工具的 outputs 目录。
    if output_docx:
        path = Path(output_docx)
    else:
        path = DEFAULT_OUTPUT_DIR / f"{input_md.stem}.docx"

    if path.suffix.lower() != ".docx":
        path = path.with_suffix(".docx")
    return path


def write_cleaned_markdown(input_md: Path, output_docx: Path) -> Path:
    """Write a cleaned Markdown copy next to the docx output."""
    # 第 5 步：生成一个中间 Markdown 文件，便于检查“送给 Pandoc 的内容”。
    raw_text = input_md.read_text(encoding="utf-8")
    cleaned_text = clean_markdown_math(raw_text)
    cleaned_path = output_docx.with_name(f"{output_docx.stem}_cleaned.md")
    cleaned_path.parent.mkdir(parents=True, exist_ok=True)
    cleaned_path.write_text(cleaned_text, encoding="utf-8", newline="\n")
    return cleaned_path


def build_pandoc_command(
    pandoc_path: str,
    source_md: Path,
    output_docx: Path,
    reference_docx: Path | None,
    title: str | None,
) -> list[str]:
    """Build the pandoc command."""
    # 第 6 步：拼出 Pandoc 命令。这里不自己解析 LaTeX，只声明 Markdown 方言。
    command = [
        pandoc_path,
        str(source_md),
        "-o",
        str(output_docx),
        "--from",
        "markdown+tex_math_dollars",
    ]

    if reference_docx:
        command.extend(["--reference-doc", str(reference_docx)])

    if title:
        command.extend(["--metadata", f"title={title}"])

    return command


def run_pandoc(command: Sequence[str], verbose: bool) -> None:
    """Run pandoc and surface failures clearly."""
    # 第 7 步：执行外部 Pandoc 命令，并把失败原因转换成清晰的 Python 错误。
    logging.debug("Running command: %s", " ".join(command))
    try:
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except FileNotFoundError as exc:
        raise RuntimeError(PANDOC_REQUIRED_MESSAGE) from exc
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.strip() if exc.stderr else "No stderr output."
        raise RuntimeError(f"Pandoc conversion failed:\n{stderr}") from exc

    if verbose and result.stderr:
        logging.debug("Pandoc stderr: %s", result.stderr.strip())


def convert_markdown_to_docx(
    input_md: Path,
    output_docx: Path,
    reference_docx: Path | None,
    clean_md: bool,
    title: str | None,
    verbose: bool,
) -> Path:
    """Convert Markdown to docx using Pandoc."""
    # 这是核心编排函数：检查输入 -> 准备输出 -> 可选清洗 -> 调 Pandoc。
    validate_input_path(input_md)
    validate_reference_path(reference_docx)
    pandoc_path = ensure_pandoc_available()

    output_docx.parent.mkdir(parents=True, exist_ok=True)
    source_md = input_md

    if clean_md:
        source_md = write_cleaned_markdown(input_md, output_docx)
        logging.info("Saved cleaned Markdown to: %s", source_md.resolve())

    command = build_pandoc_command(pandoc_path, source_md, output_docx, reference_docx, title)
    run_pandoc(command, verbose)
    return output_docx


def main() -> None:
    """CLI entry point."""
    # 脚本入口：把命令行参数转换为 Path，然后交给核心转换函数。
    args = parse_args()
    configure_logging(args.verbose)

    input_md = Path(args.input_md)
    output_docx = resolve_output_docx(input_md, args.output_docx)
    reference_docx = Path(args.reference_docx) if args.reference_docx else None

    try:
        converted_path = convert_markdown_to_docx(
            input_md=input_md,
            output_docx=output_docx,
            reference_docx=reference_docx,
            clean_md=args.clean_md,
            title=args.title,
            verbose=args.verbose,
        )
    except (FileNotFoundError, RuntimeError) as exc:
        logging.error("%s", exc)
        raise SystemExit(1) from exc

    logging.info("Saved Word document to: %s", converted_path.resolve())


if __name__ == "__main__":
    main()
