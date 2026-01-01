import pandas as pd
import numpy as np
from typing import Union
from blending.core.linear_fit import line_from_two_points_and_predict
from blending.core.helpers import time_filter_df

def compute_Z(
    TVol: Union[pd.Series, list],
    RD_vol: Union[pd.Series, list],
    rd_inf: Union[pd.Series, list],
    Z1_initial: float
) -> pd.Series:
    """
    Compute Z1[t] over time using the recurrence:

        Z1[t] = (TVol[t-1]*Z1[t-1] + RD_vol[t]*rd_inf[t]) / (TVol[t-1] + RD_vol[t])

    Parameters
    ----------
    TVol : Series or array-like
        Total volume at each time step (length N).
    RD_vol : Series or array-like
        New RD volume at each time step (length N).
    rd_inf : Series or array-like
        RD_inf value at each time step (length N).
    Z1_initial : float
        Initial value Z1[0].

    Returns
    -------
    Z1 : pd.Series
        Series of Z1 values (length N).
    """
    TVol = pd.Series(TVol).reset_index(drop=True)
    RD_vol = pd.Series(RD_vol).reset_index(drop=True)
    rd_inf = pd.Series(rd_inf).reset_index(drop=True)

    n = len(TVol)
    if not (len(RD_vol) == len(rd_inf) == n):
        raise ValueError("TVol, RD_vol, and rd_inf must have the same length.")

    Z1 = pd.Series(index=range(n), dtype=float)
    Z1.iloc[0] = Z1_initial  # set Z1[0]

    for t in range(1, n):
        num = TVol.iloc[t-1] * Z1.iloc[t-1] + RD_vol.iloc[t] * rd_inf.iloc[t]
        den = TVol.iloc[t-1] + RD_vol.iloc[t]
        if den == 0:
            raise ValueError(f"Zero total volume at step {t}; cannot update Z1.")
        Z1.iloc[t] = num / den

    return Z1



