import numpy as np
import pandas as pd
from excel_scripts import (
    aggregate_9_6_two,
    conditional_lookup,
    excel_like_datetime_index,
    excel_like_lookup,
    filter_by_mid11,
    if_sumproduct_or_vlookup,
    xlookup_mid11_nextlarger,
    xlookup_mid11_numeric,
    filter_pi_ai,
    compute_rdpred_by_index,
)


def render_rd(pi_data, pred_inf, tag="RVP"):

    # initialize the tables that will be used in creating the rdRVP tables
    pi_tag = pi_data["RD_1"][tag]
    pred_inf_t1 = pred_inf["TQE Configuration"]
    pred_inf_t2 = pred_inf["Last Tank Sample"]
    # pred_inf_t3 = pred_inf['Tank Quality']

    # get t0 and t1 using pred_inf:
    t0 = pred_inf_t2["Last Tank Sample Time (T0)"].iloc[0]
    t1 = pred_inf_t1["Prediction Time (T1)"].iloc[0]

    # convert these to timestamp data types:

    t0 = pd.to_datetime(t0)
    t1 = pd.to_datetime(t1)

    # create the first table in rdRVP: sample pts t0,t1
    table_1 = pd.DataFrame()

    # shape of pi_tag to get the number of rows:
    rows_pitag = pi_tag.shape[0]

    # adds the rows to table_1 if it is in the range t0,t1
    for i in range(rows_pitag):
        if (
            pi_tag[tag + "_TimeStamp"].iloc[i] >= t0
            and pi_tag[tag + "_TimeStamp"].iloc[i] <= t1
        ):
            table_1 = pd.concat([table_1, pi_tag.iloc[[i]]])
    table_1 = table_1.sort_values(by=tag + "_TimeStamp").reset_index(drop=True)
    table_1.index = [f"RD+{i+1}" for i in range(len(table_1))]

    table_2 = pd.DataFrame()
    for i in range(rows_pitag):
        if pi_tag[tag + "_TimeStamp"].iloc[i] <= t0:
            table_2 = pd.concat([table_2, pi_tag.iloc[[i]]])
    table_2.index = [f"RD-{i+1}" for i in range(len(table_2))]
    table_2 = table_2.iloc[:2]  # retrieve only the first two columns of this table.

    table_3 = pd.DataFrame(columns=["X", "Y", "Intercept", "Slope"])

    # combine the time stamps from both table 1 and 2 to add it to table 3, and put them in ascending order
    time_stamps = pd.concat([table_1, table_2], ignore_index=True)
    time_stamps = time_stamps.sort_values(
        by=tag + "_TimeStamp", ascending=True
    ).reset_index(drop=True)
    table_3[["X", "Y"]] = time_stamps[[tag + "_TimeStamp", tag]]

    # set the timestamp below as the reference time since excel uses this.
    reference_time = pd.Timestamp("1900-01-01")

    for i in range(len(table_3)):
        # for the first rows, initialize the intercept and slope values accordingly.
        if i == 0:
            table_3.loc[i, "Intercept"] = table_3.loc[i, "Y"]
            table_3.loc[i, "Slope"] = 0

        elif i == len(table_1) - 1:
            # last non-empty row
            table_3.loc[i, "Intercept"] = table_3.loc[i - 1, "Intercept"]
            table_3.loc[i, "Slope"] = table_3.loc[i - 1, "Slope"]

        else:
            # middle rows
            x1, y1 = table_3.loc[i - 1, ["X", "Y"]]
            x2, y2 = table_3.loc[i, ["X", "Y"]]

            slope = (y2 - y1) / ((x2 - x1) / pd.Timedelta(days=1))
            x2_numeric = (x2 - reference_time) / pd.Timedelta(days=1)
            intercept = y2 - slope * x2_numeric
            table_3.loc[i, "Slope"] = slope
            table_3.loc[i, "Intercept"] = intercept
    

    table_4 = pd.DataFrame(columns=["Timestamp","Z1_INTER","Z1_SLO","Z1_RDPred","Z2_INTER","Z2_SLO","Z2_RDPred"])
    table_4["Timestamp"] = filter_pi_ai(pi_data["RD_1"]["FLOW"]['Flow - BPH_TimeStamp'],start_ts=t0,end_ts=t1)
    table_4["Z1_INTER"] = table_3["Intercept"].iloc[1]
    table_4["Z1_SLO"] = table_3["Slope"].iloc[1]
    table_4["Z2_INTER"] = table_3["Intercept"].iloc[2]
    table_4["Z2_SLO"] = table_3["Slope"].iloc[2]
    table_4["Z1_RDPred"] = compute_rdpred_by_index(table_4[["Timestamp", "Z1_INTER", "Z1_SLO","Z1_RDPred"]], 
                                                   table_3,row_selector=1)
    
    
    result = {
        "Sample Pts (T0,T1)": table_1,
        "Sample Pts <= T0": table_2,
        "RD Slope Predict": table_3,
        "Z": table_4
    }

    return result


