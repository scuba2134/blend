from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pandas as pd

from blending.core.compute_zones import build_Z_TK_dict


@dataclass(frozen=True)
class InferentialComputation:
    inferential: str
    true_point: pd.DataFrame
    true_time: pd.Timestamp
    z0: float
    df_rd: pd.DataFrame
    prev_two: pd.DataFrame
    df_rd_series: pd.DataFrame
    current_time: str
    zn_tk_dict: dict[str, pd.DataFrame]
    zn_table: pd.DataFrame


def _coerce_timestamp(value: Any) -> pd.Timestamp:
    # Pandas Timestamp is the shared “currency” in compute_zones.
    return pd.to_datetime(value)


def prepare_inferential_computation(
    *,
    pi: dict,
    inferential: str,
    true_point: pd.DataFrame,
    tank_key: str = "Tank_1",
    rd_key: str = "RD_1",
) -> InferentialComputation:
    """Prepare all inputs needed by predictor + plots.

    Mirrors the notebook logic but makes it reusable for Trends.

    Parameters
    ----------
    pi:
        The PI object returned by get_pi_data(profile). Expected to contain
        pi[tank_key][inferential] and pi[rd_key][inferential].
    inferential:
        One of the inferential tags (e.g., RON/MON/RVP/T50).
    true_point:
        DataFrame with at least one row from pi[tank_key][inferential].
        The first row is used.
    tank_key, rd_key:
        Which tank / rundown to use.
    """

    if true_point is None or len(true_point) == 0:
        raise ValueError("true_point must contain at least one row")

    ts_col = f"{inferential}_TimeStamp"
    if ts_col not in true_point.columns:
        raise KeyError(f"Missing column '{ts_col}' in true_point")
    if inferential not in true_point.columns:
        raise KeyError(f"Missing column '{inferential}' in true_point")

    true_time = _coerce_timestamp(true_point[ts_col].iloc[0])
    z0 = float(true_point[inferential].iloc[0])

    df_rd = pi[rd_key][inferential]
    if not isinstance(df_rd, pd.DataFrame):
        raise TypeError(f"pi[{rd_key!r}][{inferential!r}] must be a DataFrame")

    if ts_col not in df_rd.columns:
        raise KeyError(f"Missing column '{ts_col}' in pi[{rd_key!r}][{inferential!r}]")

    prev_two = (
        df_rd.loc[df_rd[ts_col] < true_time]
        .head(2)
        .reset_index(drop=True)
    )

    if prev_two.empty:
        min_start = df_rd[ts_col].min()
    else:
        min_start = prev_two[ts_col].min()

    df_rd_series = (
        df_rd.loc[df_rd[ts_col] >= min_start]
        .sort_values(ts_col)
        .reset_index(drop=True)
    )

    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    zn_tk_dict, zn_table = build_Z_TK_dict(
        df_rd_series,
        pi,
        true_time,
        z0,
        inferential=inferential,
        custom_time=current_time,
        tank_key=tank_key,
        rd_key=rd_key,
    )

    return InferentialComputation(
        inferential=inferential,
        true_point=true_point,
        true_time=true_time,
        z0=z0,
        df_rd=df_rd,
        prev_two=prev_two,
        df_rd_series=df_rd_series,
        current_time=current_time,
        zn_tk_dict=zn_tk_dict,
        zn_table=zn_table,
    )
