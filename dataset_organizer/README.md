# dataset_organizer

## Tool Purpose

`dataset_organizer` organizes an image classification dataset by scanning class folders, splitting files into `train`, `val`, and `test`, and generating a `metadata.csv` file for downstream use.

## Input Format

The input directory should follow a class-per-folder layout:

```text
input_dir/
├── class_1/
│   ├── img1.jpg
│   ├── img2.png
├── class_2/
│   ├── img3.jpg
```

Supported image formats:

- `.jpg`
- `.jpeg`
- `.png`
- `.bmp`
- `.tif`
- `.tiff`

## Example Command

```bash
python dataset_organizer/organize_dataset.py \
  --input_dir ./raw_dataset \
  --output_dir ./organized_dataset \
  --train_ratio 0.7 \
  --val_ratio 0.15 \
  --test_ratio 0.15 \
  --seed 42
```

## Output Format

The output directory will look like this:

```text
output_dir/
├── train/
│   ├── class_1/
│   ├── class_2/
├── val/
├── test/
└── metadata.csv
```

`metadata.csv` includes these fields:

- `original_path`
- `new_path`
- `label`
- `split`

## Notes

- Files are copied with `shutil.copy2`; original files are not moved or deleted.
- If `output_dir` already exists, new files will be written into it without removing existing content.
- Empty class folders are skipped with a warning.
- Ratios must add up to `1.0`.
- If a class has fewer than 3 images, it cannot fully cover `train`, `val`, and `test`; the script will warn and assign as reasonably as possible.
