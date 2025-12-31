from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import numpy as np
import pandas as pd
import panel as pn

# NOTE: This file is legacy and not used by the Streamlit app.
# Keep it importable, but don't depend on external project modules.
ImportData = None  # type: ignore[assignment]
SidebarDR = None  # type: ignore[assignment]
ComparisonView = None  # type: ignore[assignment]
PlotsView = None  # type: ignore[assignment]
ProfileView = None  # type: ignore[assignment]

# ---- Panel setup ----
pn.extension(
    "echarts",
    "tabulator",
    "filedropper",
    "katex",
    design="bootstrap",
    sizing_mode="stretch_width",
    css_files=[
        "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css",
    ],
    js_files={
        "react": "https://unpkg.com/react@18/umd/react.production.min.js",
        "react-dom": "https://unpkg.com/react-dom@18/umd/react-dom.production.min.js",
    },
)


class BLENDINGApp:
    """Owns shared data and wires the pages."""

    def __init__(self, title: str = "Blender Inferential"):
        self.title = title

        # Shared data/state
        self.df: Optional[pd.DataFrame] = None
        self.descriptions: Dict[str, Any] = {}
        self.config: Dict[str, Any] = {}
        self.signal_frames: Optional[Dict[str, pd.DataFrame]] = None  # Lab_*, Analyzer_*, Inferential_*

        # Sidebar + Import page
        self.sidebar = SidebarDR(width=220)
        self.import_view = ImportData(
            title="Import Data",
            on_data_loaded=self._on_data_loaded,          # snapshot/meta on import
            on_save=self._on_save,                        # legacy path (optional)
            on_set_comparison=self._on_set_comparison,  # main path
        )

        # Seed with demo comparison data so it renders by default
        self._init_demo_frames()

        # Lazy-created page objects
        self._cmp_view: Optional[ComparisonView] = None
        # self._plt_view: Optional[PlotsView] = None  # ← disabled

        self._template: Optional[pn.template.FastListTemplate] = None

        # Try to start on Comparison
        try:
            self.sidebar.value = "Comparison"
        except Exception:
            pass

    # ---- demo frames ----
    def _init_demo_frames(self, n_points: int = 720) -> None:
        """
        Build a synthetic comparison dataset and assign to self.signal_frames.
        Does not touch self.df / self.config; ComparisonView uses frames directly.
        """
        # time: last 12 hours, 1-min cadence (720 points)
        end = pd.Timestamp.now().floor("min")
        ts = pd.date_range(end=end, periods=n_points, freq="min")

        # lab: gentle baseline + noise
        lab = 5.5 + 0.05 * np.sin(np.linspace(0, 12 * np.pi, n_points)) + np.random.normal(0, 0.02, n_points)

        # analyzer: lab + small bias + higher noise
        analyzer = lab + 0.2 + np.random.normal(0, 0.05, n_points)

        # inferential: lab + smaller bias + small noise
        infer = lab + 0.05 + np.random.normal(0, 0.03, n_points)

        def make_df(values: np.ndarray) -> pd.DataFrame:
            return pd.DataFrame({"timestamp": ts, "value": values})

        self.signal_frames = {
            "Lab_DemoLab": make_df(lab),
            "Analyzer_DemoAnalyzer": make_df(analyzer),
            "Inferential_DemoInferential": make_df(infer),
        }

    # ---- callbacks / data API ----
    def _on_data_loaded(self, df: pd.DataFrame, meta: Dict[str, Any]):
        """Called by ImportData after a successful import (before comparison)."""
        self.df = df
        desc = meta.get("descriptions", {}) or {}
        if isinstance(desc, dict):
            self.descriptions.update(desc)

    def _on_set_comparison(
        self,
        df: pd.DataFrame,
        descriptions: Dict[str, Any],
        frames: Dict[str, Any],
        config: Dict[str, Any],
    ):
        """
        Called when the user clicks 'Set Comparison' in ImportData.
        Persist df, descriptions, frames, and column config; then route to Comparison.
        """
        self.df = df.copy()
        # Overwrite demo with real frames
        self.signal_frames = frames or {}

        # Normalize a single config dict (may contain "" for (none) selections)
        self.config = {
            "timestamp_column":    config.get("timestamp_column", ""),
            "lab_column":          config.get("lab_column", ""),
            "analyzer_column":     config.get("analyzer_column", ""),
            "inferential_column":  config.get("inferential_column", ""),
            "sheet":               config.get("sheet", ""),
            "engine":              config.get("engine", ""),
        }

        # Remap descriptions to current DF columns
        self.descriptions = {c: descriptions.get(c, str(c)) for c in self.df.columns}

        # Reset pages to rebuild with the new data
        self._cmp_view = None

        # Navigate to Comparison
        try:
            self.sidebar.value = "Comparison"
        except Exception:
            pass

    def _on_save(self, df: pd.DataFrame, meta: Dict[str, Any]):
        """Legacy 'Save' path—kept for compatibility."""
        self.df = df.copy()
        self.config = {
            "timestamp_column":    meta.get("timestamp_column", ""),
            "lab_column":          meta.get("lab_column", ""),
            "analyzer_column":     meta.get("analyzer_column", ""),
            "inferential_column":  meta.get("inferential_column", ""),
            "sheet":               meta.get("sheet", ""),
            "engine":              meta.get("engine", ""),
        }
        desc = meta.get("descriptions", {}) or {}
        self.descriptions = {c: desc.get(c, str(c)) for c in self.df.columns}

        self._cmp_view = None
        try:
            self.sidebar.value = "Comparison"
        except Exception:
            pass

    def get_data(self) -> Tuple[Optional[pd.DataFrame], Dict[str, Any]]:
        return self.df, self.descriptions

    # ---- helpers ----
    def _config_ok(self) -> bool:
        """
        OK to render if:
          • We already have signal_frames (demo or real), OR
          • We have df + timestamp + at least one of (lab/analyzer/inferential).
        """
        has_frames = isinstance(self.signal_frames, dict) and bool(self.signal_frames)
        has_minimal_df = bool(
            self.df is not None
            and not self.df.empty
            and self.config.get("timestamp_column")
            and (
                self.config.get("lab_column")
                or self.config.get("analyzer_column")
                or self.config.get("inferential_column")
            )
        )
        return has_frames or has_minimal_df

    def _missing_config_msg(self, page: str) -> pn.Column:
        return pn.Column(
            pn.pane.Markdown(
                f"### {page}\n\n"
                "Please **Import Data**, configure:\n"
                "- Timestamp column (required)\n"
                "- At least one of: Lab, Analyzer, Inferential\n\n"
                "then click **Set Comparison**.",
                sizing_mode="stretch_width",
            ),
            self.import_view.panel,
        )

    # Build frames inside the app if ImportData didn't provide them (for real data)
    def _build_frames_in_app(self) -> Dict[str, pd.DataFrame]:
        if self.df is None or self.df.empty:
            return {}

        ts = (self.config.get("timestamp_column") or "").strip()
        lab = (self.config.get("lab_column") or "").strip() or None
        an  = (self.config.get("analyzer_column") or "").strip() or None
        inf = (self.config.get("inferential_column") or "").strip() or None

        if not ts or ts not in self.df.columns:
            return {}
        ref = lab or an or inf
        if not ref or ref not in self.df.columns:
            return {}

        def make_pair(colname: str) -> pd.DataFrame:
            sub = self.df[[ts, colname]].copy()
            sub[ts] = pd.to_datetime(sub[ts], errors="coerce")
            sub[colname] = pd.to_numeric(sub[colname], errors="coerce")
            sub = sub.dropna(subset=[ts]).sort_values(ts)
            # Rename to 'timestamp'/'value' (not required, but nice)
            sub = sub.rename(columns={ts: "timestamp", colname: "value"})
            return sub

        frames: Dict[str, pd.DataFrame] = {f"Lab_{ref}": make_pair(ref)}
        if an and an != ref and an in self.df.columns:
            frames[f"Analyzer_{an}"] = make_pair(an)
        if inf and inf != ref and inf in self.df.columns:
            frames[f"Inferential_{inf}"] = make_pair(inf)
        return frames

    def _build_comparison(self) -> pn.viewable.Viewable:
        if not self._config_ok():
            return self._missing_config_msg("Comparison")

        if self._cmp_view is None:
            # Prefer frames from ImportData / demo; otherwise build them here from df+config
            frames = self.signal_frames if self.signal_frames else self._build_frames_in_app()
            if not frames:
                return pn.pane.Markdown(
                    "Could not construct signal frames. Please check your column selections and data.",
                    sizing_mode="stretch_width",
                )

            self._cmp_view = ComparisonView(
                frames=frames,
                descriptions=self.descriptions,
            )
        return self._cmp_view.panel

    # --- NEW: Plots builder
    def _build_plots(self) -> pn.viewable.Viewable:
        # Same availability rule as Comparison
        if not self._config_ok() and not (self.signal_frames and len(self.signal_frames) > 0):
            return self._missing_config_msg("Plots")

        # Always (re)build from current frames so hides/labels match
        frames = self.signal_frames if self.signal_frames else self._build_frames_in_app()
        if not frames:
            return pn.pane.Markdown("Could not construct signal frames.", sizing_mode="stretch_width")

        return PlotsView(frames=frames, descriptions=self.descriptions).panel

    def _build_profile(self) -> pn.viewable.Viewable:
        if not self._config_ok():
            return self._missing_config_msg("Profile")
        return ProfileView(self.df, descriptions=self.descriptions, config=self.config).panel


    # ---- view routing ----
    def _view_for(self, label: str) -> pn.viewable.Viewer:
        if label == "Comparison":
            return self._build_comparison()
        if label == "Plots":                 # <-- route Plots to the new builder
            return self._build_plots()
        if label == "Profile":
            return self._build_profile()
        return self.import_view.panel

    # ---- template ----
    @property
    def template(self) -> pn.template.FastListTemplate:
        if self._template is not None:
            return self._template

        tmpl = pn.template.FastListTemplate(
            title=self.title,
            sidebar=[self.sidebar],
            main=[pn.Spacer(min_height=400)],
            sidebar_width=220,
        )
        dynamic_main = pn.bind(self._view_for, self.sidebar.param.value)
        tmpl.main[:] = [pn.panel(dynamic_main, sizing_mode="stretch_both")]

        self._template = tmpl
        return tmpl


# Legacy Panel entrypoint placeholder.
# This repo's UI is Streamlit (see app.py). If you need to resurrect Panel,
# wire it up here without external project dependencies.
APP = None
