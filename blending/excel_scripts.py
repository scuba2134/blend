import math
import pickle
from pathlib import Path
from typing import Any, Dict, Optional, Sequence,Iterable, Union

import numpy as np
import pandas as pd


def get_pi_data(pi_path: str = "./PI.pkl", format: str = "pickle") -> dict:
    """Load PI dictionary from a pickle file, then preprocess."""

    pi_file = Path(pi_path)
    if not pi_file.is_file():
        raise FileNotFoundError(f"PI data source not found: {pi_file.resolve()}")

    fmt = (format or "pickle").strip().lower()

    if fmt == "pickle":
        with open(pi_file, "rb") as f:
            PI = pickle.load(f)
    else:
        # Load sheet from Excel and render the PI dict
        try:
            PI_sheet = read_excel_table(pi_path, "PI", "A10")
            print(PI_sheet.head())
        except NameError as e:
            raise ValueError(
                "read_excel_table() is not available in the current environment."
            ) from e
        try:
            PI = render_PI(PI_sheet, ["Tank_1", "Tank_2", "RD_1", "RD_2"])
        except NameError as e:
            raise ValueError(
                "render_PI() is not available in the current environment."
            ) from e

    if not isinstance(PI, dict):
        raise TypeError("PI must be a dict after loading/rendering.")

    return PI_preprocessing(PI)


def PI_preprocessing(
    PI: Dict[str, pd.DataFrame], num_tanks: int | None = None
) -> Dict[str, dict]:
    """
    Split and clean a PI dict of DataFrames.

    First n/2 entries -> Tanks:
      {"RON": df[:,0:2], "MON": df[:,2:4], "RVP": df[:,4:6], "T50": df[:,6:8], "LEVEL": df[:,8:]}
    Second n/2 entries -> RunDowns:
      {"RON": df[:,0:2], "MON": df[:,2:4], "RVP": df[:,4:6], "T50": df[:,6:8], "FLOW": df[:,8:]}

    Cleaning for each slice:
      - First col is timestamp: to_datetime(errors="coerce")
      - All other cols must be numeric floats: to_numeric(errors="coerce")
      - Drop rows where timestamp is NaT OR any numeric col is NaN
      - Sort by timestamp **descending** (most recent → oldest)

    Args:
        PI: dict[str, pandas.DataFrame]
        num_tanks: number of tank entries at the start (default: len(PI)//2)

    Returns:
        dict[str, dict[str, pandas.DataFrame]]
    """
    if not isinstance(PI, dict):
        raise TypeError("PI must be a dict of pandas.DataFrame")

    def _clean_slice(df_slice: pd.DataFrame) -> pd.DataFrame:
        if df_slice.empty:
            return df_slice.copy()
        out = df_slice.copy()

        # 1) timestamp in first column
        ts_col = out.columns[0]
        out[ts_col] = pd.to_datetime(out[ts_col], errors="coerce")

        # 2) all other columns numeric
        numeric_cols = list(out.columns[1:])
        for c in numeric_cols:
            out[c] = pd.to_numeric(out[c], errors="coerce")

        # 3) drop bad rows
        out = out.dropna(subset=[ts_col] + numeric_cols)

        # 4) sort time: newest → oldest
        out = out.sort_values(by=ts_col, ascending=False, kind="mergesort").reset_index(
            drop=True
        )
        return out

    keys = list(PI.keys())
    n = len(keys)
    if num_tanks is None:
        num_tanks = n // 2

    out: Dict[str, dict] = {}

    # Tanks: first num_tanks entries
    for i, key in enumerate(keys[:num_tanks], start=1):
        df = PI[key]
        if not isinstance(df, pd.DataFrame):
            raise TypeError(f"PI['{key}'] must be a pandas.DataFrame")
        if df.shape[1] < 8:
            raise ValueError(
                f"PI['{key}'] must have at least 8 columns; got {df.shape[1]}"
            )
        out[f"Tank_{i}"] = {
            "RON": _clean_slice(df.iloc[:, 0:2]),
            "MON": _clean_slice(df.iloc[:, 2:4]),
            "RVP": _clean_slice(df.iloc[:, 4:6]),
            "T50": _clean_slice(df.iloc[:, 6:8]),
            "LEVEL": _clean_slice(df.iloc[:, 8:]),
        }

    # RunDowns: remaining entries
    for j, key in enumerate(keys[num_tanks:], start=1):
        df = PI[key]
        if not isinstance(df, pd.DataFrame):
            raise TypeError(f"PI['{key}'] must be a pandas.DataFrame")
        if df.shape[1] < 8:
            raise ValueError(
                f"PI['{key}'] must have at least 8 columns; got {df.shape[1]}"
            )
        out[f"RD_{j}"] = {
            "RON": _clean_slice(df.iloc[:, 0:2]),
            "MON": _clean_slice(df.iloc[:, 2:4]),
            "RVP": _clean_slice(df.iloc[:, 4:6]),
            "T50": _clean_slice(df.iloc[:, 6:8]),
            "FLOW": _clean_slice(df.iloc[:, 8:]),
        }

    return out


