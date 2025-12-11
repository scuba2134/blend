from __future__ import annotations

import pickle
from pathlib import Path
from typing import Dict, Sequence

import pandas as pd
import json
from typing import Any, List, Optional

_BASE_DIR = Path(__file__).resolve().parent
_PACKAGE_ROOT = _BASE_DIR.parent
_PROJECT_ROOT = _PACKAGE_ROOT.parent

_CANDIDATE_DATA_DIRS = [
    _PACKAGE_ROOT / "Data",
    _PROJECT_ROOT / "Data",
]

DEFAULT_DATA_DIR = next(
    (p for p in _CANDIDATE_DATA_DIRS if p.is_dir()),
    _CANDIDATE_DATA_DIRS[-1],
)
DEFAULT_PROFILE_PATH = DEFAULT_DATA_DIR / "data_profile.json"



# =========================================
# Profile-driven Data loader
# =========================================
def load_data_profile(profile_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """
    Load the data profile JSON (array of datasets) from the Data folder.
    """
    path = Path(profile_path) if profile_path else DEFAULT_PROFILE_PATH
    if not path.is_file():
        raise FileNotFoundError(
            f"Data profile not found at {path}. "
            f"Tried default Data directories: {_CANDIDATE_DATA_DIRS}"
        )
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("Data profile must be a list of dataset descriptors.")
    return data




def get_pi_data(
    pi_path: str | Path | Dict[str, Any] | None = None,
    format: str = "pickle",
) -> Dict[str, dict]:
    elements: Sequence[str] | None = None
    inferentials: Sequence[str] | None = None

    if isinstance(pi_path, dict):
        profile = pi_path
        filename = profile.get("filename")
        if not filename:
            raise KeyError("Profile dict must contain a 'filename' key")

        elements = profile.get("elements") or ["Tank_1", "Tank_2", "RD_1", "RD_2"]
        inferentials = profile.get("inferentials")

        pi_file = Path(str(filename))
        if not pi_file.is_absolute():
            pi_file = DEFAULT_DATA_DIR / pi_file

        ext = pi_file.suffix.lower()
        if ext in {".pkl", ".pickle"}:
            fmt = "pickle"
        elif ext in {".xlsx", ".xls"}:
            fmt = "excel"
        else:
            fmt = (format or "pickle").strip().lower()
    else:
        if pi_path is None:
            pi_file = DEFAULT_DATA_DIR / "PI.pkl"
        else:
            pi_file = Path(pi_path)
        fmt = (format or "pickle").strip().lower()
        elements = ["Tank_1", "Tank_2", "RD_1", "RD_2"]

    if not pi_file.is_file():
        raise FileNotFoundError(f"PI data source not found: {pi_file.resolve()}")

    if fmt == "pickle":
        with open(pi_file, "rb") as f:
            pi = pickle.load(f)
    elif fmt in {"excel", "xlsx", "xls", "excel"}:
        pi_sheet = read_excel_table(pi_file, "PI", "A10")
        pi = render_PI(pi_sheet, elements or ["Tank_1", "Tank_2", "RD_1", "RD_2"])
    else:
        raise ValueError(f"Unsupported format: {format!r}")

    if not isinstance(pi, dict):
        raise TypeError("PI must be a dict after loading/rendering.")

    return PI_preprocessing(pi, inferentials=inferentials)

def PI_preprocessing(
    PI: Dict[str, pd.DataFrame],
    inferentials: Sequence[str] | None = None,
    num_tanks: int | None = None,
) -> Dict[str, dict]:
    if not isinstance(PI, dict):
        raise TypeError("PI must be a dict of pandas.DataFrame")

    def _clean_slice(df_slice: pd.DataFrame) -> pd.DataFrame:
        if df_slice.empty:
            return df_slice.copy()

        out = df_slice.copy()
        ts_col = out.columns[0]
        out[ts_col] = pd.to_datetime(out[ts_col], errors="coerce")

        numeric_cols = list(out.columns[1:])
        for c in numeric_cols:
            out[c] = pd.to_numeric(out[c], errors="coerce")

        out = out.dropna(subset=[ts_col] + numeric_cols)
        out = out.sort_values(by=ts_col, ascending=False, kind="mergesort").reset_index(
            drop=True
        )
        return out

    def _extract_pair(df: pd.DataFrame, label: str) -> pd.DataFrame:
        ts_col = f"{label}_TimeStamp"
        if ts_col not in df.columns:
            matches = [
                c
                for c in df.columns
                if str(c).startswith(label) and "time" in str(c).lower()
            ]
            if matches:
                ts_col = matches[0]
            else:
                raise KeyError(f"Timestamp column for '{label}' not found")

        val_col = label
        if val_col not in df.columns:
            matches = [
                c for c in df.columns if str(c).strip().upper() == label.upper()
            ]
            if matches:
                val_col = matches[0]
            else:
                raise KeyError(f"Value column for '{label}' not found")

        return _clean_slice(df[[ts_col, val_col]])

    if inferentials is None:
        inferentials = ["RON", "MON", "RVP"]

    inferentials = list(inferentials)

    keys = list(PI.keys())
    n = len(keys)
    if num_tanks is None:
        num_tanks = n // 2

    out: Dict[str, dict] = {}

    # Tanks
    for i, key in enumerate(keys[:num_tanks], start=1):
        df = PI[key]
        if not isinstance(df, pd.DataFrame):
            raise TypeError(f"PI['{key}'] must be a pandas.DataFrame")

        tank_dict: Dict[str, pd.DataFrame] = {}
        for label in inferentials:
            if label == "FLOW":
                continue
            tank_dict[label] = _extract_pair(df, label)

        # LEVEL is "the last block": columns from index 8 onward
        if df.shape[1] > 8:
            tank_dict["LEVEL"] = _clean_slice(df.iloc[:, 8:])

        out[f"Tank_{i}"] = tank_dict

    # RunDowns
    for j, key in enumerate(keys[num_tanks:], start=1):
        df = PI[key]
        if not isinstance(df, pd.DataFrame):
            raise TypeError(f"PI['{key}'] must be a pandas.DataFrame")

        rd_dict: Dict[str, pd.DataFrame] = {}
        for label in inferentials:
            if label == "LEVEL":
                continue
            rd_dict[label] = _extract_pair(df, label)

        # FLOW is also "the last block"
        if df.shape[1] > 8:
            rd_dict["FLOW"] = _clean_slice(df.iloc[:, 8:])
        else:
            raise ValueError(
                f"PI['{key}'] must have a FLOW block starting at column index 8; "
                f"got {df.shape[1]} columns"
            )

        out[f"RD_{j}"] = rd_dict

    return out

def read_excel_table(
    file_path: str | Path,
    sheet_name: str,
    start_cell: str,
) -> pd.DataFrame:
    col_letter = "".join(filter(str.isalpha, start_cell)).upper()
    row_number = int("".join(filter(str.isdigit, start_cell)))

    col_index = (
        sum(
            (ord(char) - ord("A") + 1) * (26**i)
            for i, char in enumerate(reversed(col_letter))
        )
        - 1
    )
    row_index = row_number - 1

    df = pd.read_excel(file_path, sheet_name=sheet_name, header=None, engine="openpyxl")
    table = df.iloc[row_index:, col_index:]

    table = table.apply(
        lambda col: col.map(lambda x: x.strip() if isinstance(x, str) else x)
    )

    table.replace("", pd.NA, inplace=True)
    table = table.dropna(how="all")
    table.reset_index(drop=True, inplace=True)

    table.columns = table.iloc[0]
    table = table.iloc[1:].reset_index(drop=True)

    return table


def render_PI(df: pd.DataFrame, names: Sequence[str]) -> Dict[str, pd.DataFrame]:
    result: Dict[str, pd.DataFrame] = {}

    df = df.iloc[1:].reset_index(drop=True)

    for i, name in enumerate(names):
        start = i * 13
        end = start + 12
        block = df.iloc[:, start:end].copy()
        new_columns: list[str] = []

        for j in range(0, 12, 2):
            label = block.columns[j + 1]
            if pd.isna(label) or str(label).strip().lower() in {"nan", "nat", ""}:
                for k in range(j + 2, 12):
                    next_label = block.columns[k]
                    if not pd.isna(next_label) and str(
                        next_label
                    ).strip().lower() not in {"nan", "nat", ""}:
                        label = next_label
                        break
                else:
                    label = f"Col{j}"

            label_str = str(label).strip()
            new_columns.append(label_str + "_TimeStamp")
            new_columns.append(label_str)

        block.columns = new_columns
        result[name] = block

    return result
