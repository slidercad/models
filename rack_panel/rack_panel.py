"""Blank or vented front panel for a 19-inch or 10-inch rack.

It is built standing in the rack: X runs across it, Z runs up from the bottom of its lowest
unit, and the ribs stand behind it along +Y. Lay it on its front face to print.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from build123d import *
from slidercad import group, param, register_libraries

register_libraries(__file__)

from components.rack_rails import RackRailsParams, create_rack_rails
from specs.equipment_rack import EquipmentRackParams

MODEL_NAME: str = "Rack Panel"


@dataclass
class CoreParams:
    """Size of the panel."""

    units: int = param(1, label="Rack Units", description="Panel height in rack units", unit="U", min=1, max=6, step=1)
    thickness: float = param(3.0, description="Thickness of the front plate", unit="mm", min=2.0, max=8.0, step=0.2)
    height_clearance: float = param(
        0.8,
        description="Taken off the total height so neighboring panels do not bind",
        unit="mm",
        min=0.0,
        max=3.0,
        step=0.1,
    )
    corner_radius: float = param(
        1.0, description="Rounds the panel's four corners", unit="mm", min=0.0, max=5.0, step=0.5
    )


@dataclass
class MountingParams:
    """Slots in the ears for the rack screws."""

    holes: Literal["outer", "all"] = param(
        "outer",
        label="Holes Per Unit",
        description="outer: the top and bottom rail hole of every unit. all: every rail hole",
    )
    clearance: float = param(
        0.5, description="How much taller each slot is than the rack screw", unit="mm", min=0.0, max=2.0, step=0.1
    )
    travel: float = param(
        3.0,
        description="Extra slot length across the ear, for rails that are not exactly the standard distance apart",
        unit="mm",
        min=0.0,
        max=8.0,
        step=0.5,
    )


@dataclass
class StiffenerParams:
    """Ribs along the top and bottom of the back that keep the panel from bowing."""

    enabled: bool = param(True, description="Add the ribs")
    depth: float = param(
        8.0,
        description="How far the ribs stand off the back",
        unit="mm",
        min=2.0,
        max=30.0,
        step=0.5,
        when={"enabled": True},
    )
    thickness: float = param(
        2.4, description="How thick each rib is", unit="mm", min=1.2, max=6.0, step=0.2, when={"enabled": True}
    )
    rail_clearance: float = param(
        1.0,
        description="Gap between each end of a rib and the rail",
        unit="mm",
        min=0.0,
        max=10.0,
        step=0.5,
        when={"enabled": True},
    )


@dataclass
class VentParams:
    """Slots that let air through the panel."""

    style: Literal["none", "slots"] = param(
        "none", description="none: a blank panel. slots: vertical ventilation slots"
    )
    slot_width: float = param(
        3.0, description="How wide each slot is", unit="mm", min=1.5, max=10.0, step=0.5, when={"style": "slots"}
    )
    web: float = param(
        3.0,
        description="Plastic left between neighboring slots",
        unit="mm",
        min=1.2,
        max=10.0,
        step=0.2,
        when={"style": "slots"},
    )
    margin: float = param(
        4.0,
        description="Solid border kept around the slots",
        unit="mm",
        min=1.0,
        max=20.0,
        step=0.5,
        when={"style": "slots"},
    )


@dataclass
class RackPanelParams:
    """Parameters for the rack panel."""

    rack: EquipmentRackParams = group(
        EquipmentRackParams,
        preset="rack_19in_m6",
        description="The rack this panel fits; sets its size, hole positions, screw size and rib length",
    )
    core: CoreParams = group(CoreParams)
    mounting: MountingParams = group(MountingParams)
    stiffeners: StiffenerParams = group(StiffenerParams)
    vents: VentParams = group(VentParams)


@dataclass(frozen=True)
class _Layout:
    """Everything the panel and its preview share, in the rack's coordinate frame."""

    width: float
    z_bottom: float
    z_top: float
    corner_radius: float
    slot_sites: list[tuple[float, float]]
    slot_length: float
    slot_height: float
    rib_half_length: float
    rib_thickness: float
    vent_sites: list[float]
    vent_height: float


