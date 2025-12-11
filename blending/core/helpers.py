import pandas as pd


def datetime_to_excel(dt):
    EXCEL_EPOCH = pd.Timestamp("1899-12-30")
    dt = pd.to_datetime(dt)
    return (dt - EXCEL_EPOCH) / pd.Timedelta(days=1)

def time_filter_df(df, t_col, y_col, t0, t1):
    # Ensure datetime
    t = df[t_col]

    # Build mask
    mask = (t >= pd.to_datetime(t0)) & (t <= pd.to_datetime(t1))

    # Return only the two columns, renamed to t and y
    out = df.loc[mask, [t_col, y_col]].copy()
    out.columns = ["t", "y"]
    return out