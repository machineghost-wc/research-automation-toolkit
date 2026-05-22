#!/usr/bin/env python3
"""Convert Markdown paper drafts to Word .docx files via Pandoc."""

from __future__ import annotations

import argparse
import locale
import logging
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence


TOOL_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT_DIR = TOOL_DIR / "outputs"
PANDOC_REQUIRED_MESSAGE = (
    "Pandoc is required. Please install it with `conda install -c conda-forge pandoc` "
    "or download it from https://pandoc.org/."
)
FIGURE_CAPTION_PATTERN = re.compile(
    r"^\s*(figure|fig\.?|\u56fe)\s*[:\uff1a]?\s+\S+",
    re.IGNORECASE,
)
TABLE_CAPTION_PATTERN = re.compile(
    r"^\s*(table|\u8868)\s*[:\uff1a]?\s+\S+",
    re.IGNORECASE,
)


@dataclass
class ConversionResult:
    input_file: Path
    output_docx: Path
    cleaned_md: Path | None
    formula_count: int
    figure_caption_count: int
    table_caption_count: int
    warnings: list[str] = field(default_factory=list)
    success: bool = False
    skipped: bool = False
    message: str = ""


@dataclass
class ConversionSummary:
    results: list[ConversionResult]
    report_path: Path

    @property
    def success(self) -> bool:
        return all(result.success or result.skipped for result in self.results) if self.results else False

    @property
    def output_docx_paths(self) -> list[Path]:
        return [result.output_docx for result in self.results if result.success]


def parse_args() -> argparse.Namespace: #参数解析器初始化 返回类型是 argparse.Namespace，即解析后的参数对象
    parser = argparse.ArgumentParser(
        description="Convert Markdown paper drafts with LaTeX math into Word .docx via Pandoc."
    )
    input_group = parser.add_mutually_exclusive_group(required=True)#互斥输入组 输入文件或者输入文件路径
    input_group.add_argument("--input_md", help="Path to a single Markdown file.")
    input_group.add_argument("--input_dir", help="Path to a directory containing Markdown files.")
    parser.add_argument(
        "--output_docx",
        help="Output .docx path for single-file conversion only.",
    )
    parser.add_argument(
        "--output_dir",
        help=f"Directory for converted files and reports. Defaults to: {DEFAULT_OUTPUT_DIR}",
    )#输出文件路径或者输出文件
    parser.add_argument(
        "--reference_docx",
        help="Optional Word reference document passed to Pandoc via --reference-doc.",
    )#转换控制参数，控制输出样式
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Recursively find .md files under --input_dir.",
    )#当使用 --input_dir 时，是否递归查找子目录中的 .md 文件。
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing .docx outputs. Default: skip existing files.",
    )#是否覆盖已存在的输出文件，默认会跳过已存在的文件。
    parser.add_argument(
        "--clean_md",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Write cleaned Markdown before conversion. Default: true.",
    )#是否在转换前写入清理后的 Markdown 文件（临时文件）
    parser.add_argument("--title", help="Optional document title passed to Pandoc metadata.")#输出标题选择
    parser.add_argument("--verbose", action="store_true", help="Enable detailed logging.")#启用详细输出日志
    return parser.parse_args()


def configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(levelname)s: %(message)s")#日志输出是否采用详细模式


def append_blank_if_needed(lines: list[str]) -> None:
    if lines and lines[-1].strip() != "":
        lines.append("")#在非空的字符串列表最后一行添加空白行，避免内容粘连

#将连续多个空白行（空行或只有空格的行）压缩成最多一个空白行，但不影响数学环境（$$ ... $$）内部的格式
def collapse_excess_blank_lines_outside_math(text: str) -> str:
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
            continue#每遇到一个 $$，就切换状态，初始为0，遇到块公式就切换到1

        if in_display_math:
            collapsed.append(line)#在数学环境内，直接加
            continue

        if stripped == "":
            blank_count += 1
            if blank_count <= 1:
                collapsed.append(line)#在数学环境外，如果空白行大于两行，不加（压缩）
            continue

        blank_count = 0
        collapsed.append(line)

    return "\n".join(collapsed).rstrip() + "\n"