def build_Z_TK_dict(
    df_RD_series,
    PI,
    true_time,
    Z0,
    inferential="RVP",
    first_index=1, last_index=None,
    custom_time=None,
    tank_key: str = "Tank_1",
    rd_key: str = "RD_1",
):
    # ---- 0) Work on a copy and ensure datetime ----
    df_RD = df_RD_series.copy(deep=True).reset_index(drop=True)
    df_RD[inferential+"_TimeStamp"] = pd.to_datetime(df_RD[inferential+"_TimeStamp"])

    # ---- 1) Add synthetic n+1 time ----
    if custom_time is None:
        if len(df_RD) < 2:
            raise ValueError("Need at least 2 Inferential points to infer next timestamp.")
        t_last = df_RD[inferential+"_TimeStamp"].iloc[-1]
        t_prev = df_RD[inferential+"_TimeStamp"].iloc[-2]
        custom_time = t_last + (t_last - t_prev)
    else:
        custom_time = pd.to_datetime(custom_time)

    # Append a new row; rd_inf is not used anywhere as y2
    df_RD = pd.concat(
        [
            df_RD,
            pd.DataFrame({inferential+"_TimeStamp": [custom_time], inferential: [np.nan]}),
        ],
        ignore_index=True,
    )

    # ---- 2) last_index computed from the *extended* df ----
    if last_index is None:
        last_index = len(df_RD) - 2

    zn_dict: dict[str, pd.DataFrame] = {}

    # ---- 3) Use df_RD everywhere below (same code as before) ----
    for index in range(first_index, last_index + 1):
        col_name = f"Z{index}"
        key_name = f"{col_name}_TK"

        if index <= 2:
            start = true_time
            end   = df_RD[inferential+"_TimeStamp"].iloc[index + 1]

            TVol_Zi = time_filter_df(
                PI[tank_key]["LEVEL"],
                "TANK LEVEL_TimeStamp",
                "TANK VOL",
                start, end,
            ).sort_values("t").reset_index(drop=True)

            RDVol_Zi = time_filter_df(
                PI[rd_key]["FLOW"],
                "Flow - BPH_TimeStamp",
                "VOL 5min",
                start, end,
            ).sort_values("t").reset_index(drop=True)

            t0 = df_RD[inferential+"_TimeStamp"].iloc[index - 1]
            y0 = df_RD[inferential].iloc[index - 1]
            t1 = df_RD[inferential+"_TimeStamp"].iloc[index]
            y1 = df_RD[inferential].iloc[index]

            _, _, Z_RDPred = line_from_two_points_and_predict(
                t0, y0, t1, y1, TVol_Zi["t"]
            )

            Zi = compute_Z(TVol_Zi["y"], RDVol_Zi["y"], Z_RDPred, Z0)
            zn_dict[key_name] = pd.DataFrame({"t": TVol_Zi["t"], col_name: Zi})

        else:
            prev_key = f"Z{index-1}_TK"
            prev_df = zn_dict[prev_key]
            prev_col = [c for c in prev_df.columns if c != "t"][0]

            Zi_TK = prev_df.copy().rename(columns={prev_col: col_name})

            t0 = df_RD[inferential+"_TimeStamp"].iloc[index - 1]
            y0 = df_RD[inferential].iloc[index - 1]
            t1 = df_RD[inferential+"_TimeStamp"].iloc[index]
            y1 = df_RD[inferential].iloc[index]
            t2 = df_RD[inferential+"_TimeStamp"].iloc[index + 1]  # <-- will use synthetic time at the end
            prev_times = pd.to_datetime(prev_df["t"])
            to_dt = pd.to_datetime(t0)
            mask0 = prev_times <= to_dt
            Z0_seg = prev_df.loc[mask0, prev_col].iloc[-1] if mask0.any() else Z0

            TVol_seg = time_filter_df(
                PI[tank_key]["LEVEL"],
                "TANK LEVEL_TimeStamp",
                "TANK VOL",
                t0, t2,
            ).sort_values("t").reset_index(drop=True)

            RDVol_seg = time_filter_df(
                PI[rd_key]["FLOW"],
                "Flow - BPH_TimeStamp",
                "VOL 5min",
                t0, t2,
            ).sort_values("t").reset_index(drop=True)

            if TVol_seg.empty or RDVol_seg.empty:
                zn_dict[key_name] = Zi_TK
                continue

            _, _, Z_RDPred = line_from_two_points_and_predict(
                t0, y0, t1, y1, TVol_seg["t"]
            )

            Zi_seg = compute_Z(TVol_seg["y"], RDVol_seg["y"], Z_RDPred, Z0_seg)

            seg_df = pd.DataFrame({"t": TVol_seg["t"], col_name: Zi_seg})

            Zi_TK = Zi_TK.merge(seg_df, on="t", how="outer", suffixes=("", "_seg"))
            seg_col = f"{col_name}_seg"
            mask = Zi_TK[seg_col].notna()
            Zi_TK.loc[mask, col_name] = Zi_TK.loc[mask, seg_col]

            Zi_TK = (
                Zi_TK.drop(columns=[seg_col])
                     .sort_values("t")
                     .reset_index(drop=True)
            )

            zn_dict[key_name] = Zi_TK

    # ---- 4) Build table ----
    all_t = pd.concat([df["t"] for df in zn_dict.values()], ignore_index=True).drop_duplicates()
    all_t = pd.to_datetime(all_t).sort_values().reset_index(drop=True)

    zn_table = pd.DataFrame({"Timestamp": all_t})
    for key, df_Z in zn_dict.items():
        z_col = [c for c in df_Z.columns if c != "t"][0]
        tmp = df_Z.rename(columns={"t": "Timestamp", z_col: key})
        zn_table = zn_table.merge(tmp, on="Timestamp", how="left")

    # Clip to [true_time, last_stop] using the EXTENDED df
    last_stop = df_RD[inferential+"_TimeStamp"].iloc[last_index + 1]
    mask = (
        (zn_table["Timestamp"] >= pd.to_datetime(true_time)) &
        (zn_table["Timestamp"] <= pd.to_datetime(last_stop))
    )
    zn_table = zn_table.loc[mask].reset_index(drop=True)

    return zn_dict, zn_table