def read_excel_table(file_path, sheet_name, start_cell):
    # Convert Excel cell reference to row and column indices
    col_letter = "".join(filter(str.isalpha, start_cell)).upper()
    row_number = int("".join(filter(str.isdigit, start_cell)))

    # Convert column letter to zero-based index
    col_index = (
        sum(
            (ord(char) - ord("A") + 1) * (26**i)
            for i, char in enumerate(reversed(col_letter))
        )
        - 1
    )
    row_index = row_number - 1

    # Read the sheet using openpyxl engine
    df = pd.read_excel(file_path, sheet_name=sheet_name, header=None, engine="openpyxl")

    # Extract the table starting from the specified cell
    table = df.iloc[row_index:, col_index:]

    # Strip whitespace from all string cells
    table = table.apply(
        lambda col: col.map(lambda x: x.strip() if isinstance(x, str) else x)
    )

    # Replace empty strings with NaN
    table.replace("", pd.NA, inplace=True)

    # Drop rows where all values are NaN or NaT
    table = table.dropna(how="all")

    # Reset index
    table.reset_index(drop=True, inplace=True)

    # Use the first row as column names
    table.columns = table.iloc[0]
    table = table.iloc[1:].reset_index(drop=True)

    return table


def read_excel_cell(file_path, sheet_name, cell_ref):
    """
    Reads a specific cell from an Excel file.

    Parameters:
    - file_path: path to the Excel file
    - sheet_name: name of the sheet to read from
    - cell_ref: Excel-style cell reference (e.g., "B5")

    Returns:
    - The value in the specified cell
    """
    # Convert Excel cell reference to row and column indices
    import re

    col_letters = re.findall(r"[A-Z]+", cell_ref.upper())[0]
    row_number = int(re.findall(r"\d+", cell_ref)[0]) - 1  # Excel is 1-based

    # Convert column letters to index (e.g., A=0, B=1, ..., AA=26, etc.)
    col_number = (
        sum(
            (ord(char) - ord("A") + 1) * (26**i)
            for i, char in enumerate(reversed(col_letters))
        )
        - 1
    )

    # Read the sheet
    df = pd.read_excel(file_path, sheet_name=sheet_name, header=None)

    return df.iloc[row_number, col_number]


def render_PI(df, names):

    result = {}

    # Remove the first row
    df = df.iloc[1:].reset_index(drop=True)

    for i, name in enumerate(names):
        start = i * 13  # 12 columns + 1 blank
        end = start + 12
        block = df.iloc[:, start:end].copy()

        # Rename columns: 2k => 2k+1 + "_TimeStamp", 2k+1 => 2k+1
        new_columns = []
        for j in range(0, 12, 2):
            label = block.columns[j + 1]
            if pd.isna(label) or str(label).strip().lower() in ["nan", "nat", ""]:
                # Try to find next valid label
                for k in range(j + 2, 12):
                    next_label = block.columns[k]
                    if not pd.isna(next_label) and str(
                        next_label
                    ).strip().lower() not in ["nan", "nat", ""]:
                        label = next_label
                        break
                else:
                    label = f"Col{j}"  # fallback

            label = str(label).strip()
            new_columns.append(label + "_TimeStamp")
            new_columns.append(label)

        block.columns = new_columns
        result[name] = block

    return result