#规范化 $$ 块级数学公式前后的空白行，同时保留行内数学（$...$）和其他内容不变
def clean_markdown_math(text: str) -> str:
    """Only normalize blank lines around block-level $$ display math."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    cleaned_lines: list[str] = []
    in_display_math = False

    for line in lines:
        stripped = line.strip()
        is_math_boundary = stripped.startswith("$$")#行尾符标准化
        is_single_line_block = (
            is_math_boundary
            and stripped.endswith("$$")
            and len(stripped) > 2
            and stripped.count("$$") >= 2
        )#识别单行数学块公式

        if is_single_line_block:
            append_blank_if_needed(cleaned_lines)
            cleaned_lines.append(line)
            append_blank_if_needed(cleaned_lines)
            continue#处理单行数学块公式，至少公式上下有一个空行

        if stripped == "$$":
            if not in_display_math:
                append_blank_if_needed(cleaned_lines)#识别公式开始，切换数学环境，确保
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


def validate_input_path(input_md: Path) -> None:
    if not input_md.exists() or not input_md.is_file():
        raise FileNotFoundError(f"Input Markdown file does not exist: {input_md}")


def validate_reference_path(reference_docx: Path | None) -> None:
    if reference_docx and (not reference_docx.exists() or not reference_docx.is_file()):
        raise FileNotFoundError(f"Reference docx does not exist: {reference_docx}")


def ensure_pandoc_available() -> str:
    pandoc_path = shutil.which("pandoc")
    if not pandoc_path:
        raise RuntimeError(PANDOC_REQUIRED_MESSAGE)
    return pandoc_path


def count_display_formulas(text: str) -> int:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    count = 0
    in_display_math = False

    for line in lines:
        stripped = line.strip()
        if (
            stripped.startswith("$$")
            and stripped.endswith("$$")
            and len(stripped) > 2
            and stripped.count("$$") >= 2
        ):
            count += 1
            continue

        if stripped == "$$":
            if not in_display_math:
                count += 1
                in_display_math = True
            else:
                in_display_math = False

    return count


def count_matching_lines(text: str, pattern: re.Pattern[str]) -> int:
    return sum(1 for line in text.splitlines() if pattern.match(line))


def collect_warnings(text: str) -> list[str]:
    warnings: list[str] = []
    boundary_count = sum(1 for line in text.splitlines() if line.strip() == "$$")
    if boundary_count % 2 != 0:
        warnings.append("Unpaired $$ block delimiter detected.")
    return warnings


def build_pandoc_command(
    pandoc_path: str,
    source_md: Path,
    output_docx: Path,
    reference_docx: Path | None,
    title: str | None,
) -> list[str]:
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


def run_pandoc(command: Sequence[str], verbose: bool) -> str:
    logging.debug("Running command: %s", " ".join(command))
    system_encoding = locale.getpreferredencoding(False) or "utf-8"
    try:
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            encoding=system_encoding,
            errors="replace",
        )
    except FileNotFoundError as exc:
        raise RuntimeError(PANDOC_REQUIRED_MESSAGE) from exc
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.strip() if exc.stderr else "No stderr output."
        raise RuntimeError(f"Pandoc conversion failed:\n{stderr}") from exc

    if verbose and result.stderr:
        logging.debug("Pandoc stderr: %s", result.stderr.strip())
    return result.stderr.strip()


def discover_markdown_files(input_dir: Path, recursive: bool) -> list[Path]:
    if not input_dir.exists() or not input_dir.is_dir():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")

    pattern = "*.md"
    matches = sorted(input_dir.rglob(pattern) if recursive else input_dir.glob(pattern))
    files = [path for path in matches if path.is_file()]
    if not files:
        raise FileNotFoundError(f"No Markdown files found in: {input_dir}")
    return files


def resolve_output_docx(
    input_md: Path,
    output_docx: str | Path | None = None,
    output_dir: str | Path | None = None,
    input_root: Path | None = None,
) -> Path:
    if output_docx:
        path = Path(output_docx)
    else:
        base_dir = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
        if input_root:
            relative_parent = input_md.parent.relative_to(input_root)
            path = base_dir / relative_parent / f"{input_md.stem}.docx"
        else:
            path = base_dir / f"{input_md.stem}.docx"

    if path.suffix.lower() != ".docx":
        path = path.with_suffix(".docx")
    return path


def write_cleaned_markdown(text: str, output_docx: Path) -> Path:
    cleaned_path = output_docx.with_name(f"{output_docx.stem}_cleaned.md")
    cleaned_path.parent.mkdir(parents=True, exist_ok=True)
    cleaned_path.write_text(text, encoding="utf-8", newline="\n")
    return cleaned_path


def build_report_markdown(results: Sequence[ConversionResult]) -> str:
    lines = [
        "# conversion_report",
        "",
        f"- total_files: {len(results)}",
        f"- successful_files: {sum(1 for result in results if result.success)}",
        f"- failed_files: {sum(1 for result in results if not result.success)}",
        "",
    ]

    for index, result in enumerate(results, start=1):
        warning_text = "; ".join(result.warnings) if result.warnings else "None"
        cleaned_path = str(result.cleaned_md) if result.cleaned_md else "Not generated"
        lines.extend(
            [
                f"## File {index}",
                "",
                f"- input_file: {result.input_file}",
                f"- output_docx: {result.output_docx}",
                f"- cleaned_md: {cleaned_path}",
                f"- formula_count: {result.formula_count}",
                f"- figure_caption_count: {result.figure_caption_count}",
                f"- table_caption_count: {result.table_caption_count}",
                f"- warning: {warning_text}",
                f"- success: {'yes' if result.success else 'no'}",
                f"- message: {result.message or 'None'}",
                "",
            ]
        )

    return "\n".join(lines).rstrip() + "\n"


def write_conversion_report(report_path: Path, results: Sequence[ConversionResult]) -> Path:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(build_report_markdown(results), encoding="utf-8", newline="\n")
    return report_path


def convert_one_markdown(
    input_md: Path,
    output_docx: Path,
    reference_docx: Path | None = None,
    clean_md: bool = True,
    title: str | None = None,
    overwrite: bool = False,
    verbose: bool = False,
    pandoc_path: str | None = None,
    pandoc_error: str | None = None,
) -> ConversionResult:
    result = ConversionResult(
        input_file=input_md,
        output_docx=output_docx,
        cleaned_md=None,
        formula_count=0,
        figure_caption_count=0,
        table_caption_count=0,
        warnings=[],
    )

    try:
        validate_input_path(input_md)
        validate_reference_path(reference_docx)
        raw_text = input_md.read_text(encoding="utf-8")
    except (FileNotFoundError, OSError) as exc:
        result.message = str(exc)
        result.warnings.append(str(exc))
        return result

    cleaned_text = clean_markdown_math(raw_text)
    result.warnings.extend(collect_warnings(raw_text))
    result.formula_count = count_display_formulas(raw_text)
    result.figure_caption_count = count_matching_lines(raw_text, FIGURE_CAPTION_PATTERN)
    result.table_caption_count = count_matching_lines(raw_text, TABLE_CAPTION_PATTERN)

    if output_docx.exists() and not overwrite:
        result.skipped = True
        result.message = "Skipped because output .docx already exists. Use --overwrite to replace it."
        result.warnings.append("Output file already exists.")
        return result

    output_docx.parent.mkdir(parents=True, exist_ok=True)
    source_md = input_md

    if clean_md:
        source_md = write_cleaned_markdown(cleaned_text, output_docx)
        result.cleaned_md = source_md

    if pandoc_error:
        result.message = pandoc_error
        result.warnings.append(pandoc_error)
        return result

    try:
        pandoc = pandoc_path or ensure_pandoc_available()
        stderr = run_pandoc(
            build_pandoc_command(pandoc, source_md, output_docx, reference_docx, title),
            verbose=verbose,
        )
    except (FileNotFoundError, RuntimeError) as exc:
        result.message = str(exc)
        result.warnings.append(str(exc).splitlines()[0])
        return result

    if stderr:
        result.warnings.append(stderr)

    result.success = True
    result.message = "Conversion completed."
    return result


def convert_markdown_inputs(
    input_md: str | Path | None = None,
    input_dir: str | Path | None = None,
    output_docx: str | Path | None = None,
    output_dir: str | Path | None = None,
    reference_docx: str | Path | None = None,
    recursive: bool = False,
    overwrite: bool = False,
    clean_md: bool = True,
    title: str | None = None,
    verbose: bool = False,
) -> ConversionSummary:
    reference_path = Path(reference_docx) if reference_docx else None

    if bool(input_md) == bool(input_dir):
        raise ValueError("Provide exactly one of input_md or input_dir.")
    if input_dir and output_docx:
        raise ValueError("--output_docx can only be used with --input_md.")

    validate_reference_path(reference_path)

    pandoc_path: str | None = None
    pandoc_error: str | None = None
    try:
        pandoc_path = ensure_pandoc_available()
    except RuntimeError as exc:
        pandoc_error = str(exc)

    if input_md:
        input_path = Path(input_md)
        output_path = resolve_output_docx(input_path, output_docx=output_docx, output_dir=output_dir)
        results = [
            convert_one_markdown(
                input_md=input_path,
                output_docx=output_path,
                reference_docx=reference_path,
                clean_md=clean_md,
                title=title,
                overwrite=overwrite,
                verbose=verbose,
                pandoc_path=pandoc_path,
                pandoc_error=pandoc_error,
            )
        ]
        report_dir = output_path.parent
    else:
        input_root = Path(input_dir)  # type: ignore[arg-type]
        input_files = discover_markdown_files(input_root, recursive=recursive)
        results = []
        batch_output_dir = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR

        for md_file in input_files:
            output_path = resolve_output_docx(
                md_file,
                output_dir=batch_output_dir,
                input_root=input_root,
            )
            results.append(
                convert_one_markdown(
                    input_md=md_file,
                    output_docx=output_path,
                    reference_docx=reference_path,
                    clean_md=clean_md,
                    title=title,
                    overwrite=overwrite,
                    verbose=verbose,
                    pandoc_path=pandoc_path,
                    pandoc_error=pandoc_error,
                )
            )

        report_dir = batch_output_dir

    report_path = write_conversion_report(Path(report_dir) / "conversion_report.md", results)
    return ConversionSummary(results=results, report_path=report_path)


def format_summary_for_console(summary: ConversionSummary) -> str:
    lines = [
        f"Report: {summary.report_path.resolve()}",
        f"Successful: {sum(1 for result in summary.results if result.success)} / {len(summary.results)}",
    ]

    for result in summary.results:
        status = "OK" if result.success else "SKIP" if result.skipped else "FAIL"
        lines.append(f"[{status}] {result.input_file} -> {result.output_docx}")

    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    configure_logging(args.verbose)

    try:
        summary = convert_markdown_inputs(
            input_md=args.input_md,
            input_dir=args.input_dir,
            output_docx=args.output_docx,
            output_dir=args.output_dir,
            reference_docx=args.reference_docx,
            recursive=args.recursive,
            overwrite=args.overwrite,
            clean_md=args.clean_md,
            title=args.title,
            verbose=args.verbose,
        )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        logging.error("%s", exc)
        raise SystemExit(1) from exc

    if summary.success:
        logging.info("Conversion finished successfully.")
    else:
        logging.warning("Conversion finished with skipped files or errors.")

    logging.info("%s", format_summary_for_console(summary))

    if not summary.success:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
