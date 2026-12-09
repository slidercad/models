"""
Equipment rack mounting specification (EIA-310 and 10-inch racks).

Everything a rack-mounted part needs to know about the rack it goes into: how wide a
panel is, where the mounting holes sit across and up the rails, how much room there is
between the rails, and which screws the rails take. Each model reads the values it needs
and decides the rest itself: how thick to make a panel, how loose to cut its slots.

The presets cover the common racks. Racks that do not follow the standard exactly, and
plenty of 10-inch racks do not, can be measured and saved as your own preset. Every rack
model that links this spec can then be switched to that rack.

`create_equipment_rack` builds a short section of the two front rails as reference geometry, so a
model can show where its ears and holes land.
"""

from __future__ import annotations

__role__ = "spec"

from dataclasses import dataclass
from typing import Literal

from build123d import (
    Align,
    Box,
    BuildPart,
    BuildSketch,
    Circle,
    Locations,
    Mode,
    Part,
    Plane,
    Rectangle,
    extrude,
)
from slidercad import default_preset, param

# ==============================================================================
# Standardized Export Configuration
# ==============================================================================
EXPORT_STL: bool = False  # Save .stl to repo-root exports/ (default: False)
EXPORT_STEP: bool = False  # Save .step to repo-root exports/ (default: False)

HOLES_PER_UNIT: int = 3


@default_preset(
    "19-inch EIA-310 - M6 Cage Nuts",
    desc="Standard 19-inch rack with square rail holes for M6 cage nuts",
)
@dataclass
class EquipmentRackParams:
    """Mounting dimensions of an equipment rack."""

    panel_width: float = param(
        482.6,
        desc="Overall front panel width, ear tip to ear tip (19 in = 482.6, 10 in = 254.0)",
        unit="mm",
        min=150.0,
        max=600.0,
        step=0.1,
    )
    hole_spacing: float = param(
        465.1,
        desc="Centre-to-centre distance between the left and right mounting holes (19 in = 465.1, 10 in = 236.5)",
        unit="mm",
        min=120.0,
        max=580.0,
        step=0.1,
    )
    rail_opening: float = param(
        450.0,
        desc="Clear width between the rails: the most anything behind a panel can be (19 in = 450, 10 in = 222.3)",
        unit="mm",
        min=100.0,
        max=560.0,
        step=0.1,
    )
    unit_height: float = param(
        44.45,
        label="1U Height",
        desc="Height of one rack unit (1.75 in)",
        unit="mm",
        min=40.0,
        max=50.0,
        step=0.01,
    )
    hole_offset: float = param(
        6.35,
        label="First Hole Height",
        desc="Height of a unit's lowest hole above the unit's bottom edge (1/4 in)",
        unit="mm",
        min=2.0,
        max=12.0,
        step=0.01,
    )
    hole_pitch: float = param(
        15.875,
        desc="Distance between the three holes within one unit (5/8 in)",
        unit="mm",
        min=10.0,
        max=20.0,
        step=0.005,
    )
    screw_diameter: float = param(
        6.0,
        desc="Major diameter of the rack screws (M6 = 6.0, M5 = 5.0, 12-24 = 5.49, 10-32 = 4.83)",
        unit="mm",
        min=3.0,
        max=8.0,
        step=0.01,
    )
    rail_holes: Literal["square", "threaded"] = param(
        "square",
        desc="square: holes for cage nuts. threaded: round holes tapped for the screw",
    )
    square_hole_size: float = param(
        9.5,
        desc="Side of a square cage-nut hole",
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


def create_equipment_rack(
    params: EquipmentRackParams,
    *,
    units: int = 2,
    rail_thickness: float = 2.0,
) -> Part:
    """Build the two front rails across ``units`` rack units, as reference geometry.

    The rack is seen from the front: X runs across it, centred between the rails, Z runs up
    from the bottom of the lowest unit, and the rails' front faces sit on y = 0 with the
    rack's depth behind them, along +Y.
    """
    height = units * params.unit_height
    inner = params.rail_opening / 2.0
    outer = max(params.panel_width / 2.0, params.hole_spacing / 2.0 + params.square_hole_size)
    rail_width = outer - inner
    rail_x = inner + rail_width / 2.0
    hole_sites = [(side * params.hole_spacing / 2.0, z) for side in (-1.0, 1.0) for z in params.hole_heights(units)]

    with BuildPart() as rails:
        with Locations((-rail_x, 0.0, 0.0), (rail_x, 0.0, 0.0)):
            Box(rail_width, rail_thickness, height, align=(Align.CENTER, Align.MIN, Align.MIN))
        with BuildSketch(Plane.XZ):
            with Locations(*hole_sites):
                if params.rail_holes == "square":
                    Rectangle(params.square_hole_size, params.square_hole_size)
                else:
                    Circle(params.screw_diameter / 2.0)
        extrude(amount=rail_thickness + 1.0, both=True, mode=Mode.SUBTRACT)

    assert rails.part is not None, "Failed to build rack rails"
    return rails.part


def export_filename(params: EquipmentRackParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    return f"rack_rails_{round(params.panel_width / 25.4)}in_{params.rail_holes}"


if __name__ == "__main__":
    from slidercad import run_model

    params = EquipmentRackParams()
    run_model(create_equipment_rack(params), export_filename(params), stl=EXPORT_STL, step=EXPORT_STEP)