def _layout(params: RackPanelParams) -> _Layout:
    """Place the panel, its slots, ribs and vents from the rack and the panel's own settings."""
    rack = params.rack
    core = params.core
    mount = params.mounting
    ribs = params.stiffeners
    vents = params.vents

    z_bottom = core.height_clearance / 2.0
    z_top = core.units * rack.unit_height - z_bottom
    height = z_top - z_bottom

    # Rail holes come in threes per unit; "outer" keeps each unit's top and bottom hole.
    holes = rack.hole_heights(core.units)
    if mount.holes == "outer":
        holes = [z for i, z in enumerate(holes) if i % 3 != 1]
    slot_height = rack.screw_diameter + mount.clearance
    slot_length = slot_height + mount.travel
    if rack.hole_spacing / 2.0 + slot_length / 2.0 > rack.panel_width / 2.0:
        raise ValueError(
            f"A {slot_length:g} mm slot on {rack.hole_spacing:g} mm hole spacing runs off a "
            f"{rack.panel_width:g} mm panel: reduce Travel or Clearance, or check the rack's widths."
        )
    slot_sites = [(side * rack.hole_spacing / 2.0, z) for side in (-1.0, 1.0) for z in holes]

    # Anything behind the panel has to fit between the rails.
    inside_half = rack.rail_opening / 2.0
    rib_half = inside_half - ribs.rail_clearance if ribs.enabled else 0.0
    rib_t = ribs.thickness if ribs.enabled else 0.0
    if ribs.enabled and rib_half <= 0.0:
        raise ValueError("The rail clearance leaves no room for the ribs: reduce Rail Clearance.")

    vent_sites: list[float] = []
    vent_height = 0.0
    if vents.style == "slots":
        field_half = (rib_half if ribs.enabled else inside_half) - vents.margin
        vent_height = height - 2.0 * (rib_t + vents.margin)
        pitch = vents.slot_width + vents.web
        count = math.floor((2.0 * field_half + vents.web) / pitch + 1e-9)
        if vent_height <= vents.slot_width or count < 1:
            raise ValueError("No room for ventilation slots: add a rack unit, or reduce Margin or the rib thickness.")
        vent_sites = [(i - (count - 1) / 2.0) * pitch for i in range(count)]

    return _Layout(
        width=rack.panel_width,
        z_bottom=z_bottom,
        z_top=z_top,
        corner_radius=max(0.0, min(core.corner_radius, height / 2.0 - 0.1)),
        slot_sites=slot_sites,
        slot_length=slot_length,
        slot_height=slot_height,
        rib_half_length=rib_half,
        rib_thickness=rib_t,
        vent_sites=vent_sites,
        vent_height=vent_height,
    )


def create_rack_panel(params: RackPanelParams) -> Part:
    """Build the rack panel."""
    lay = _layout(params)
    core = params.core
    ribs = params.stiffeners
    z_mid = (lay.z_bottom + lay.z_top) / 2.0
    height = lay.z_top - lay.z_bottom

    with BuildPart() as panel:
        # Front plate: sketched on XZ, whose normal is -Y, so it extrudes forward from y = 0.
        with BuildSketch(Plane.XZ):
            with Locations((0.0, z_mid)):
                if lay.corner_radius > 0.0:
                    RectangleRounded(lay.width, height, lay.corner_radius)
                else:
                    Rectangle(lay.width, height)
        extrude(amount=core.thickness)

        if ribs.enabled:
            with BuildSketch(Plane.XZ):
                with Locations(
                    (0.0, lay.z_bottom + lay.rib_thickness / 2.0), (0.0, lay.z_top - lay.rib_thickness / 2.0)
                ):
                    Rectangle(2.0 * lay.rib_half_length, lay.rib_thickness)
            extrude(amount=ribs.depth, dir=(0, 1, 0))

        with BuildSketch(Plane.XZ):
            with Locations(*lay.slot_sites):
                SlotOverall(lay.slot_length, lay.slot_height)
            if lay.vent_sites:
                with Locations(*[(x, z_mid) for x in lay.vent_sites]):
                    SlotOverall(lay.vent_height, params.vents.slot_width, rotation=90)
        extrude(amount=core.thickness + 1.0, both=True, mode=Mode.SUBTRACT)

    assert panel.part is not None, "Failed to build rack panel"
    return panel.part


def preview_rack_panel(params: RackPanelParams) -> Part:
    """Show the rack's front rails behind the panel, as reference geometry only."""
    return create_rack_rails(RackRailsParams(rack=params.rack, units=params.core.units))


def export_filename(params: RackPanelParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    inches = round(params.rack.panel_width / 25.4)
    style = "vented" if params.vents.style == "slots" else "blank"
    return f"rack_panel_{params.core.units}u_{inches}in_{style}"


if __name__ == "__main__":
    from slidercad import main

    main()
