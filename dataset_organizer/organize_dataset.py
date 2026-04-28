#!/usr/bin/env python3
"""Organize an image classification dataset into train/val/test splits."""

from __future__ import annotations

import argparse
import csv
import logging
import math
import random
import shutil
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple


SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
SPLIT_NAMES = ("train", "val", "test")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Organize image classification datasets into train/val/test splits."
    )
    parser.add_argument("--input_dir", required=True, help="Path to the input dataset directory.")
    parser.add_argument("--output_dir", required=True, help="Path to the output dataset directory.")
    parser.add_argument(
        "--train_ratio",
        type=float,
        default=0.7,
        help="Training split ratio. Default: 0.7",
    )
    parser.add_argument(
        "--val_ratio",
        type=float,
        default=0.15,
        help="Validation split ratio. Default: 0.15",
    )
    parser.add_argument(
        "--test_ratio",
        type=float,
        default=0.15,
        help="Test split ratio. Default: 0.15",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducible splitting. Default: 42",
    )
    return parser.parse_args()


def configure_logging() -> None:
    """Configure simple console logging."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


def validate_inputs(
    input_dir: Path,
    train_ratio: float,
    val_ratio: float,
    test_ratio: float,
) -> None:
    """Validate user inputs before processing."""
    if not input_dir.exists() or not input_dir.is_dir():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")

    total_ratio = train_ratio + val_ratio + test_ratio
    if not math.isclose(total_ratio, 1.0, rel_tol=1e-9, abs_tol=1e-9):
        raise ValueError(
            "Split ratios must add up to 1.0. "
            f"Received train={train_ratio}, val={val_ratio}, test={test_ratio}."
        )


def find_class_images(input_dir: Path) -> Dict[str, List[Path]]:
    """Scan the dataset and return image files grouped by class name."""
    class_to_images: Dict[str, List[Path]] = {}

    for class_dir in sorted(path for path in input_dir.iterdir() if path.is_dir()):
        images = sorted(
            path
            for path in class_dir.iterdir()
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
        )

        if not images:
            logging.warning("Skipping class '%s': no supported images found.", class_dir.name)
            continue

        class_to_images[class_dir.name] = images

    return class_to_images


def allocate_split_counts(
    total_images: int,
    train_ratio: float,
    val_ratio: float,
    test_ratio: float,
) -> Dict[str, int]:
    """Allocate per-class image counts while ensuring each split gets at least one image when possible."""
    if total_images <= 0:
        return {split: 0 for split in SPLIT_NAMES}

    if total_images == 1:
        return {"train": 1, "val": 0, "test": 0}

    if total_images == 2:
        return {"train": 1, "val": 1, "test": 0}

    ratios = {"train": train_ratio, "val": val_ratio, "test": test_ratio}
    raw_counts = {split: total_images * ratio for split, ratio in ratios.items()}
    counts = {split: max(1, int(math.floor(raw_counts[split]))) for split in SPLIT_NAMES}

    assigned = sum(counts.values())

    if assigned > total_images:
        overflow = assigned - total_images
        reducible = sorted(
            SPLIT_NAMES,
            key=lambda split: (raw_counts[split] - counts[split], ratios[split]),
        )
        for split in reducible:
            if overflow == 0:
                break
            if counts[split] > 1:
                counts[split] -= 1
                overflow -= 1

    elif assigned < total_images:
        remainder = total_images - assigned
        expandable = sorted(
            SPLIT_NAMES,
            key=lambda split: (raw_counts[split] - math.floor(raw_counts[split]), ratios[split]),
            reverse=True,
        )
        for index in range(remainder):
            split = expandable[index % len(expandable)]
            counts[split] += 1

    return counts


def split_images_for_class(
    images: Sequence[Path],
    label: str,
    rng: random.Random,
    train_ratio: float,
    val_ratio: float,
    test_ratio: float,
) -> Dict[str, List[Path]]:
    """Randomly split images for a single class."""
    shuffled_images = list(images)
    rng.shuffle(shuffled_images)

    if len(shuffled_images) < 3:
        logging.warning(
            "Class '%s' has only %d image(s); it cannot cover train/val/test simultaneously.",
            label,
            len(shuffled_images),
        )

    counts = allocate_split_counts(len(shuffled_images), train_ratio, val_ratio, test_ratio)
    split_mapping: Dict[str, List[Path]] = {}
    start_index = 0

    for split in SPLIT_NAMES:
        end_index = start_index + counts[split]
        split_mapping[split] = shuffled_images[start_index:end_index]
        start_index = end_index

    return split_mapping


def ensure_output_directories(output_dir: Path, labels: Iterable[str]) -> None:
    """Create the output directories if they do not already exist."""
    output_dir.mkdir(parents=True, exist_ok=True)
    for split in SPLIT_NAMES:
        for label in labels:
            (output_dir / split / label).mkdir(parents=True, exist_ok=True)


def copy_and_collect_metadata(
    split_assignments: Dict[str, Dict[str, List[Path]]],
    output_dir: Path,
) -> Tuple[List[Dict[str, str]], Dict[str, int]]:
    """Copy files into the split folders and collect metadata rows."""
    metadata_rows: List[Dict[str, str]] = []
    split_counts = {split: 0 for split in SPLIT_NAMES}

    for label, split_mapping in split_assignments.items():
        for split, image_paths in split_mapping.items():
            for image_path in image_paths:
                destination_path = output_dir / split / label / image_path.name
                shutil.copy2(image_path, destination_path)
                metadata_rows.append(
                    {
                        "original_path": str(image_path.resolve()),
                        "new_path": str(destination_path.resolve()),
                        "label": label,
                        "split": split,
                    }
                )
                split_counts[split] += 1

    return metadata_rows, split_counts


def write_metadata_csv(metadata_rows: Sequence[Dict[str, str]], metadata_path: Path) -> None:
    """Write metadata rows to a CSV file."""
    with metadata_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=["original_path", "new_path", "label", "split"],
        )
        writer.writeheader()
        writer.writerows(metadata_rows)


def main() -> None:
    """Entry point for the dataset organizer."""
    configure_logging()
    args = parse_args()

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)

    try:
        validate_inputs(input_dir, args.train_ratio, args.val_ratio, args.test_ratio)
    except (FileNotFoundError, ValueError) as exc:
        logging.error("%s", exc)
        raise SystemExit(1) from exc

    class_to_images = find_class_images(input_dir)
    logging.info("Discovered %d classes.", len(class_to_images))

    if not class_to_images:
        logging.warning("No valid classes found. Nothing to organize.")
        return

    for label, images in class_to_images.items():
        logging.info("Class '%s': %d image(s).", label, len(images))

    ensure_output_directories(output_dir, class_to_images.keys())

    rng = random.Random(args.seed)
    split_assignments = {
        label: split_images_for_class(
            images,
            label,
            rng,
            args.train_ratio,
            args.val_ratio,
            args.test_ratio,
        )
        for label, images in class_to_images.items()
    }

    metadata_rows, split_counts = copy_and_collect_metadata(split_assignments, output_dir)
    metadata_path = output_dir / "metadata.csv"
    write_metadata_csv(metadata_rows, metadata_path)

    for split in SPLIT_NAMES:
        logging.info("Split '%s': %d image(s).", split, split_counts[split])

    logging.info("Saved metadata CSV to: %s", metadata_path.resolve())


if __name__ == "__main__":
    main()