def aggregate_9_6_two(a, b) -> float:
    """Excel AGGREGATE(9,6, …) for two values: sum ignoring errors/invalids."""
    ERROR_TOKENS = {"#N/A", "#DIV/0!", "#VALUE!", "#REF!", "#NUM!", "#NAME?", "#NULL!"}

    def to_num(x):
        if x is None:
            return math.nan
        if isinstance(x, str) and x.strip() in ERROR_TOKENS:
            return math.nan
        try:
            return float(x)
        except Exception:
            return math.nan

    a, b = to_num(a), to_num(b)
    total = 0.0
    if not math.isnan(a):
        total += a
    if not math.isnan(b):
        total += b
    return total


def aggregate_4_6_two(a, b):
    ERROR = {"#N/A", "#DIV/0!", "#VALUE!", "#REF!", "#NUM!", "#NAME?", "#NULL!"}

    def to_num(x):
        if x is None:
            return math.nan
        if isinstance(x, str) and x.strip() in ERROR:
            return math.nan
        try:
            return float(x)
        except Exception:
            return math.nan

    a, b = to_num(a), to_num(b)
    vals = [v for v in (a, b) if not math.isnan(v)]
    return max(vals) if vals else None


def excel_like_lookup(pred_value: Any, df: pd.DataFrame) -> Any:
    """
    Excel-like exact match on the first column (key) returning the second column (value).
    - First column: datetime-like keys
    - Second column: values (any dtype)
    Returns 0 if pred_value is null, can't be parsed, df is invalid, or no match is found.
    """
    try:
        if df is None or df.shape[1] < 2 or pd.isna(pred_value):
            return 0

        key = pd.to_datetime(pred_value, errors="coerce")
        if pd.isna(key):
            return 0

        keys = pd.to_datetime(df.iloc[:, 0], errors="coerce")
        mask = keys == key
        if mask.any():
            return df.iloc[:, 1][mask].iloc[0]
        return 0
    except Exception:
        return 0


def excel_like_datetime_index(pred_value: Any, df: pd.DataFrame) -> pd.Timestamp:
    """
    Excel-like approximate datetime match using a 2-col DataFrame:
      - Column 0: datetime-like keys (searched)
      - Column 1: datetime-like values (returned)
    Returns the value at the last key <= pred_value, or Timestamp('1900-01-01') if not found/invalid.
    Does NOT modify `df`.
    """
    DEFAULT = pd.Timestamp("1900-01-01")
    try:
        if df is None or df.shape[1] < 2 or pd.isna(pred_value):
            return DEFAULT

        # Parse target
        pred = pd.to_datetime(pred_value, errors="coerce")
        if pd.isna(pred):
            return DEFAULT

        # Parse columns
        keys = pd.to_datetime(df.iloc[:, 0], errors="coerce")
        vals = pd.to_datetime(df.iloc[:, 1], errors="coerce")

        # Normalize tz: compare as naive UTC
        if pd.api.types.is_datetime64tz_dtype(keys):
            keys = keys.dt.tz_convert("UTC").dt.tz_localize(None)
        if pd.api.types.is_datetime64tz_dtype(vals):
            vals = vals.dt.tz_convert("UTC").dt.tz_localize(None)
        if pred.tzinfo is not None:
            pred = pred.tz_convert("UTC").tz_localize(None)

        # Keep valid pairs
        m = keys.notna() & vals.notna()
        if not m.any():
            return DEFAULT
        keys_v = keys[m]
        vals_v = vals[m]

        # Sort by key (stable for duplicates)
        order = keys_v.argsort(kind="mergesort")
        keys_sorted = keys_v.iloc[order].to_numpy(dtype="datetime64[ns]")
        vals_sorted = vals_v.iloc[order].reset_index(drop=True)

        # Rightmost key <= pred (Excel MATCH(...,1))
        target = np.datetime64(pred.to_datetime64())
        pos = np.searchsorted(keys_sorted, target, side="right") - 1
        if pos >= 0:
            return pd.Timestamp(vals_sorted.iloc[pos]).round("ns")
        return DEFAULT
    except Exception:
        return DEFAULT


