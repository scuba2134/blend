import numpy as np
import pandas as pd
from blending.core.compute_zones import build_Z_TK_dict

def make_Z_TK_predictor(
    df_RD_series,
    PI,
    true_time,
    Z0,
    zn_dict=None,
    first_index=1,
    last_index=None,
):
    """
    Predictor for Z_{n+1}_TK that matches the curve produced by build_Z_TK_dict.

    Rules:
      - t < true_time  -> 0
      - t == true_time -> Z0
      - t > true_time  -> return value from the computed Z(n+1)_TK curve (as-of)
                           (so in your case this is effectively Z9_TK)
    """

    if last_index is None:
        last_index = len(df_RD_series) - 2

    extra_index = last_index + 1  # this is n+1
    key_name = f"Z{extra_index}_TK"

    # Build curves if not provided
    if zn_dict is None:
        zn_dict, _ = build_Z_TK_dict(
            df_RD_series, PI, true_time, Z0,
            first_index=first_index, last_index=last_index
        )

    if key_name not in zn_dict:
        raise KeyError(f"{key_name} not found in zn_dict. Check last_index/inputs.")

    df_curve = zn_dict[key_name].copy()
    z_col = [c for c in df_curve.columns if c != "t"][0]

    df_curve["t"] = pd.to_datetime(df_curve["t"])
    df_curve = df_curve.sort_values("t").reset_index(drop=True)

    t_vals = df_curve["t"].to_numpy()
    z_vals = df_curve[z_col].to_numpy(dtype=float)

    true_dt = pd.to_datetime(true_time)

    # last_stop consistent with build_Z_TK_dict clipping
    last_stop = pd.to_datetime(df_RD_series["RVP_TimeStamp"].iloc[last_index + 1])

    def _asof(t_arr):
        idx = np.searchsorted(t_vals, t_arr, side="right") - 1
        out = np.full(len(t_arr), np.nan, dtype=float)
        ok = idx >= 0
        out[ok] = z_vals[idx[ok]]
        # if anything still nan, just use first known or Z0
        fallback = z_vals[0] if len(z_vals) else float(Z0)
        out[np.isnan(out)] = fallback
        return out

    def pred(t_query):
        # normalize scalar/array-like
        if isinstance(t_query, (list, tuple, pd.Series, pd.Index, np.ndarray)):
            tq = pd.to_datetime(t_query)
            scalar = False
        else:
            tq = pd.to_datetime([t_query])
            scalar = True

        tq_arr = pd.DatetimeIndex(tq).to_numpy()

        res = np.empty(len(tq_arr), dtype=float)

        mask_before  = tq_arr < true_dt.to_numpy()
        mask_at      = tq_arr == true_dt.to_numpy()
        mask_between = (tq_arr > true_dt.to_numpy()) & (tq_arr <= last_stop.to_numpy())
        mask_after   = tq_arr > last_stop.to_numpy()

        res[mask_before] = 0.0
        res[mask_at] = float(Z0)

        if mask_between.any():
            res[mask_between] = _asof(tq_arr[mask_between])

        # After last_stop: hold last available Z(n+1) value
        if mask_after.any():
            last_z = z_vals[-1] if len(z_vals) else float(Z0)
            res[mask_after] = last_z

        return float(res[0]) if scalar else res

    return pred
