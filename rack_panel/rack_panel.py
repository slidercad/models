"""Blank or vented front panel for a 19-inch or 10-inch rack.

It is built standing on its bottom edge: X runs across it, Z runs up and the ribs stand behind
it along +Y. The 3D print layout lays it on its front face.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from build123d import *
from slidercad import export_layout, group, param, register_libraries

register_libraries(__file__)

from components.rack_rails import RackRailsParams, create as create_rack_rails
from specs.equipment_rack import EquipmentRackParams

MODEL_NAME: str = "Rack Panel"


@dataclass
class CoreParams:
    """Size of the panel."""

    units: int = param(1, label="Rack Units", description="Panel height in rack units", unit="U", min=1, max=8, step=1)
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
        0.5,
        description="How much taller each slot is than the rack screw",
        unit="mm",
        min=0.0,
        max=lambda p: _max_slot_growth(p, p.mounting.travel, 2.0, 0.1),
        step=0.1,
    )
    travel: float = param(
        3.0,
        description="Extra slot length across the ear, for rails that are not exactly the standard distance apart",
        unit="mm",
        min=0.0,
        max=lambda p: _max_slot_growth(p, p.mounting.clearance, 8.0, 0.5),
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
        max=40.0,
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
        max=lambda p: _max_vent_margin(p),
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
    """Everything the panel and its preview share, standing on its bottom edge at Z = 0."""

    width: float
    height: float
    corner_radius: float
    slot_sites: list[tuple[float, float]]
    slot_length: float
    slot_height: float
    rib_half_length: float
    rib_thickness: float
    vent_sites: list[float]
    vent_height: float


def _max_slot_length(rack: EquipmentRackParams) -> float:
    """The longest slot that leaves 1 mm of ear outside it and stays in front of the rail."""
    return min(rack.panel_width - rack.hole_spacing - 2.0, rack.hole_spacing - rack.rail_opening)


def _max_slot_growth(p: RackPanelParams, other: float, cap: float, step: float) -> float:
    """How much Travel or Clearance, given the other one, can add before the slot is too long."""
    room = _max_slot_length(p.rack) - p.rack.screw_diameter - other
    return max(0.0, min(cap, round(math.floor(room / step + 1e-6) * step, 6)))


def _vent_room(params: RackPanelParams) -> tuple[float, float]:
    """Half width and height that the ribs and rails leave for the vents and their margin."""
    ribs = params.stiffeners
    height = params.core.units * params.rack.unit_height - params.core.height_clearance
    half_width = params.rack.rail_opening / 2.0
    if ribs.enabled:
        return half_width - ribs.rail_clearance, height - 2.0 * ribs.thickness
    return half_width, height


def _max_vent_margin(p: RackPanelParams) -> float:
    """The widest margin that still leaves one slot, taller than it is wide."""
    half_width, height = _vent_room(p)
    room = min(half_width, height / 2.0) - p.vents.slot_width / 2.0
    # Rounded down to the slider's step, staying clear of a slot exactly as tall as it is wide.
    return max(1.0, min(20.0, math.floor((room - 0.01) * 2.0) / 2.0))


def _layout(params: RackPanelParams) -> _Layout:
    """Place the panel, its slots, ribs and vents from the rack and the panel's own settings."""
    rack = params.rack
    core = params.core
    mount = params.mounting
    ribs = params.stiffeners
    vents = params.vents

    height = core.units * rack.unit_height - core.height_clearance

    # The panel falls height_clearance short of its units, split evenly top and bottom, and sits
    # on Z = 0, so rail hole heights shift down by half of it.
    # Rail holes come in threes per unit; "outer" keeps each unit's top and bottom hole.
    holes = [z - core.height_clearance / 2.0 for z in rack.hole_heights(core.units)]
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
        half_width, room_height = _vent_room(params)
        field_half = half_width - vents.margin
        vent_height = room_height - 2.0 * vents.margin
        pitch = vents.slot_width + vents.web
        count = math.floor((2.0 * field_half + vents.web) / pitch + 1e-9)
        if vent_height <= vents.slot_width or count < 1:
            raise ValueError("No room for ventilation slots: add a rack unit, or reduce Margin or the rib thickness.")
        vent_sites = [(i - (count - 1) / 2.0) * pitch for i in range(count)]

    return _Layout(
        width=rack.panel_width,
        height=height,
        corner_radius=core.corner_radius,
        slot_sites=slot_sites,
        slot_length=slot_length,
        slot_height=slot_height,
        rib_half_length=rib_half,
        rib_thickness=rib_t,
        vent_sites=vent_sites,
        vent_height=vent_height,
    )


def create(params: RackPanelParams) -> Part:
    """Build the rack panel."""
    lay = _layout(params)
    core = params.core
    ribs = params.stiffeners
    z_mid = lay.height / 2.0

    with BuildPart() as panel:
        # Front plate: sketched on XZ, whose normal is -Y, so it extrudes forward from y = 0.
        with BuildSketch(Plane.XZ):
            with Locations((0.0, z_mid)):
                if lay.corner_radius > 0.0:
                    RectangleRounded(lay.width, lay.height, lay.corner_radius)
                else:
                    Rectangle(lay.width, lay.height)
        extrude(amount=core.thickness)

        if ribs.enabled:
            with BuildSketch(Plane.XZ):
                with Locations((0.0, lay.rib_thickness / 2.0), (0.0, lay.height - lay.rib_thickness / 2.0)):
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


@export_layout("3D print")
def print_flat(panel: Part) -> Part:
    """The panel on its front face, with the ribs pointing up."""
    return Rot(X=90) * panel


def reference(params: RackPanelParams) -> Part:
    """Show the rack's front rails behind the panel, as reference geometry only."""
    rails = create_rack_rails(RackRailsParams(rack=params.rack, units=params.core.units))
    # The panel sits on Z = 0, half the height clearance above the bottom of its lowest unit.
    return Pos(0.0, 0.0, -params.core.height_clearance / 2.0) * rails


def export_filename(params: RackPanelParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    inches = round(params.rack.panel_width / 25.4)
    style = "vented" if params.vents.style == "slots" else "blank"
    return f"rack_panel_{params.core.units}u_{inches}in_{style}"


if __name__ == "__main__":
    from slidercad import main

    main()
