"""CSV dataset loading helpers with validation and clear error reporting."""

from pathlib import Path
from typing import Dict

import pandas as pd

from config.settings import DATASET_FILENAMES, PROCESSED_DATA_DIR, RAW_DATA_DIR, REFERENCE_DATA_DIR
from src.utils.logger import get_logger

logger = get_logger(__name__)


def load_dataset(name: str, source: str = "raw", base_dir: Path | None = None) -> pd.DataFrame:
    """Load a single manufacturing dataset from disk.

    Args:
        name: Logical dataset name (e.g., ``"production"``, ``"factories"``).
        source: One of ``"raw"``, ``"processed"``, or ``"reference"``.
        base_dir: Optional directory override, useful in tests.

    Returns:
        Loaded DataFrame.
    """
    if name not in DATASET_FILENAMES:
        valid = ", ".join(sorted(DATASET_FILENAMES))
        raise ValueError(f"Unknown dataset '{name}'. Expected one of: {valid}")

    source_dirs = {
        "raw": RAW_DATA_DIR,
        "processed": PROCESSED_DATA_DIR,
        "reference": REFERENCE_DATA_DIR,
    }
    if base_dir is None:
        if source not in source_dirs:
            raise ValueError(f"Invalid source '{source}'. Must be 'raw', 'processed', or 'reference'.")
        target_dir = source_dirs[source]
    else:
        target_dir = base_dir

    file_path = target_dir / DATASET_FILENAMES[name]
    if not file_path.exists():
        msg = f"Dataset file not found: {file_path}. Run dataset generation first."
        logger.error(msg)
        raise FileNotFoundError(msg)

    try:
        # Keep raw reads uncoerced so type corruption (e.g. 'INVALID_NUM') stays visible for audits
        read_kwargs = {"low_memory": False}
        if source == "raw":
            read_kwargs["keep_default_na"] = True
        df = pd.read_csv(file_path, **read_kwargs)
    except pd.errors.EmptyDataError as exc:
        msg = f"Dataset file is empty: {file_path}"
        logger.error(msg)
        raise ValueError(msg) from exc
    except Exception as exc:
        msg = f"Failed reading CSV '{file_path}': {exc}"
        logger.error(msg)
        raise RuntimeError(msg) from exc

    logger.info("Loaded %s (%s): %d rows x %d columns", name, source, len(df), df.shape[1])
    return df


def load_all_datasets(source: str = "raw") -> Dict[str, pd.DataFrame]:
    """Load all five manufacturing datasets for a given layer."""
    return {name: load_dataset(name, source=source) for name in DATASET_FILENAMES}
