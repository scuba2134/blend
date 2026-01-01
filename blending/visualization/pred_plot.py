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
    height=500,
    legend_position="right",
    tools=("hover", "box_zoom", "wheel_zoom", "pan", "reset"),
    active_tools=("box_zoom",),
    show_rd_points=True,
    engine_plot="holoview",      # "holoview" or "matplotlib" or "plotly"
    ax=None,                     # optional Matplotlib axis if engine_plot="matplotlib"
):
    """
    Build a visualization with:
      - RD_1 curve + optional points
      - Prev two RD points (if provided)
      - True Tank_1 point
      - All Z_n_TK curves (dashed)
      - Highlight last Z curve (optional)

    engine_plot:
        "holoview"  -> returns HoloViews Overlay
        "matplotlib"-> returns (fig, ax)
        "plotly"    -> returns plotly.graph_objects.Figure
    """

    time_col = inferential + "_TimeStamp"

    # ------------------------------------------------------------------
    #   H O L O V I E W S   B R A N C H
    # ------------------------------------------------------------------
    if engine_plot == "holoview":
        import holoviews as hv
        # --- RD_1 curve (line only) ---
        rd_curve = hv.Curve(
            (df_RD_series[time_col], df_RD_series[inferential]),
            kdims="Time", vdims=inferential, label="RD_1 RVP"
        ).opts(line_width=1.0)

        overlay = rd_curve

        # Optional: RD_1 points on top
        if show_rd_points:
            rd_points = hv.Scatter(
                (df_RD_series[time_col], df_RD_series[inferential]),
                kdims="Time", vdims=inferential, label="RD_1 RVP points"
            ).opts(size=4, alpha=0.7)
            overlay = overlay * rd_points

        # --- Prev two RD points ---
        if prev_two is not None and not prev_two.empty:
            prev_pts = hv.Scatter(
                (prev_two[time_col], prev_two[inferential]),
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
        overlay
        return overlay

    # ------------------------------------------------------------------
    #   M A T P L O T L I B   B R A N C H
    # ------------------------------------------------------------------
    elif engine_plot == "matplotlib":
        import matplotlib.pyplot as plt

        # Create figure/axis if not provided
        if ax is None:
            fig, ax = plt.subplots(figsize=(width / 100.0, height / 100.0))
        else:
            fig = ax.figure

        # --- RD_1 curve ---
        ax.plot(
            df_RD_series[time_col],
            df_RD_series[inferential],
            label="RD_1 RVP",
            linewidth=1.0,
        )

        # Optional: RD_1 points
        if show_rd_points:
            ax.scatter(
                df_RD_series[time_col],
                df_RD_series[inferential],
                s=20,
                alpha=0.7,
                label="RD_1 RVP points",
            )

        # --- Prev two RD points ---
        if prev_two is not None and not prev_two.empty:
            ax.scatter(
                prev_two[time_col],
                prev_two[inferential],
                s=40,
                color="blue",
                label="Prev two RD points",
            )

        # --- True Tank_1 point ---
        ax.scatter(
            [true_time],
            [Z0],
            marker="D",
            s=120,
            color="red",
            label="Tank_1 True Point",
        )

        # --- All Z_n_TK curves ---
        keys_sorted = sorted(Zn_TK_dict.keys(), key=lambda k: int(k[1:k.index("_")]))
        last_key = keys_sorted[-1] if keys_sorted else None

        for key in keys_sorted:
            df_Z = Zn_TK_dict[key]
            z_col = [c for c in df_Z.columns if c != "t"][0]

            if highlight_last and key == last_key:
                lw = highlight_line_width
                alpha_val = 1.0
                color = highlight_color
            else:
                lw = zn_line_width
                alpha_val = zn_alpha
                color = None  # let mpl choose

            ax.plot(
                df_Z["t"],
                df_Z[z_col],
                linestyle="--",
                linewidth=lw,
                alpha=alpha_val,
                color=color,
                label=key,
            )

        # --- Final styling ---
        ax.set_xlabel("Time")
        ax.set_ylabel(inferential)
        ax.grid(True)

        # Map legend_position loosely to Matplotlib
        legend_map = {
            "right": "center left",
            "left": "center right",
            "top": "upper center",
            "bottom": "lower center",
            "best": "best",
        }
        mpl_loc = legend_map.get(legend_position, "best")
        ax.legend(loc=mpl_loc, fontsize="small", ncol=1)

        fig.autofmt_xdate()  # nicer time axis

        return fig, ax

    # ------------------------------------------------------------------
    #   P L O T L Y   B R A N C H
    # ------------------------------------------------------------------
    elif engine_plot == "plotly":
        import plotly.graph_objects as go

        fig = go.Figure()

        # --- RD_1 curve ---
        fig.add_trace(
            go.Scatter(
                x=df_RD_series[time_col],
                y=df_RD_series[inferential],
                mode="lines",
                name="RD_1 RVP",
                line=dict(width=1.0),
            )
        )

        # Optional: RD_1 points
        if show_rd_points:
            fig.add_trace(
                go.Scatter(
                    x=df_RD_series[time_col],
                    y=df_RD_series[inferential],
                    mode="markers",
                    name="RD_1 RVP points",
                    marker=dict(size=6, opacity=0.7),
                )
            )

        # --- Prev two RD points ---
        if prev_two is not None and not prev_two.empty:
            fig.add_trace(
                go.Scatter(
                    x=prev_two[time_col],
                    y=prev_two[inferential],
                    mode="markers",
                    name="Prev two RD points",
                    marker=dict(size=9, color="blue"),
                )
            )

        # --- True Tank_1 point ---
        fig.add_trace(
            go.Scatter(
                x=[true_time],
                y=[Z0],
                mode="markers",
                name="Tank_1 True Point",
                marker=dict(size=14, color="red", symbol="diamond"),
            )
        )

        # --- All Z_n_TK curves ---
        keys_sorted = sorted(Zn_TK_dict.keys(), key=lambda k: int(k[1:k.index("_")]))
        last_key = keys_sorted[-1] if keys_sorted else None

        for key in keys_sorted:
            df_Z = Zn_TK_dict[key]
            z_col = [c for c in df_Z.columns if c != "t"][0]

            if highlight_last and key == last_key:
                lw = highlight_line_width
                opacity = 1.0
                color = highlight_color
            else:
                lw = zn_line_width
                opacity = zn_alpha
                color = None  # let Plotly pick

            fig.add_trace(
                go.Scatter(
                    x=df_Z["t"],
                    y=df_Z[z_col],
                    mode="lines",
                    name=key,
                    line=dict(dash="dash", width=lw, color=color),
                    opacity=opacity,
                )
            )

        # --- Layout / styling ---
        fig.update_layout(
            width=width,
            height=height,
            xaxis_title="Time",
            yaxis_title=inferential,
            template="plotly_white",      # <- white theme
            paper_bgcolor="white",        # <- outer background
            plot_bgcolor="white",         # <- plotting area background
        )

        # Legend position mapping
        if legend_position != "best":
            if legend_position == "right":
                fig.update_layout(
                    legend=dict(x=1.02, y=0.5, xanchor="left", yanchor="middle")
                )
            elif legend_position == "left":
                fig.update_layout(
                    legend=dict(x=-0.02, y=0.5, xanchor="right", yanchor="middle")
                )
            elif legend_position == "top":
                fig.update_layout(
                    legend=dict(
                        x=0.5, y=1.02, xanchor="center", yanchor="bottom", orientation="h"
                    )
                )
            elif legend_position == "bottom":
                fig.update_layout(
                    legend=dict(
                        x=0.5, y=-0.1, xanchor="center", yanchor="top", orientation="h"
                    )
                )

        # Return the figure; callers (e.g., Streamlit/Jupyter) control rendering.
        return fig

    else:
        raise ValueError('engine_plot must be "holoview", "matplotlib", or "plotly"')