def conditional_lookup(C10, C11, C12, D10, D11, D12, B10, B11):
    """
    Replicates Excel logic:
    IF(ABS(D10 - C10) < 1, SUMPRODUCT(C11:D11, C12:D12)/B11, HLOOKUP(B10, C10:D12, 3, 0))

    Parameters:
    - C10, D10: datetime values
    - C11, D11, C12, D12: numeric values
    - B10: lookup key (string or datetime)
    - B11: numeric denominator

    Returns:
    - Computed result based on condition
    """
    # Create lookup table
    lookup_table = pd.DataFrame(
        [[C10, D10], [C11, D11], [C12, D12]],
        columns=["C", "D"],
        index=["Row1", "Row2", "Row3"],
    )

    # Condition: difference in days < 1
    if abs((D10 - C10).total_seconds()) < 86400:
        return (C11 * C12 + D11 * D12) / B11
    else:
        try:
            # Simulate HLOOKUP: find B10 in first row and return value from third row
            col_index = lookup_table.loc["Row1"].tolist().index(B10)
            return lookup_table.iloc[2, col_index]
        except ValueError:
            return None


def _best_parse_header(h: Sequence) -> pd.Series:
    """Parse headers as datetime or numeric — pick whichever yields more valid values."""
    s = pd.Series(list(h))
    dt = pd.to_datetime(s, errors="coerce")
    num = pd.to_numeric(s, errors="coerce")
    if dt.notna().sum() >= num.notna().sum():
        return dt
    return num


def last_nonempty_in_latest_column(
    headers: Sequence[Any], data_block: pd.DataFrame, if_not_found: Any = None
) -> Any:
    """
    Python ≈ LOOKUP(2, 1/(XLOOKUP(MAX(headers), headers, data)<>""), XLOOKUP(...))
    - headers: 1D sequence aligned to data_block columns (e.g., tkRVP!BL2:BW2)
    - data_block: DataFrame with rows 5..2500 and columns BL..BW (same order/length as headers)
    - returns the last non-empty value in the column whose header is the MAX of 'headers'
    """
    if data_block is None or len(headers) == 0 or data_block.shape[1] != len(headers):
        return if_not_found

    # Find the "latest" column (MAX over headers, treating them as datetimes or numbers)
    h_parsed = _best_parse_header(headers)
    if h_parsed.notna().sum() == 0:
        return if_not_found
    # idx of the first occurrence of the maximum header (Excel XLOOKUP default)
    max_pos = h_parsed.idxmax(skipna=True)

    # Get that column from data_block
    col = data_block.iloc[:, int(max_pos)]

    # Excel <> "" means: treat empty-string as empty; also ignore blanks/NaN
    mask = col.notna() & (col.astype(str) != "")
    if not mask.any():
        return if_not_found

    # Return the last non-empty item
    return col[mask].iloc[-1]


def _coerce_num(x) -> Optional[float]:
    v = pd.to_numeric(x, errors="coerce")
    return float(v) if pd.notna(v) else None


def _coerce_dt(x) -> Optional[pd.Timestamp]:
    v = pd.to_datetime(x, errors="coerce")
    return v if not pd.isna(v) else None


def _excelish_equal(a: Any, b: Any) -> bool:
    # Try numeric equality
    an, bn = _coerce_num(a), _coerce_num(b)
    if an is not None and bn is not None:
        return an == bn
    # Try datetime equality
    ad, bd = _coerce_dt(a), _coerce_dt(b)
    if ad is not None and bd is not None:
        # compare as naive UTC to avoid tz surprises
        if ad.tzinfo is not None:
            ad = ad.tz_convert("UTC").tz_localize(None)
        if bd.tzinfo is not None:
            bd = bd.tz_convert("UTC").tz_localize(None)
        return ad == bd
    # Fallback to string equality
    return str(a) == str(b)


