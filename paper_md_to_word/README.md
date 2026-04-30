# paper_md_to_word

`paper_md_to_word` converts Markdown paper drafts with LaTeX display equations into Word `.docx` files through Pandoc.

## Why Generate Word From Markdown

The Markdown source file should be treated as the only trusted manuscript source. When Markdown or LaTeX equations are pasted directly into Word, display equations can become plain text, duplicate, or merge with surrounding paragraphs. This tool does not attempt to repair a broken `.docx`; it regenerates a fresh Word document from the Markdown draft.

Version `v0.1.0` focuses on stable conversion of Chinese/English prose and block-level LaTeX formulas. It does not try to produce final journal formatting.

## Install Pandoc

Pandoc is required because it handles Markdown parsing and Word equation generation.

```bash
conda install -c conda-forge pandoc
```

You can also download Pandoc from [pandoc.org](https://pandoc.org/).

## Usage

Basic conversion:

```bash
python paper_md_to_word/md_to_docx.py --input_md paper_md_to_word/examples/chapter3_sample.md
```

Specify an output file:

```bash
python paper_md_to_word/md_to_docx.py \
  --input_md ./drafts/chapter3.md \
  --output_docx ./paper_md_to_word/outputs/chapter3.docx
```

Use a Word style reference document:

```bash
python paper_md_to_word/md_to_docx.py \
  --input_md ./drafts/chapter3.md \
  --output_docx ./paper_md_to_word/outputs/chapter3.docx \
  --reference_docx ./paper_md_to_word/reference/template.docx
```

By default, the tool also writes `*_cleaned.md` next to the output `.docx` so you can inspect the Markdown passed to Pandoc. Disable this with:

```bash
python paper_md_to_word/md_to_docx.py --input_md ./drafts/chapter3.md --no-clean_md
```

## Recommended Markdown Formula Style

Use block-level formulas with `$$` on their own lines:

```markdown
$$
z_i = f_\theta(x_i)
$$
```

For multi-line or piecewise equations, keep the LaTeX body unchanged inside the display math block:

```markdown
$$
w_i =
\begin{cases}
1, & r_i \ge \tau \\
0, & r_i < \tau
\end{cases}
$$
```

Avoid using copied Word equations as source material. Edit the Markdown manuscript and regenerate the `.docx`.

## Current Limitations

- Inline formulas are not pre-cleaned to avoid accidentally modifying prose.
- Final submission layout, journal templates, citations, cross-references, and bibliography workflows are outside the `v0.1.0` scope.
- Conversion quality depends on Pandoc and the optional `reference_docx` template.