def render_pred(PI, Summary, tag="RVP"):
    nat_value = pd.NaT
    nan_value = pd.NA

    B5 = Summary["time_now"]

    inf_tk1_tl = excel_like_lookup(
        pred_value=B5,
        df=PI["Tank_1"]["LEVEL"][["TANK LEVEL_TimeStamp", "TANK VOL"]],
    )
    inf_tk2_tl = excel_like_lookup(
        pred_value=B5,
        df=PI["Tank_2"]["LEVEL"][["TANK LEVEL_TimeStamp", "TANK VOL"]],
    )

    inf_time_tag1 = excel_like_datetime_index(
        pred_value=B5,
        df=PI["Tank_1"][tag][[tag + "_TimeStamp", tag + "_TimeStamp"]],
    )
    inf_time_tag2 = excel_like_datetime_index(
        pred_value=B5,
        df=PI["Tank_2"][tag][[tag + "_TimeStamp", tag + "_TimeStamp"]],
    )

    inf_tk1_sample = excel_like_lookup(
        pred_value=inf_time_tag1,
        df=PI["Tank_1"]["LEVEL"][["TANK LEVEL_TimeStamp", "TANK VOL"]],
    )
    inf_tk2_sample = excel_like_lookup(
        pred_value=inf_time_tag2,
        df=PI["Tank_2"]["LEVEL"][["TANK LEVEL_TimeStamp", "TANK VOL"]],
    )

    inf_tk1_sample_res = excel_like_lookup(
        pred_value=inf_time_tag1, df=PI["Tank_1"][tag][[tag + "_TimeStamp", tag]]
    )
    inf_tk2_sample_res = excel_like_lookup(
        pred_value=inf_time_tag2, df=PI["Tank_2"][tag][[tag + "_TimeStamp", tag]]
    )

    # table 3
    Pred_inf_TimeStamp_1 = xlookup_mid11_nextlarger(
        pred_value=B5,
        df=PI["Tank_1"][tag][[tag + "_TimeStamp", tag + "_TimeStamp"]],
    )
    Pred_inf_TimeStamp_2 = xlookup_mid11_nextlarger(
        pred_value=B5,
        df=PI["Tank_2"][tag][[tag + "_TimeStamp", tag + "_TimeStamp"]],
    )
    Pred_inf_TimeStamp_total = aggregate_9_6_two(
        Pred_inf_TimeStamp_1, Pred_inf_TimeStamp_2
    )

    inf_tk1_lev = xlookup_mid11_numeric(
        pred_value=Pred_inf_TimeStamp_1,
        df=PI["Tank_1"]["LEVEL"][["TANK LEVEL_TimeStamp", "TANK VOL"]],
    )
    inf_tk2_lev = xlookup_mid11_numeric(
        pred_value=Pred_inf_TimeStamp_2,
        df=PI["Tank_2"]["LEVEL"][["TANK LEVEL_TimeStamp", "TANK VOL"]],
    )
    Pred_inf_tk_lev_total = aggregate_9_6_two(inf_tk1_lev, inf_tk2_lev)

    Pred_inf_tag_1 = xlookup_mid11_nextlarger(
        pred_value=B5, df=PI["Tank_1"][tag][[tag + "_TimeStamp", tag]]
    )
    Pred_inf_tag_2 = xlookup_mid11_nextlarger(
        pred_value=B5, df=PI["Tank_2"][tag][[tag + "_TimeStamp", tag]]
    )
    Pred_inf_tag_total = if_sumproduct_or_vlookup(
        C15=Pred_inf_tag_1,
        C16=Pred_inf_tag_2,
        D15=inf_tk1_lev,
        D16=inf_tk2_lev,
        D17=Pred_inf_tk_lev_total,
        B15=Pred_inf_TimeStamp_1,
        B16=Pred_inf_TimeStamp_2,
        B17=Pred_inf_TimeStamp_total,
    )

    Pred_inf_tk_tl_total = np.nansum([inf_tk1_tl, inf_tk2_tl])
    Pred_inf_tk__tag_total = max([inf_time_tag1, inf_time_tag2])

    num = pd.to_numeric(Pred_inf_tk__tag_total, errors="coerce")

    _serial = (
        lambda v: (
            float(v)
            if isinstance(v, (int, float, np.integer, np.floating))
            else (
                (
                    (pd.to_datetime(v, errors="coerce") - pd.Timestamp("1899-12-30"))
                    / pd.Timedelta(days=1)
                )
                if pd.notna(pd.to_datetime(v, errors="coerce"))
                else np.nan
            )
        )
    )(num)

    ts_4 = (
        np.nan
        if pd.notna(_serial) and _serial < 40000
        else (_serial if pd.notna(_serial) else Pred_inf_tk__tag_total)
    )

    _serial_5 = (
        lambda v: (
            float(v)
            if isinstance(v, (int, float, np.integer, np.floating))
            else (
                (
                    (pd.to_datetime(v, errors="coerce") - pd.Timestamp("1899-12-30"))
                    / pd.Timedelta(days=1)
                )
                if pd.notna(pd.to_datetime(v, errors="coerce"))
                else np.nan
            )
        )
    )(Pred_inf_TimeStamp_total)

    ts_5 = (
        np.nan
        if pd.notna(_serial_5) and _serial_5 < 40000
        else (_serial_5 if pd.notna(_serial_5) else Pred_inf_TimeStamp_total)
    )

    Pred_inf_tk_sample_total = np.nansum([inf_tk1_sample, inf_tk2_sample])
    Pred_inf_tk_sample_total_res = conditional_lookup(
        C10=inf_time_tag1,
        C11=inf_tk1_sample,
        C12=inf_tk1_sample_res,
        D10=inf_time_tag2,
        D11=inf_tk2_sample,
        D12=inf_tk2_sample_res,
        B10=Pred_inf_tk__tag_total,
        B11=Pred_inf_tk_sample_total,
    )

    return {
        "TQE Configuration": pd.DataFrame(
            {
                "Overwrite Prediction Time (T1)": [nat_value, nat_value, nat_value],
                "Prediction Time (T1)": [B5, nat_value, nat_value],
                "Actual Tank Vol (BBL) @ T1": [
                    Pred_inf_tk_tl_total,
                    inf_tk1_tl,
                    inf_tk2_tl,
                ],
                "Predicted " + tag + " @ T1": [0.0, nan_value, nan_value],
            }
        ),
        "Last Tank Sample": pd.DataFrame(
            {
                "Last Tank Sample Time (T0)": [
                    Pred_inf_tk__tag_total,
                    inf_time_tag1,
                    inf_time_tag2,
                ],
                "Last Tank Sample Tank Vol (BBL) @ T0": [
                    Pred_inf_tk_sample_total,
                    inf_tk1_sample,
                    inf_tk2_sample,
                ],
                "Last Tank Sample Result "
                + tag
                + " @ T0": [
                    Pred_inf_tk_sample_total_res,
                    inf_tk1_sample_res,
                    inf_tk2_sample_res,
                ],
            },
            index=["Combined Results", Summary["HUF_Tank"], ""],
        ),
        "Tank Quality": pd.DataFrame(
            {
                Summary["HUF_Tank"]: [
                    Pred_inf_TimeStamp_1,
                    Pred_inf_tag_1,
                    inf_tk1_lev,
                ],
                "": [Pred_inf_TimeStamp_2, Pred_inf_tag_2, inf_tk2_lev],
                "Combined Results": [
                    Pred_inf_TimeStamp_total,
                    Pred_inf_tag_total,
                    Pred_inf_tk_lev_total,
                ],
                "T0 Known Tank Quality": [
                    ts_4,
                    Pred_inf_tk_sample_total_res,
                    nan_value,
                ],
                "T1 Known Tank Quality": [ts_5, Pred_inf_tag_total, nan_value],
                "T1 Predicted Tank vs Known Quality Variance": [
                    nan_value,
                    0,
                    nan_value,
                ],
            },
            index=["TimeStamp", tag, "TankVol"],
        ),
    }


