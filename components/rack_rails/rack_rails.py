"""Front rails of an equipment rack, drawn with their mounting holes.

Models use them in previews to show where ears and holes land. The rack comes from the
`equipment_rack` spec.
"""

from __future__ import annotations

# ==============================================================================
# SliderCAD Discovery
# ==============================================================================
__role__ = "component"

from dataclasses import dataclass

from build123d import Align, Box, BuildPart, BuildSketch, Circle, Locations, Mode, Part, Plane, Rectangle, extrude
from slidercad import group, param

from specs.equipment_rack import EquipmentRackParams


@dataclass
class RackRailsParams:
    """A section of the two front rails of a rack."""

    rack: EquipmentRackParams = group(
        EquipmentRackParams,
        preset="rack_19in_m6",
        description="Pick a rack, or add your own measured rack to the Equipment Rack spec",
    )
    units: int = param(2, description="Height of rail to draw, in rack units", unit="U", min=1, max=12, step=1)
    rail_thickness: float = param(
        2.0, description="How thick the rails are, front to back", unit="mm", min=1.0, max=6.0, step=0.1
    )


def create_rack_rails(params: RackRailsParams) -> Part:
    """Build the two front rails across ``params.units`` rack units.

    The rack is seen from the front: X runs across it, centred between the rails, Z runs up
    from the bottom of the lowest unit, and the rails' front faces sit on y = 0 with the
    rack's depth behind them, along +Y.
    """
    rack = params.rack
    height = params.units * rack.unit_height
    inner = rack.rail_opening / 2.0
    outer = max(rack.panel_width / 2.0, rack.hole_spacing / 2.0 + rack.square_hole_size)
    rail_width = outer - inner
    rail_x = inner + rail_width / 2.0
    hole_sites = [(side * rack.hole_spacing / 2.0, z) for side in (-1.0, 1.0) for z in rack.hole_heights(params.units)]

    with BuildPart() as rails:
        with Locations((-rail_x, 0.0, 0.0), (rail_x, 0.0, 0.0)):
            Box(rail_width, params.rail_thickness, height, align=(Align.CENTER, Align.MIN, Align.MIN))
        with BuildSketch(Plane.XZ):
            with Locations(*hole_sites):
                if rack.rail_holes == "square":
                    Rectangle(rack.square_hole_size, rack.square_hole_size)
                else:
                    Circle(rack.screw_diameter / 2.0)
        extrude(amount=params.rail_thickness + 1.0, both=True, mode=Mode.SUBTRACT)

    assert rails.part is not None, "Failed to build rack rails"
    return rails.part


def export_filename(params: RackRailsParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    return f"rack_rails_{round(params.rack.panel_width / 25.4)}in_{params.rack.rail_holes}"


if __name__ == "__main__":
    from slidercad import main

    main()
