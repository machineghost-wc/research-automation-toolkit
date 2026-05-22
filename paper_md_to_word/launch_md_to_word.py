#!/usr/bin/env python3
"""Lightweight tkinter launcher for paper_md_to_word."""

from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

from md_to_docx import ConversionSummary, convert_markdown_inputs


def ask_input_mode(root: tk.Tk) -> str | None:
    return simpledialog.askstring(
        "Select Mode",
        "Input type:\n- Enter 1 for a single Markdown file\n- Enter 2 for a Markdown folder batch conversion",
        parent=root,
    )


def choose_input_path(root: tk.Tk, mode: str) -> Path | None:
    if mode == "1":
        selected = filedialog.askopenfilename(
            parent=root,
            title="Select Markdown file",
            filetypes=[("Markdown files", "*.md"), ("All files", "*.*")],
        )
    else:
        selected = filedialog.askdirectory(parent=root, title="Select Markdown folder")
    return Path(selected) if selected else None


def choose_output_dir(root: tk.Tk) -> Path | None:
    selected = filedialog.askdirectory(parent=root, title="Select output directory")
    return Path(selected) if selected else None


def ask_yes_no(root: tk.Tk, title: str, message: str) -> bool:
    return bool(messagebox.askyesno(title, message, parent=root))


def build_result_message(summary: ConversionSummary) -> str:
    output_lines = [str(path) for path in summary.output_docx_paths] or ["No docx generated"]
    return (
        f"Success: {'yes' if summary.success else 'no'}\n\n"
        f"Output docx:\n" + "\n".join(output_lines) + "\n\n"
        f"conversion_report.md:\n{summary.report_path}"
    )


def main() -> None:
    root = tk.Tk()
    root.withdraw()

    mode = ask_input_mode(root)
    if mode not in {"1", "2"}:
        messagebox.showinfo("Cancelled", "No valid input type selected.", parent=root)
        return

    input_path = choose_input_path(root, mode)
    if not input_path:
        messagebox.showinfo("Cancelled", "No input selected.", parent=root)
        return

    output_dir = choose_output_dir(root)
    if not output_dir:
        messagebox.showinfo("Cancelled", "No output directory selected.", parent=root)
        return

    overwrite = ask_yes_no(root, "Overwrite", "Overwrite existing .docx files if they already exist?")
    recursive = False
    if mode == "2":
        recursive = ask_yes_no(root, "Recursive", "Recursively include .md files in subfolders?")

    try:
        if mode == "1":
            summary = convert_markdown_inputs(
                input_md=input_path,
                output_dir=output_dir,
                overwrite=overwrite,
            )
        else:
            summary = convert_markdown_inputs(
                input_dir=input_path,
                output_dir=output_dir,
                overwrite=overwrite,
                recursive=recursive,
            )
    except Exception as exc:
        messagebox.showerror("Conversion Failed", str(exc), parent=root)
        raise

    message = build_result_message(summary)
    print(message)
    if summary.success:
        messagebox.showinfo("Conversion Finished", message, parent=root)
    else:
        messagebox.showwarning("Conversion Finished With Warnings", message, parent=root)


if __name__ == "__main__":
    main()
