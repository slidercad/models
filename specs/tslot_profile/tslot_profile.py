"""Slot dimensions and usual bolt size of common T-slot extrusions.

To use a bar you measured, save it as a preset: every model that links this spec can pick it.
"""

from __future__ import annotations

__role__ = "spec"
MODEL_NAME: str = "T-Slot Profile"

import math
from dataclasses import dataclass
from typing import Literal

from slidercad import param


@dataclass
class TSlotProfileParams:
    """Slot dimensions and usual bolt size."""

    profile_width: float = param(
        label="Profile Width",
        description="Width of one slot's section, so 1515 and 1530 are the same",
        unit="mm",
        min=15.0,
        max=60.0,
        step=0.05,
    )
    slot_opening: float = param(
        label="Slot Opening", description="Gap between the lips, at the face", unit="mm", min=3.0, max=14.0, step=0.01
    )
    slot_inner_width: float = param(
        label="Slot Cavity Width", description="Widest point behind the lips", unit="mm", min=5.5, max=26.0, step=0.01
    )
    lip_thickness: float = param(
        label="Lip Thickness",
        description="Thickness of the lip a T-nut pulls against",
        unit="mm",
        min=1.0,
        max=8.0,
        step=0.01,
    )
    slot_depth: float = param(
        label="Slot Total Depth",
        description="From the outer face to the slot floor",
        unit="mm",
        min=3.0,
        max=18.0,
        step=0.01,
    )
    slot_floor_width: float = param(
        label="Slot Floor Width",
        description="Between the diagonal webs, ignoring the rounded corners",
        unit="mm",
        min=3.0,
        max=18.0,
        step=0.01,
    )
    drop_lock_angle: float = param(
        label="Drop-Lock Face Angle",
        description="Slope of the outer face toward the slot; 0 if the face is flat",
        unit="°",
        min=0.0,
        max=3.0,
        step=0.1,
    )
    default_bolt: Literal["5/16", "1/4", "M10", "M8", "M6", "M5", "M4", "M3"] = param(
        label="Default Bolt Size", description="Bolt used by models whose bolt size is Auto"
    )

    @property
    def effective_lip_depth(self) -> float:
        """Distance from the outer corner datum to the inner lip tip face."""
        width = max(12.0, self.profile_width)
        half = width / 2.0
        scale = width / 38.1
        slot_open = min(self.slot_opening, width * 0.45)
        inner_w = max(slot_open + 1.0, min(self.slot_inner_width, width - 3.2 * scale))
        corner_r = min(3.18 * scale, max(0.5, (width - inner_w) / 3.0))
        lip_bead_half = min(slot_open / 2.0 + 2.795 * scale, slot_open / 2.0 + (inner_w - slot_open) * 0.42)
        y_lip_ref = (slot_open / 2.0 + lip_bead_half) / 2.0 + 0.39 * scale
        drop_at_lip = max(0.0, (half - corner_r - y_lip_ref) * math.tan(math.radians(max(0.0, self.drop_lock_angle))))
        return self.lip_thickness + drop_at_lip
