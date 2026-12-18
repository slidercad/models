"""Mounting dimensions of a 19-inch or 10-inch equipment rack.

Not every rack follows the standard, 10-inch ones especially. Measure yours and save it as a
preset, and every rack model can use it.
"""

from __future__ import annotations

__role__ = "spec"

from dataclasses import dataclass
from typing import Literal

from slidercad import param

HOLES_PER_UNIT: int = 3


@dataclass
class EquipmentRackParams:
    """Mounting dimensions of an equipment rack."""

    panel_width: float = param(
        description="Full width of a panel made for this rack, ear tip to ear tip",
        unit="mm",
        min=150.0,
        max=600.0,
        step=0.1,
    )
    hole_spacing: float = param(
        description="Distance between the centers of the left and right mounting holes",
        unit="mm",
        min=120.0,
        max=580.0,
        step=0.1,
    )
    rail_opening: float = param(
        description="Clear width between the rails; anything behind a panel has to fit through it",
        unit="mm",
        min=100.0,
        max=560.0,
        step=0.1,
    )
    unit_height: float = param(
        label="1U Height",
        description="Height of one rack unit; measure across several units and divide",
        unit="mm",
        min=40.0,
        max=50.0,
        step=0.01,
    )
    hole_offset: float = param(
        label="First Hole Height",
        description="Distance from the bottom edge of a unit up to the center of its lowest hole",
        unit="mm",
        min=2.0,
        max=12.0,
        step=0.01,
    )
    hole_pitch: float = param(
        description="Distance between the centers of neighboring holes within one unit",
        unit="mm",
        min=10.0,
        max=20.0,
        step=0.005,
    )
    screw_diameter: float = param(
        description="Measure across the outside of the rack screw's thread", unit="mm", min=3.0, max=8.0, step=0.01
    )
    rail_holes: Literal["square", "threaded"] = param(
        description="square: holes for cage nuts. threaded: round holes tapped for the screw"
    )
    square_hole_size: float = param(
        description="Measure across one of the square cage-nut holes, side to side",
        unit="mm",
        min=6.0,
        max=12.0,
        step=0.05,
        when={"rail_holes": "square"},
    )

    def hole_heights(self, units: int) -> list[float]:
        """Heights of every rail hole across ``units`` rack units, from the bottom of the lowest unit."""
        return [
            unit * self.unit_height + self.hole_offset + hole * self.hole_pitch
            for unit in range(units)
            for hole in range(HOLES_PER_UNIT)
        ]
