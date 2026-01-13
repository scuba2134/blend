from __future__ import annotations

from typing import Any, Mapping


BORDER_PX = 4
PIPE_OUT_COLOR = "#4b5563"  # neutral gray
PIPE_IN_COLOR = "#0ea5e9"  # blue-ish for external inputs


def normalize_level(val: Any) -> float:
    """Return % (0..100) from either 0..1 or 0..100 input."""
    try:
        x = float(val)
    except Exception:
        return 0.0
    return x * 100.0 if 0.0 <= x <= 1.0 else max(0.0, min(100.0, x))


def tank_block(
    level_pct: Any,
    width: int,
    height: int,
    *,
    fill: str,
    border: str,
    badge: bool = True,
    inset_lines: list[str] | None = None,
) -> str:
    level_pct = normalize_level(level_pct)
    inset_html = ""
    if inset_lines:
        safe_lines = [
            _escape_html(line) for line in inset_lines if isinstance(line, str) and line.strip()
        ]
        if safe_lines:
            inset_html = (
                "<div style=\"position:absolute;top:6px;left:6px;padding:6px 8px;border-radius:8px;"
                "background:#ffffffcc;font:600 11px/1.25 ui-sans-serif,system-ui;color:#0f172a;\">"
                + "<br/>".join(safe_lines)
                + "</div>"
            )

    badge_html = (
        f"""
      <div style=\"position:absolute;top:6px;left:6px;padding:2px 6px;border-radius:6px;
                  background:#ffffffcc;font:600 12px/1.2 monospace;color:#0f172a;\">
        {level_pct:.0f}%
      </div>"""
        if badge
        else ""
    )

    return (
        f"""<div style=\"width:{int(width)}px;height:{int(height)}px;"""
        f"""border:{BORDER_PX}px solid {border};border-radius:12px;"""
        """position:relative;background:linear-gradient(#f8fafc,#e2e8f0);overflow:hidden\">"""
        f"""  <div style=\"position:absolute;bottom:0;left:0;width:100%;height:{level_pct:.1f}%;"""
        f"""              background:{fill};transition:height 0.18s;\"></div>"""
        f"""  {badge_html}{inset_html}</div>"""
    )


def _label_div(text: str, left_px: int, top_px: int, width_px: int) -> str:
    return (
        f'<div style="position:absolute;left:{left_px}px;top:{top_px}px;'
        f"width:{width_px}px;text-align:center;"
        f"font:600 13px ui-sans-serif,system-ui;"
        f'color:#0f172a;">{text}</div>'
    )


