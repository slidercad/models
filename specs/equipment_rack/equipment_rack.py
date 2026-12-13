"""
Equipment rack mounting specification (EIA-310 and 10-inch racks).

Everything a rack-mounted part needs to know about the rack it goes into: how wide a
panel is, where the mounting holes sit across and up the rails, how much room there is
between the rails, and which screws the rails take. Each model reads the values it needs
and decides the rest itself: how thick to make a panel, how loose to cut its slots.

The presets cover the common racks. Racks that do not follow the standard exactly, and
plenty of 10-inch racks do not, can be measured and saved as your own preset. Every rack
model that links this spec can then be switched to that rack.

A spec holds values only and never builds geometry: `components/rack_rails` draws the rails.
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
        description="Overall front panel width, ear tip to ear tip (19 in = 482.6, 10 in = 254.0)",
        unit="mm",
        min=150.0,
        max=600.0,
        step=0.1,
    )
    hole_spacing: float = param(
        description="Centre-to-centre distance between the left and right mounting holes (19 in = 465.1, 10 in = 236.5)",
        unit="mm",
        min=120.0,
        max=580.0,
        step=0.1,
    )
    rail_opening: float = param(
        description="Clear width between the rails: the most anything behind a panel can be (19 in = 450, 10 in = 222.3)",
        unit="mm",
        min=100.0,
        max=560.0,
        step=0.1,
    )
    unit_height: float = param(
        label="1U Height",
        description="Height of one rack unit (1.75 in)",
        unit="mm",
        min=40.0,
        max=50.0,
        step=0.01,
    )
    hole_offset: float = param(
        label="First Hole Height",
        description="Height of a unit's lowest hole above the unit's bottom edge (1/4 in)",
        unit="mm",
        min=2.0,
        max=12.0,
        step=0.01,
    )
    hole_pitch: float = param(
        description="Distance between the three holes within one unit (5/8 in)",
        unit="mm",
        min=10.0,
        max=20.0,
        step=0.005,
    )
    screw_diameter: float = param(
        description="Major diameter of the rack screws (M6 = 6.0, M5 = 5.0, 12-24 = 5.49, 10-32 = 4.83)",
        unit="mm",
        min=3.0,
        max=8.0,
        step=0.01,
    )
    rail_holes: Literal["square", "threaded"] = param(
        description="square: holes for cage nuts. threaded: round holes tapped for the screw",
    )
    square_hole_size: float = param(
        description="Side of a square cage-nut hole",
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
