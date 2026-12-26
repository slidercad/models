"""Size of a hex or square nut.

The presets are standard sizes, a jam (thin), a full hex and a square nut for each thread that has one. If
yours differs, save its size as a preset; every model that uses this spec can then pick it.
"""

from __future__ import annotations

__role__ = "spec"

from dataclasses import dataclass
from typing import Literal

from slidercad import param


@dataclass
class NutParams:
    """Size of a hex or square nut."""

    thread_diameter: float = param(
        description="Outer diameter of the thread of the bolt the nut fits", unit="mm", min=1.0, max=12.0, step=0.01
    )
    shape: Literal["hex", "square"] = param(description="Six sides or four")
    width: float = param(
        label="Width Across Flats",
        description="Measure between two opposite sides",
        unit="mm",
        min=3.0,
        max=20.0,
        step=0.01,
    )
    height: float = param(
        description="Thickness of the nut; a jam nut is the thin one", unit="mm", min=0.8, max=10.0, step=0.01
    )
