"""
Rack panel: a blank or vented front panel for any rack in the Equipment Rack spec.

Covers empty rack units, or vents them. Everything that has to agree with the rack
comes from the shared Equipment Rack spec: the panel width, the unit height, where the mounting
holes sit, how big the screws are, and how much room there is between the rails for the
stiffening ribs on the back. Switch the rack and the whole panel follows, so the same
model makes a 1U blank for a 19-inch rack with cage nuts and a 2U vent for a 10-inch one.

The panel is built standing in the rack: X across it, Z up from the bottom of its lowest
unit, the front face on y = -thickness and the back face on y = 0, with the ribs behind
it along +Y. Lay it on its front face to print. The preview shows the rack's rails.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from build123d import *
from slidercad import base_preset, group, param, register_libraries

register_libraries(__file__)

from components.rack_rails import RackRailsParams, create_rack_rails
from specs.equipment_rack import EquipmentRackParams

MODEL_NAME: str = "Rack Panel"

# ==============================================================================
# Standardized Export Configuration
# ==============================================================================
EXPORT_STL: bool = False  # Save .stl to repo-root exports/ (default: False)
EXPORT_STEP: bool = False  # Save .step to repo-root exports/ (default: False)


@dataclass
class CoreParams:
    """Panel height and front plate."""

    units: int = param(
        1,
        label="Rack Units",
        desc="Panel height in rack units",
        unit="U",
        min=1,
        max=6,
        step=1,
    )
    thickness: float = param(
        3.0,
        desc="Front plate thickness",
        unit="mm",
        min=2.0,
        max=8.0,
        step=0.2,
    )
    height_clearance: float = param(
        0.8,
        desc="Total height taken off the panel so neighbouring panels never bind (EIA-310 panels are 0.79 mm short)",
        unit="mm",
        min=0.0,
        max=3.0,
        step=0.1,
    )
    corner_radius: float = param(
        1.0,
        desc="Rounding on the panel's four corners",
        unit="mm",
        min=0.0,
        max=5.0,
        step=0.5,
    )


@dataclass
class MountingParams:
    """Ear slots, placed on the rail holes of the chosen rack."""

    holes: Literal["outer", "all"] = param(
        "outer",
        label="Holes Per Unit",
        desc="outer: the top and bottom rail hole of every unit, the usual pair. all: every rail hole",
    )
    clearance: float = param(
        0.5,
        desc="Slot height over the rack screw diameter",
        unit="mm",
        min=0.0,
        max=2.0,
        step=0.1,
    )
    travel: float = param(
        3.0,
        desc="Extra slot length across the ear, which takes up rail spacing tolerance",
        unit="mm",
        min=0.0,
        max=8.0,
        step=0.5,
    )


@dataclass
class StiffenerParams:
    """Ribs along the top and bottom of the back face, sized to fit between the rails."""

    enabled: bool = param(
        True,
        desc="Add stiffening ribs behind the panel",
    )
    depth: float = param(
        8.0,
        desc="How far the ribs stand off the back face",
        unit="mm",
        min=2.0,
        max=30.0,
        step=0.5,
        when={"enabled": True},
    )
    thickness: float = param(
        2.4,
        desc="Rib thickness",
        unit="mm",
        min=1.2,
        max=6.0,
        step=0.2,
        when={"enabled": True},
    )
    rail_clearance: float = param(
        1.0,
        desc="Gap between each end of a rib and the rail opening",
        unit="mm",
        min=0.0,
        max=10.0,
        step=0.5,
        when={"enabled": True},
    )


@dataclass
class VentParams:
    """Optional ventilation slots between the ears."""

    style: Literal["none", "slots"] = param(
        "none",
        desc="none: a blank panel. slots: vertical ventilation slots",
    )
    slot_width: float = param(
        3.0,
        desc="Width of each ventilation slot",
        unit="mm",
        min=1.5,
        max=10.0,
        step=0.5,
        when={"style": "slots"},
    )
    web: float = param(
        3.0,
        desc="Plastic left between neighbouring slots",
        unit="mm",
        min=1.2,
        max=10.0,
        step=0.2,
        when={"style": "slots"},
    )
    margin: float = param(
        4.0,
        desc="Solid border kept around the slots, inside the ribs and the rail opening",
        unit="mm",
        min=1.0,
        max=20.0,
        step=0.5,
        when={"style": "slots"},
    )


@base_preset(
    "1U Blank Panel",
    desc="1U blank panel with stiffening ribs, for a 19-inch rack with M6 cage nuts",
)
@dataclass
class RackPanelParams:
    """Parameters for a rack front panel."""

    rack: EquipmentRackParams = group(
        EquipmentRackParams,
        preset="rack_19in_m6",
        desc="The rack this panel fits: sets its width, height, hole positions, screw size and rib length",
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
    """Build a rack front panel with ear slots, optional ribs and optional vents."""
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
                    (0.0, lay.z_bottom + lay.rib_thickness / 2.0),
                    (0.0, lay.z_top - lay.rib_thickness / 2.0),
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
    from slidercad import run_model

    params = RackPanelParams()
    run_model(create_rack_panel(params), export_filename(params), stl=EXPORT_STL, step=EXPORT_STEP)
