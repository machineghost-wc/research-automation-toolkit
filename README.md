# research-automation-toolkit

`research-automation-toolkit` is a lightweight Python toolkit for common research workflow automation tasks.

## Current Tools

- `dataset_organizer`: organize image classification datasets into `train`, `val`, and `test` splits and generate metadata.
- `paper_md_to_word`: convert Markdown paper drafts with LaTeX equations into Word docx.
- `mask_label_generator`: reserved for future development.
- `log_analyzer`: reserved for future development.
- `paper_asset_manager`: reserved for future development.

## Project Structure

```text
research-automation-toolkit/
|-- README.md
|-- requirements.txt
|-- dataset_organizer/
|-- paper_md_to_word/
|-- mask_label_generator/
|-- log_analyzer/
`-- paper_asset_manager/
```

## Quick Start

1. Create and activate a Python 3 environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Run the dataset organizer:

```bash
python dataset_organizer/organize_dataset.py --input_dir path/to/input --output_dir path/to/output
```

4. Convert a Markdown paper draft to Word with Pandoc:

```bash
python paper_md_to_word/md_to_docx.py --input_md paper_md_to_word/examples/chapter3_sample.md
```

## Notes

- The toolkit currently avoids heavy Python dependencies and focuses on stable command-line utilities.
- `paper_md_to_word` requires Pandoc for `.docx` generation.
- Each subtool can include its own README with usage details.