def if_sumproduct_or_vlookup(C15, C16, D15, D16, D17, B17, B15, B16):
    """
    Python ≈ IF(ABS(C15-C16)<1, SUMPRODUCT(C15:C16, D15:D16)/D17, VLOOKUP(B17, B15:C16, 2, 0))

    Returns:
      - (C15*D15 + C16*D16)/D17  if |C15 - C16| < 1 (numeric) OR |C15_date - C16_date| < 1 day (datetime)
      - C15 if B17==B15 (exact), C16 if B17==B16 (exact)
      - None if no VLOOKUP match or division by zero / invalid inputs in the sumproduct branch
    """
    # Branch condition: prefer numeric diff; if not numeric, try datetime "days" diff
    c15n, c16n = _coerce_num(C15), _coerce_num(C16)
    if c15n is not None and c16n is not None:
        cond = abs(c15n - c16n) < 1
    else:
        c15d, c16d = _coerce_dt(C15), _coerce_dt(C16)
        if c15d is not None and c16d is not None:
            cond = abs((c16d - c15d).total_seconds()) < 86400  # 1 day
        else:
            cond = False  # can't compare -> take VLOOKUP branch

    if cond:
        # SUMPRODUCT(C, D)/D17
        d15n, d16n, d17n = _coerce_num(D15), _coerce_num(D16), _coerce_num(D17)
        if None in (c15n, c16n, d15n, d16n, d17n) or d17n == 0:
            return None
        return (c15n * d15n + c16n * d16n) / d17n

    # VLOOKUP(B17, B15:C16, 2, 0) — exact
    if _excelish_equal(B17, B15):
        return C15
    if _excelish_equal(B17, B16):
        return C16
    return None


def _mid11_to_dt(x):
    return pd.to_datetime(str(x)[:11], errors="coerce")


# ----- EXACT MATCH on MID(...,1,11)*1 -----
def xlookup_mid11_exact_base(
    pred_value: Any, df: pd.DataFrame, if_not_found: Any = 0
) -> Any:
    """
    Excel: XLOOKUP(MID(pred,1,11)*1, MID(col0,1,11)*1, col1, , 0)
    - df: 2 cols [lookup, return]
    """
    try:
        if df is None or df.shape[1] < 2 or pd.isna(pred_value):
            return if_not_found

        pred_key = _mid11_to_dt(pred_value)
        if pd.isna(pred_key):
            return if_not_found

        keys = _mid11_to_dt(df.iloc[:, 0].astype(str).str.slice(0, 11))
        mask = keys == pred_key
        if mask.any():
            return df.loc[mask, df.columns[1]].iloc[0]
        return if_not_found
    except Exception:
        return if_not_found


# ----- NEXT LARGER on MID(...,1,11)*1 (reuses your approx func) -----
def xlookup_mid11_nextlarger(pred_value, df, if_not_found=0):
    try:
        if df is None or df.shape[1] < 2 or pd.isna(pred_value):
            return if_not_found

        pred_key = _mid11_to_dt(pred_value)
        if pd.isna(pred_key):
            return if_not_found

        df_mod = df.copy()
        df_mod.iloc[:, 0] = _mid11_to_dt(df_mod.iloc[:, 0].astype(str).str.slice(0, 11))

        # Reuse your excel_like_datetime_index to get the matched KEY (last <= pred)
        matched_key = excel_like_datetime_index(
            pred_key, df_mod[[df_mod.columns[0], df_mod.columns[0]]]
        )
        if pd.isna(matched_key) or matched_key == pd.Timestamp("1900-01-01"):
            return if_not_found

        hit = df_mod.iloc[:, 0] == matched_key
        if hit.any():
            return df.loc[hit, df.columns[1]].iloc[0]
        return if_not_found
    except Exception:
        return if_not_found


def xlookup_mid11_nextlarger_numeric(pred_value, df, if_not_found=0):
    """
    Python ≈ IFERROR(XLOOKUP(MID(pred,1,11)*1, MID(col0,1,11)*1, col1, , 1)*1, 0)
    - df: 2-col DataFrame -> [lookup_col (PI!E...), return_col (PI!F...)]
    - match_mode=1 (approx): last key <= pred
    - returns numeric or if_not_found (default 0)
    """
    try:
        if df is None or df.shape[1] < 2 or pd.isna(pred_value):
            return if_not_found

        # Coerce MID(...,1,11)*1 to datetime
        pred_key = pd.to_datetime(str(pred_value)[:11], errors="coerce")
        if pd.isna(pred_key):
            return if_not_found

        df_mod = df.copy()
        df_mod.iloc[:, 0] = pd.to_datetime(
            df_mod.iloc[:, 0].astype(str).str.slice(0, 11), errors="coerce"
        )

        # Reuse your approx matcher to get the matched KEY (last <= pred_key)
        matched_key = excel_like_datetime_index(
            pred_key, df_mod[[df_mod.columns[0], df_mod.columns[0]]]
        )
        if pd.isna(matched_key) or matched_key == pd.Timestamp("1900-01-01"):
            return if_not_found

        # Fetch corresponding value from the original df, then coerce to number (*1)
        hit = df_mod.iloc[:, 0] == matched_key
        if not hit.any():
            return if_not_found
        val = df.loc[hit, df.columns[1]].iloc[0]
        num = pd.to_numeric(val, errors="coerce")
        return float(num) if pd.notna(num) else if_not_found
    except Exception:
        return if_not_found