def _escape_html(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


def _input_label_div(text: str, left_px: int, top_px: int, width_px: int) -> str:
    safe = _escape_html(text)
    return (
        f'<div style="position:absolute;left:{left_px}px;top:{top_px}px;'
        f"width:{width_px}px;text-align:right;"
        f"font:500 12px ui-sans-serif,system-ui;"
        f'color:#0f172a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{safe}</div>'
    )


def _pipe_label_div(text: str, center_x_px: int, center_y_px: int, max_width_px: int, border_color: str) -> str:
    safe = _escape_html(text).replace("\n", "<br/>")
    return (
        f'<div style="position:absolute;left:{center_x_px}px;top:{center_y_px}px;'
        f'transform:translate(-50%,-50%);text-align:center;'
        f'font:600 12px ui-sans-serif,system-ui;'
        f'color:#0f172a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'
        f'max-width:{max_width_px}px;'
        f'background:#ffffffcc;border:2px solid {border_color};border-radius:8px;'
        f'min-width:54px;'
        f'padding:1px 8px;box-sizing:border-box;z-index:2;">{safe}</div>'
    )


def render_diagram_html_from_dict(
    *,
    tanks: Mapping[str, Mapping[str, Any]],
    blender: Mapping[str, Any],
    top_margin: int = 140,
    scale: float = 1.0,
    tank_fill: str = "#60a5fa",
    tank_border: str = "#3b82f6",
    blender_fill: str = "#f87171",
    blender_border: str = "#ef4444",
    show_level_badge: bool = True,
) -> str:
    """Render a simple tanks->blender diagram to an HTML string.

    This is a Streamlit-friendly port of your Panel diagram generator.
    It's intentionally minimal right now: tanks + manifold + blender + outlet.
    """

    h_b = int(blender.get("h_b", 420) * scale)
    w_b = int(blender.get("w_b", 180) * scale)
    blender_level = blender.get("level", 0.6)
    blender_label = blender.get("label", "Blender")

    # Tank sizing tuned for readability: keep them clearly taller than before
    # without overwhelming the blender.
    h_t = max(80, int(0.55 * h_b))
    w_t = max(120, int(1.50 * w_b))

    param_w = int(140 * scale)
    left_margin = int(48 * scale) + param_w + int(12 * scale)
    # Keep outlet margin modest so we don't leave lots of empty space.
    right_margin = int(80 * scale)
    pipe_d = max(2, int(8 * scale))
    nozzle_len = int(18 * scale)
    # Rundown/input stub length (blue). Keep it long so the RD badge/info never
    # overlaps the tank inset.
    input_stub_len = max(nozzle_len, int(260 * scale))
    branch_gap = max(int(40 * scale), int(0.18 * w_t), param_w + int(12 * scale))
    # Dynamic vertical spacing between tanks:
    # - more space when there are few tanks
    # - tighter (but readable) when there are many tanks
    # - clamped to a reasonable min/max so it never explodes or collapses
    names = list(tanks.keys())
    n_tanks = max(1, len(names))
    min_gap = max(h_t + int(44 * scale), int(0.55 * w_t))
    max_gap = max(h_t + int(110 * scale), int(0.92 * w_t))
    base_gap = max(h_t + int(68 * scale), int(0.70 * w_t))
    # factor: 1 tank => ~1.10x; 6 tanks => ~0.80x; 10+ tanks => floor at 0.65x
    factor = max(0.65, min(1.10, 1.10 - 0.06 * (n_tanks - 1)))
    row_gap = int(max(min_gap, min(max_gap, base_gap * factor)))

    manifold_cx = left_margin + w_t + BORDER_PX + nozzle_len + branch_gap
    manifold_x = manifold_cx - pipe_d // 2

    y0 = int(top_margin)
    y_centers = [y0 + i * row_gap for i in range(len(names))]

    parts: list[str] = []

    for i, name in enumerate(names):
        data = tanks.get(name, {}) or {}
        lvl = data.get("level", 0.5)
        inset_lines = data.get("inset") if isinstance(data.get("inset"), list) else None
        cy = y_centers[i]
        top = int(cy - h_t / 2)
        left = left_margin

        parts.append(
            f'<div style="position:absolute;left:{left}px;top:{top}px">'
            + tank_block(
                lvl,
                w_t,
                h_t,
                fill=tank_fill,
                border=tank_border,
                badge=show_level_badge,
                inset_lines=inset_lines,
            )
            + "</div>"
        )
        parts.append(_label_div(str(name), left, top - 24, w_t))

        # output nozzle + branch to manifold
        nozzle_x = left + w_t + BORDER_PX
        parts.append(
            f'<div style="position:absolute;left:{nozzle_x}px;top:{cy - pipe_d/2}px;'
            f'width:{nozzle_len}px;height:{pipe_d}px;background:{PIPE_OUT_COLOR};"></div>'
        )
        branch_x = nozzle_x + nozzle_len
        branch_w = (manifold_x) - branch_x
        parts.append(
            f'<div style="position:absolute;left:{branch_x}px;top:{cy - pipe_d/2}px;'
            f'width:{branch_w}px;height:{pipe_d}px;background:{PIPE_OUT_COLOR};"></div>'
        )

        # Outlet info box: keep LEVEL inside the tank, but show inferentials on the outlet.
        outlet = data.get("outlet")
        if isinstance(outlet, list):
            safe_outlet = [str(x).strip() for x in outlet if isinstance(x, str) and str(x).strip()]
            if safe_outlet:
                # Place it close to the tank so it reads as the tank output,
                # but still before the manifold to avoid collisions.
                desired_cx = int(branch_x + max(int(54 * scale), int(0.30 * branch_w)))
                max_cx = int(manifold_x - max(int(50 * scale), int(0.25 * branch_w)))
                label_cx = min(desired_cx, max_cx)
                parts.append(
                    _pipe_label_div(
                        "\n".join(safe_outlet),
                        label_cx,
                        int(cy),
                        max(120, int(0.85 * branch_w)),
                        PIPE_OUT_COLOR,
                    )
                )

        # external input stubs (rundowns): render independently per tank
        inputs = data.get("inputs")
        if isinstance(inputs, list) and inputs:
            n_inputs = len(inputs)
            for k in range(n_inputs):
                frac = (k + 1) / (n_inputs + 1)
                yk = int(top + frac * h_t)
                label = ""
                item = inputs[k]
                if isinstance(item, dict):
                    label = str(item.get("label", "") or "")
                else:
                    label = str(item or "")

                if not label:
                    continue

                stub_left = int(left - input_stub_len)
                stub_right = int(left)
                # Avoid clipping on the left edge of the iframe/canvas.
                stub_left = max(0, stub_left)
                stub_w = max(1, int(stub_right - stub_left))

                # Place the badge near the tank with a visible pipe segment between.
                # Keep it clearly to the left so it doesn't overlap the tank inset.
                badge_cx = int(stub_left + int(0.42 * stub_w))

                # Split the stub into 2 segments so the badge doesn't "erase" the line under it.
                badge_span = max(int(54 * scale), int(0.40 * stub_w))
                badge_half = int(badge_span / 2)
                pipe_gap = max(2, int(6 * scale))
                left_seg_w = max(0, (badge_cx - badge_half - pipe_gap) - stub_left)
                right_seg_left = min(stub_right, (badge_cx + badge_half + pipe_gap))
                right_seg_w = max(0, stub_right - right_seg_left)

                if left_seg_w > 0:
                    parts.append(
                        f'<div style="position:absolute;left:{stub_left}px;top:{yk - pipe_d/2}px;'
                        f'width:{left_seg_w}px;height:{pipe_d}px;background:{PIPE_IN_COLOR};"></div>'
                    )
                if right_seg_w > 0:
                    parts.append(
                        f'<div style="position:absolute;left:{right_seg_left}px;top:{yk - pipe_d/2}px;'
                        f'width:{right_seg_w}px;height:{pipe_d}px;background:{PIPE_IN_COLOR};"></div>'
                    )

                parts.append(
                    _pipe_label_div(
                        label,
                        badge_cx,
                        int(yk),
                        max(60, int(input_stub_len * 0.90)),
                        PIPE_IN_COLOR,
                    )
                )

    # vertical manifold
    if y_centers:
        if len(names) >= 2:
            y_top = min(y_centers)
            y_bot = max(y_centers)
            manifold_top = int(y_top - pipe_d / 2)
            manifold_h = int((y_bot - y_top) + pipe_d)
            parts.append(
                f'<div style="position:absolute;left:{manifold_x}px;top:{manifold_top}px;'
                f'width:{pipe_d}px;height:{manifold_h}px;background:{PIPE_OUT_COLOR};"></div>'
            )
            manifold_mid_y = (y_top + y_bot) / 2.0
        else:
            manifold_mid_y = y_centers[0]
    else:
        manifold_mid_y = y0

    blender_y = int(manifold_mid_y - h_b / 2)
    blender_x = int(manifold_cx + 120)

    # run to blender
    run_x = int(manifold_cx + pipe_d // 2)
    run_w = int((blender_x - nozzle_len) - run_x)
    parts.append(
        f'<div style="position:absolute;left:{run_x}px;top:{manifold_mid_y - pipe_d/2}px;'
        f'width:{run_w}px;height:{pipe_d}px;background:{PIPE_OUT_COLOR};"></div>'
    )
    parts.append(
        f'<div style="position:absolute;left:{blender_x - nozzle_len}px;top:{manifold_mid_y - pipe_d/2}px;'
        f'width:{nozzle_len}px;height:{pipe_d}px;background:{PIPE_OUT_COLOR};"></div>'
    )

    # blender + label
    parts.append(
        f'<div style="position:absolute;left:{blender_x}px;top:{blender_y}px">'
        + tank_block(
            blender_level,
            w_b,
            h_b,
            fill=blender_fill,
            border=blender_border,
            badge=show_level_badge,
            inset_lines=(
                blender.get("inset") if isinstance(blender.get("inset"), list) else None
            ),
        )
        + "</div>"
    )
    parts.append(_label_div(str(blender_label), blender_x, blender_y - 28, w_b))

    # outlet
    outlet_x = blender_x + w_b + BORDER_PX
    outlet_y = blender_y + h_b / 2
    parts.append(
        f'<div style="position:absolute;left:{outlet_x}px;top:{outlet_y - pipe_d/2}px;'
        f'width:{right_margin}px;height:{pipe_d}px;background:{PIPE_OUT_COLOR};"></div>'
    )

    canvas_w = outlet_x + right_margin + 40
    last_cy = y0 + (max(0, len(names) - 1) * row_gap)
    canvas_h = max(blender_y + h_b + 80, int(last_cy + h_t / 2 + 96))

    html_parts = "".join(parts)
    return (
        f'<div style="position:relative;width:{canvas_w}px;height:{canvas_h}px;'
        f'background:transparent;">{html_parts}</div>'
    )
