"""Backwards-compatible Settings view.

The Settings view implementation now lives in `blending.app.views.setting`.
Keep this module so existing imports keep working.
"""

from blending.app.views.setting import render


__all__ = ["render"]