# ----- NUMERIC wrapper (no recursion) -----
def xlookup_mid11_numeric(pred_value, df, if_not_found=0):
    val = xlookup_mid11_exact_base(pred_value, df, if_not_found=if_not_found)
    num = pd.to_numeric(val, errors="coerce")
    return float(num) if pd.notna(num) else if_not_found


def filter_by_mid11(df: pd.DataFrame, D3, D4) -> pd.DataFrame:

    ai = pd.to_datetime(df.iloc[:, 0], errors="coerce")

    # Parse D3 and D4 to timestamps
    D3_ts = pd.to_datetime(D3, errors="coerce")
    D4_ts = pd.to_datetime(D4, errors="coerce")

    # If either boundary is invalid, return empty selection of AI and AL
    if pd.isna(D3_ts) or pd.isna(D4_ts):
        return df.iloc[0:0, [0, 3]]

    # Normalize tz if any inputs are timezone-aware
    # Convert AI, D3, D4 to UTC and drop tz info to compare safely
    if (
        getattr(ai.dt, "tz", None) is not None
        or getattr(D3_ts, "tz", None) is not None
        or getattr(D4_ts, "tz", None) is not None
    ):
        if ai.dt.tz is None:
            ai = ai.dt.tz_localize("UTC")
        else:
            ai = ai.dt.tz_convert("UTC")
        D3_ts = (
            D3_ts.tz_localize("UTC") if D3_ts.tz is None else D3_ts.tz_convert("UTC")
        )
        D4_ts = (
            D4_ts.tz_localize("UTC") if D4_ts.tz is None else D4_ts.tz_convert("UTC")
        )
        # Compare as naive after normalizing to the same tz
        ai = ai.dt.tz_localize(None)
        D3_ts = D3_ts.tz_localize(None)
        D4_ts = D4_ts.tz_localize(None)

    # Apply the window: (AI > D4) & (AI <= D3 + 30 minutes)
    upper_inclusive = D3_ts + pd.Timedelta(minutes=30)
    mask = (ai > D4_ts) & (ai <= upper_inclusive)

    # Keep only the 1st and 4th columns (AI and AL), preserving order

    sorted_idx = ai[mask].sort_values(ascending=True).index
    return df.loc[sorted_idx, df.columns[[0, 3]]].reset_index(drop=True)


def filter_by_time_window(df: pd.DataFrame, D3, D4) -> pd.DataFrame:

    # Parse the single column to datetime; invalids become NaT (and will be excluded)
    I_col = pd.to_datetime(df.iloc[:, 0], errors="coerce")

    # Parse bounds
    D3_ts = pd.to_datetime(D3, errors="coerce")
    D4_ts = pd.to_datetime(D4, errors="coerce")

    # If either bound is invalid, return empty df with same column(s)
    if pd.isna(D3_ts) or pd.isna(D4_ts):
        return df.iloc[0:0].copy()

    # Handle timezone-aware inputs: normalize to UTC and compare as naive
    if (
        getattr(I_col.dt, "tz", None) is not None
        or getattr(D3_ts, "tz", None) is not None
        or getattr(D4_ts, "tz", None) is not None
    ):
        # Column
        I_col = (
            I_col.dt.tz_localize("UTC")
            if I_col.dt.tz is None
            else I_col.dt.tz_convert("UTC")
        ).dt.tz_localize(None)
        # Bounds
        D3_ts = (
            D3_ts.tz_localize("UTC") if D3_ts.tz is None else D3_ts.tz_convert("UTC")
        ).tz_localize(None)
        D4_ts = (
            D4_ts.tz_localize("UTC") if D4_ts.tz is None else D4_ts.tz_convert("UTC")
        ).tz_localize(None)

    # Apply window: I_col > D4  and  I_col <= D3 + 30 minutes (1/48 day)
    upper_inclusive = D3_ts + pd.Timedelta(minutes=30)
    mask = (I_col > D4_ts) & (I_col <= upper_inclusive)

    # Return only the original single column, filtered; keep original column name

    out = df.loc[mask].copy()
    out = out.sort_values(by=out.columns[0], ascending=True)
    return out


