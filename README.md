# research-automation-toolkit

`research-automation-toolkit` is a lightweight Python toolkit for common research workflow automation tasks.

## Current Modules

- `dataset_organizer`: Organize image classification datasets into `train`, `val`, and `test` splits and generate metadata.
- `mask_label_generator`: Reserved for future development.
- `log_analyzer`: Reserved for future development.
- `paper_asset_manager`: Reserved for future development.

## Project Structure

```text
research-automation-toolkit/
├── README.md
├── requirements.txt
├── dataset_organizer/
├── mask_label_generator/
├── log_analyzer/
└── paper_asset_manager/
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

## Notes

- The toolkit currently avoids heavy dependencies and focuses on stable command-line utilities.
- Each subtool can include its own README with usage details.