def render_tk(pi_data, Summary, rd, tag="RVP"):
    nat_value = pd.NaT
    nan_value = pd.NA

    # initialize the tables that will be used in creating the rdRVP tables
    pi_tk1_tag = pi_data["Tank_1"][tag]
    pi_tk2_tag = pi_data["Tank_2"][tag]
    pi_tk1_level = pi_data["Tank_1"]["LEVEL"]
    pi_tk2_level = pi_data["Tank_2"]["LEVEL"]
    pi_rd1_flow = pi_data["RD_1"]["FLOW"]
    pi_rd2_flow = pi_data["RD_2"]["FLOW"]

    pred_tag_B5 = Summary["time_now"]

    # get t0 and t1 using predRVP:
    pred_tag_time_tag1 = excel_like_datetime_index(
        pred_value=pred_tag_B5,
        df=pi_tk1_tag[[tag + "_TimeStamp", tag + "_TimeStamp"]],
    )
    pred_tag_time_tag2 = excel_like_datetime_index(
        pred_value=pred_tag_B5,
        df=pi_tk2_tag[[tag + "_TimeStamp", tag + "_TimeStamp"]],
    )

    pred_tag_tk__tag_total = max([pred_tag_time_tag1, pred_tag_time_tag2])

    pred_tag_tk1_sample = excel_like_lookup(
        pred_value=pred_tag_time_tag1,
        df=pi_tk1_level[["TANK LEVEL_TimeStamp", "TANK VOL"]],
    )
    pred_tag_tk2_sample = excel_like_lookup(
        pred_value=pred_tag_time_tag2,
        df=pi_tk2_level[["TANK LEVEL_TimeStamp", "TANK VOL"]],
    )

    pred_tag_tk_sample_total = np.nansum([pred_tag_tk1_sample, pred_tag_tk2_sample])

    pred_tag_tk1_sample_res = excel_like_lookup(
        pred_value=pred_tag_time_tag1, df=pi_tk1_tag[[tag + "_TimeStamp", tag]]
    )
    pred_tag_tk2_sample_res = excel_like_lookup(
        pred_value=pred_tag_time_tag2, df=pi_tk2_tag[[tag + "_TimeStamp", tag]]
    )
    pred_tag_tk_sample_total_res = conditional_lookup(
        C10=pred_tag_time_tag1,
        C11=pred_tag_tk1_sample,
        C12=pred_tag_tk1_sample_res,
        D10=pred_tag_time_tag2,
        D11=pred_tag_tk2_sample,
        D12=pred_tag_tk2_sample_res,
        B10=pred_tag_tk__tag_total,
        B11=pred_tag_tk_sample_total,
    )

    X = rd["RD Slope Predict"]["X"]
    RD1_Flow = filter_by_mid11(pi_rd1_flow, D3=pred_tag_B5, D4=pred_tag_tk__tag_total)
    RD1_Flow.columns = ["RDVol - Time Stp", "RDI_colnVol15min"]

    RD2_Flow = filter_by_mid11(pi_rd2_flow, D3=pred_tag_B5, D4=pred_tag_tk__tag_total)
    RD2_Flow.columns = ["RDVol - Time Stp", "RDInVol15min"]

    result = {
        "Last Tank Sample": pd.DataFrame(
            {
                "Prediction Time (T1)": [nat_value, nat_value, pred_tag_B5],
                "Last Tank Sample Time (T0)": [
                    pred_tag_time_tag1,
                    pred_tag_time_tag2,
                    pred_tag_tk__tag_total,
                    
                ],
                "Last Tank Sample Tank Vol (BBL) @ T0": [
                    pred_tag_tk1_sample,
                    pred_tag_tk2_sample,
                    pred_tag_tk_sample_total,
                ],
                "Last Tank Sample Result "
                + tag
                + " @ T0": [
                    pred_tag_tk1_sample_res,
                    pred_tag_tk2_sample_res,
                    pred_tag_tk_sample_total_res,
                ],
                "Rundown Bias Factor": [nan_value, nan_value, 0],
                "Tank Bias Factor": [nan_value, nan_value, 0],
            },
            index=[Summary["HUF_Tank"], "", "Combined Results"],
        ),
        "RD Result Dates": pd.DataFrame(
            {
                "RD Result Dates": X,
                "Pred Lim": ["" if i < 2 else f"Z{i-1}" for i in range(len(X))],
                "Slope": ["" if i < 1 else f"S{i}" for i in range(len(X))],
            }
        ),
        "RD1_Flow": RD1_Flow,
        "RD2_Flow": RD2_Flow,
    }

    return result


def create_Pred_inf(PI, Summary, tag="RVP"):
    pred = render_pred(PI, Summary, tag=tag)
    print(pred)
    rd = render_rd(PI, pred, tag=tag)
    tk = render_tk(PI,Summary,rd, tag = tag)
    return {
        "Excel Predictions": pred,
        "Run Down": rd,
        "Tank": tk,
    }