def filter_pi_ai(
    ai_timestamps: Iterable[Union[str, pd.Timestamp]], 
    start_ts: Union[str, pd.Timestamp], 
    end_ts: Union[str, pd.Timestamp], 
    extra_minutes: int = 30
) -> pd.Series:
    
    s = pd.to_datetime(pd.Series(list(ai_timestamps)), errors="coerce")
    start = pd.to_datetime(start_ts, errors="coerce")
    end = pd.to_datetime(end_ts, errors="coerce")
    mask = (s > start) & (s <= end + pd.Timedelta(minutes=extra_minutes))
    return s[mask].reset_index(drop=True)



def to_excel_serial(ts: pd.Series) -> pd.Series:
    """Convert pandas datetimes to Excel serial date numbers (Windows)."""
    base = pd.Timestamp("1899-12-30")
    return (pd.to_datetime(ts) - base) / pd.Timedelta(days=1)


_EXCEL_EPOCH = pd.Timestamp("1899-12-30")

def _excel_serial(ts: pd.Series) -> pd.Series:
    ts = pd.to_datetime(ts, errors="coerce")
    return (ts - _EXCEL_EPOCH) / pd.Timedelta(days=1)

def compute_rdpred_by_index(
    df_z: pd.DataFrame,
    df_slopes: pd.DataFrame,
    row_selector,
    *,
    threshold_col: str = "X",     # column in df_slopes holding the threshold timestamp
    truncate_to_minutes: bool = True,
    default_days: int = 1         # fallback threshold = first Timestamp + 1 day
) -> pd.Series:
    """
    Excel-equivalent of:
        IF(J >= threshold, NA(), L*J + K)
    where L*J uses Excel-serial(J).

    • df_z columns: 'Timestamp' (J), 'Slope' (L), 'Intercept' (K)
    • row_selector: which row in df_slopes to take the threshold from.
        - If int → positional (0-based): df_slopes.iloc[row_selector, threshold_col]
        - Else → label-based: df_slopes.loc[row_selector, threshold_col]
    """
    # Timestamps from df_z (J)
    ts = pd.to_datetime(df_z["Timestamp"], errors="coerce")
    pre = "Z" + str(row_selector) + "_"
    if truncate_to_minutes:
        ts = ts.dt.floor("min")

    # Pull threshold from df_slopes via row_selector
    thr = pd.NaT
    try:
        if isinstance(row_selector, (int, np.integer)):
            value = df_slopes.iloc[int(row_selector)+1][threshold_col]
        else:
            value = df_slopes.loc[row_selector+1, threshold_col]
        if isinstance(value, pd.Series):  # multiple matches → take first
            value = value.iloc[0]
        thr = pd.to_datetime(value, errors="coerce")
    except Exception:
        pass  # keep NaT → will use fallback

    # Fallback: first valid ts + default_days
    if pd.isna(thr):
        vts = ts.dropna()
        thr = (vts.iloc[0] + pd.Timedelta(days=default_days)) if not vts.empty else pd.NaT

    if truncate_to_minutes and pd.notna(thr):
        thr = thr.floor("min")

    # If J >= threshold → NA(); else L*J + K
    cond = (ts >= thr) if pd.notna(thr) else pd.Series(False, index=df_z.index)
    y = df_z[pre+"SLO"].astype(float) * _excel_serial(ts) + df_z[pre+"INTER"].astype(float)

    out = y.mask(cond, np.nan)
    out.name = "RDPred"
    return out