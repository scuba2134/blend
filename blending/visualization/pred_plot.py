import holoviews as hv

def make_rvp_overlay(
    df_RD_series,
    Zn_TK_dict,
    true_time,
    Z0,
    inferential="RVP",
    prev_two=None,
    *,
    highlight_last=True,
    highlight_color="#FF0000",
    highlight_line_width=4,
    zn_line_width=1.0,
    zn_alpha=0.9,
    width=1200,
    height=400,
    legend_position="right",
    tools=("hover", "box_zoom", "wheel_zoom", "pan", "reset"),
    active_tools=("box_zoom",),
    show_rd_points=True,
):
    """
    Build a Holoviews overlay with:
      - RD_1 curve + optional points
      - Prev two RD points (if provided)
      - True Tank_1 point
      - All Z_n_TK curves (dashed)
      - Highlight last Z curve (optional)

    Parameters
    ----------
    df_RD_series : pd.DataFrame
        Must contain columns: 'TimeStamp', 'inferential'
    Zn_TK_dict : dict[str, pd.DataFrame]
        Each df must contain: 't' and one Z column (e.g., 'Z9')
    true_time : datetime-like
    Z0 : float
    prev_two : pd.DataFrame | None
        Must contain: 'inferential_TimeStamp', 'inferential'
    """

    # --- RD_1 curve (line only) ---
    rd_curve = hv.Curve(
        (df_RD_series[inferential + "_TimeStamp"], df_RD_series[inferential]),
        kdims="Time", vdims=inferential, label="RD_1 RVP"
    ).opts(line_width=1.0)

    overlay = rd_curve

    # Optional: RD_1 points on top
    if show_rd_points:
        rd_points = hv.Scatter(
            (df_RD_series[inferential + "_TimeStamp"], df_RD_series[inferential]),
            kdims="Time", vdims=inferential, label="RD_1 RVP points"
        ).opts(size=4, alpha=0.7)
        overlay = overlay * rd_points

    # --- Prev two RD points ---
    if prev_two is not None and not prev_two.empty:
        prev_pts = hv.Scatter(
            (prev_two[inferential + "_TimeStamp"], prev_two[inferential]),
            kdims="Time", vdims=inferential, label="Prev two RD points"
        ).opts(size=6, color="blue")
        overlay = overlay * prev_pts

    # --- True Tank_1 point ---
    true_pt = hv.Scatter(
        ([true_time], [Z0]),
        kdims="Time", vdims=inferential, label="Tank_1 True Point"
    ).opts(marker="d", size=15, color="red")
    overlay = overlay * true_pt

    # --- All Z_n_TK curves ---
    zn_curves = []
    keys_sorted = sorted(Zn_TK_dict.keys(), key=lambda k: int(k[1:k.index("_")]))
    last_key = keys_sorted[-1] if keys_sorted else None

    for key in keys_sorted:
        df_Z = Zn_TK_dict[key]
        z_col = [c for c in df_Z.columns if c != "t"][0]

        opts_kwargs = dict(
            line_dash="dashed",
            line_width=zn_line_width,
            alpha=zn_alpha,
        )

        if highlight_last and key == last_key:
            opts_kwargs.update(
                color=highlight_color,
                line_width=highlight_line_width,
                alpha=1.0,
            )

        c = hv.Curve(
            (df_Z["t"], df_Z[z_col]),
            kdims="Time", vdims=inferential, label=key
        ).opts(**opts_kwargs)

        zn_curves.append(c)

    for c in zn_curves:
        overlay = overlay * c

    # --- Final styling ---
    overlay = overlay.opts(
        width=width,
        height=height,
        legend_position=legend_position,
        tools=list(tools),
        active_tools=list(active_tools),
        show_grid=True,
    )

    return overlay
