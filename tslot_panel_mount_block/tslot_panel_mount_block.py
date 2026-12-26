"""Holds a panel flush with a T-slot frame, locking into the slot with a quarter turn.

Prints as two parts, the block and its lug, joined by a sliding dovetail.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from build123d import (
    Align,
    Axis,
    Box,
    BuildPart,
    BuildSketch,
    Color,
    Compound,
    Cone,
    Cylinder,
    Locations,
    Mode,
    Part,
    Plane,
    Pos,
    Rot,
    SlotCenterToCenter,
    extrude,
    fillet,
    insert,
)
from slidercad import group, param, register_libraries

register_libraries(__file__)
from components.tslot_extrusion import reference_extrusion
from components.tslot_quarter_turn_lug import (
    DovetailSpec,
    TSlotQuarterTurnLugParams,
    compute_dovetail_spec,
    create_lug_dovetail_socket,
    create_tslot_quarter_turn_lug,
    lug_profile_compatible,
    min_z_top_for_vertical_dovetail,
    orient_lug_for_print,
)
from helpers.fasteners import create_internal_thread_features, reference_insert
from specs.heat_set_insert import HeatSetInsertParams
from specs.machine_screw import MachineScrewParams
from specs.tslot_profile import TSlotProfileParams

MODEL_NAME: str = "T-Slot Panel Mount Block"

_MIN_DOVETAIL_DEPTH: float = 2.2
# Solid kept between the dovetail socket and the bolt hole or nut pocket, and in front of a pocket.
_WALL: float = 2.0
# Solid kept in front of a round hole.
_HOLE_WALL: float = 1.0


def _flush_room(profile: TSlotProfileParams, p: TSlotPanelMountBlockParams) -> float:
    """The most that panel thickness and setback can add up to with room left for the dovetail above the lug."""
    min_z_top = min_z_top_for_vertical_dovetail(p.lug, profile, depth=_MIN_DOVETAIL_DEPTH)
    return profile.profile_width / 2.0 - min_z_top - 0.05


def _max_flush_panel_thickness(profile: TSlotProfileParams, p: TSlotPanelMountBlockParams) -> float:
    return _flush_room(profile, p) - p.panel.flush_offset


def _profile_compatible(profile: TSlotProfileParams, p: TSlotPanelMountBlockParams) -> str | None:
    reason = lug_profile_compatible(profile, p.lug)
    if reason is not None:
        return reason
    max_panel = _max_flush_panel_thickness(profile, p)
    if p.panel.panel_thickness > max_panel:
        if max_panel < 1.5:
            return f"Too narrow ({profile.profile_width:g} mm) for current panel and setback"
        return f"Too narrow for {p.panel.panel_thickness:g} mm flush panel (max {max_panel:.1f} mm)"
    return None


def _panel_screw_compatible(screw: MachineScrewParams, p: TSlotPanelMountBlockParams) -> str | None:
    ftype = p.fastener.fastener_type
    if ftype == "printed_thread":
        if screw.pitch is None:
            return "No thread pitch listed"
        if screw.major_diameter < 3.0:
            return "Too small for printed threads"
        if screw.major_diameter + p.fastener.thread_clearance > p.panel.block_length - 4.0:
            return "Too wide for block length"
    elif ftype == "self_tapping" and screw.pilot_diameter + p.fastener.tap_clearance > p.panel.block_length - 4.0:
        return "Too wide for block length"
    return None


def _floor_tenth(value: float) -> float:
    return math.floor(value * 10.0 + 1e-6) / 10.0


def _ceil_tenth(value: float) -> float:
    return math.ceil(value * 10.0 - 1e-6) / 10.0


def _front_wall(fastener: PanelFastenerParams) -> float:
    """Solid to keep between the hole or nut pocket and the front of the block."""
    if fastener.fastener_type == "square_nut":
        return _WALL
    if fastener.fastener_type == "heat_set_insert":
        return fastener.insert.min_wall
    return _HOLE_WALL


def _socket_wall(p: TSlotPanelMountBlockParams) -> float:
    """Solid to keep between the dovetail socket and the hole or nut pocket."""
    if p.fastener.fastener_type != "heat_set_insert":
        return _WALL
    # An insert asks for more, as far as the block has room for it on both sides of the hole.
    wall = p.fastener.insert.min_wall
    room = p.panel.block_depth - _MIN_DOVETAIL_DEPTH - 2.0 * _hole_radius(p.fastener) - wall
    return max(_WALL, min(wall, room))


def _max_bolt_center(p: TSlotPanelMountBlockParams) -> float:
    """The furthest the bolt can be from the slot face with a wall left in front of its hole or nut pocket."""
    return p.panel.block_depth - _hole_radius(p.fastener) - _front_wall(p.fastener)


def _min_bolt_slider(p: TSlotPanelMountBlockParams) -> float:
    # Nearer than this, the bolt stays put to clear the dovetail socket.
    return max(8.5, _ceil_tenth(_MIN_DOVETAIL_DEPTH + _socket_wall(p) + _hole_radius(p.fastener)))


def _max_bolt_slider(p: TSlotPanelMountBlockParams) -> float:
    return max(_min_bolt_slider(p), min(30.0, _floor_tenth(_max_bolt_center(p))))


def _min_block_length(p: TSlotPanelMountBlockParams) -> float:
    if p.fastener.fastener_type == "heat_set_insert":
        insert_room = p.fastener.insert.hole_diameter + 2.0 * p.fastener.insert.min_wall
        return max(18.0, math.ceil(insert_room * 2.0 - 1e-6) / 2.0)
    return 18.0


def _min_block_depth(p: TSlotPanelMountBlockParams) -> float:
    if p.fastener.fastener_type == "square_nut":
        pocket_w = p.fastener.nut_width + p.fastener.nut_clearance
        return max(18.0, _ceil_tenth(_MIN_DOVETAIL_DEPTH + pocket_w + 2.0 * _WALL))
    return 18.0


def _max_nut_width(p: TSlotPanelMountBlockParams) -> float:
    room = p.panel.block_depth - _MIN_DOVETAIL_DEPTH - 2.0 * _WALL - p.fastener.nut_clearance
    return max(5.0, min(16.0, _floor_tenth(room)))


def _max_panel_slider(p: TSlotPanelMountBlockParams) -> float:
    return round(max(1.5, min(15.0, _max_flush_panel_thickness(p.profile, p))), 2)


def _max_flush_offset_slider(p: TSlotPanelMountBlockParams) -> float:
    room = _flush_room(p.profile, p) - p.panel.panel_thickness
    return max(-5.0, min(10.0, _floor_tenth(room)))


@dataclass
class PanelBlockCoreParams:
    """Panel position, block size and which parts to export."""

    part_mode: Literal["print_plate", "assembled", "block", "lug"] = param(
        "print_plate", label="Part Output", description="Both parts ready to print, an assembled view, or one part"
    )
    panel_thickness: float = param(
        6.35,
        label="Panel Thickness",
        description="Measure your panel; its outer face sits flush with the extrusion",
        unit="mm",
        min=1.5,
        max=_max_panel_slider,
        step=0.05,
    )
    flush_offset: float = param(
        0.0,
        label="Flush Setback Offset",
        description="Sets the panel further in, for a gasket or recess",
        unit="mm",
        min=-5.0,
        max=_max_flush_offset_slider,
        step=0.1,
    )
    block_length: float = param(
        26.0,
        label="Block Length (Along Slot)",
        description="Length of the block parallel to the extrusion slot",
        unit="mm",
        min=_min_block_length,
        max=50.0,
        step=0.5,
    )
    block_depth: float = param(
        22.0,
        label="Block Depth (From Extrusion)",
        description="How far the block reaches into the panel opening",
        unit="mm",
        min=_min_block_depth,
        max=40.0,
        step=0.5,
    )
    bolt_edge_offset: float = param(
        13.0,
        label="Bolt Center Offset",
        description="Distance from the extrusion slot face to the panel bolt centerline",
        unit="mm",
        min=_min_bolt_slider,
        max=_max_bolt_slider,
        step=0.1,
    )
    top_wall_thickness: float = param(
        2.6,
        label="Roof Thickness Above Nut",
        description="Solid wall thickness between panel mounting face and square nut pocket",
        unit="mm",
        min=1.6,
        max=6.0,
        step=0.1,
        when={"fastener.fastener_type": "square_nut"},
    )


@dataclass
class PanelFastenerParams:
    """How the panel bolts to the block."""

    fastener_type: Literal["printed_thread", "self_tapping", "heat_set_insert", "square_nut"] = param(
        "printed_thread",
        label="Fastener Style",
        description="Printed threads, self-tapping hole, heat-set insert, or captive square nut",
    )
    screw: MachineScrewParams = group(
        MachineScrewParams,
        preset="m6",
        label="Panel Screw",
        description="Pick a screw size, or add your own in Machine Screw",
        when={"fastener_type": ["printed_thread", "self_tapping"]},
        compatible=_panel_screw_compatible,
    )
    thread_clearance: float = param(
        0.3,
        label="Thread Fit Clearance",
        description="Extra thread diameter; raise it if the bolt binds",
        unit="mm",
        min=0.0,
        max=0.8,
        step=0.05,
        when={"fastener_type": "printed_thread"},
    )
    tap_clearance: float = param(
        0.0,
        label="Pilot Fit Adjustment",
        description="Lower bites harder; higher is easier to drive",
        unit="mm",
        min=-0.4,
        max=0.6,
        step=0.05,
        when={"fastener_type": "self_tapping"},
    )
    insert: HeatSetInsertParams = group(
        HeatSetInsertParams,
        preset="ruthex_m6",
        label="Heat-Set Insert",
        description="Pick your insert, or add its size in Heat-Set Insert",
        when={"fastener_type": "heat_set_insert"},
    )
    # --- Captive square nut ---
    nut_width: float = param(
        10.0,
        label="Square Nut Width",
        description="Measure the nut across its flats",
        unit="mm",
        min=5.0,
        max=_max_nut_width,
        step=0.1,
        when={"fastener_type": "square_nut"},
    )
    nut_thickness: float = param(
        5.0,
        label="Square Nut Thickness",
        description="Measure your nut: thin and standard ones differ",
        unit="mm",
        min=2.0,
        max=8.0,
        step=0.1,
        when={"fastener_type": "square_nut"},
    )
    nut_clearance: float = param(
        0.3,
        label="Nut Pocket Clearance",
        description="Total clearance added to nut width and thickness",
        unit="mm",
        min=0.1,
        max=0.8,
        step=0.05,
        when={"fastener_type": "square_nut"},
    )
    bolt_hole_diameter: float = param(
        6.6,
        label="Panel Bolt Clearance",
        description="Clearance hole for the panel bolt",
        unit="mm",
        min=3.2,
        max=10.0,
        step=0.1,
        when={"fastener_type": "square_nut"},
    )
    slide_travel: float = param(
        6.0,
        label="Nut Slide Travel",
        description="How far the nut can slide to line up with the panel hole; 0 fixes it",
        unit="mm",
        min=0.0,
        max=16.0,
        step=0.5,
        when={"fastener_type": "square_nut"},
    )


@dataclass
class TSlotPanelMountBlockParams:
    """Parameters for the T-slot panel mount block."""

    profile: TSlotProfileParams = group(TSlotProfileParams, preset="15_series", compatible=_profile_compatible)
    lug: TSlotQuarterTurnLugParams = group(
        TSlotQuarterTurnLugParams, bind={"profile": "profile"}, hide=("test_plug", "test_label", "dovetail_entry")
    )
    panel: PanelBlockCoreParams = group(PanelBlockCoreParams)
    fastener: PanelFastenerParams = group(PanelFastenerParams)


def _resolve_thread(fastener: PanelFastenerParams) -> tuple[float, float]:
    screw = fastener.screw
    pitch = screw.pitch if screw.pitch is not None else max(0.5, round(screw.major_diameter * 0.16, 2))
    return screw.major_diameter, pitch


def _resolve_self_tap(fastener: PanelFastenerParams) -> float:
    return max(1.5, fastener.screw.pilot_diameter + fastener.tap_clearance)


def _hole_radius(fastener: PanelFastenerParams) -> float:
    """Half the width of the hole or nut pocket, measured towards the front of the block."""
    if fastener.fastener_type == "square_nut":
        return (fastener.nut_width + fastener.nut_clearance) / 2.0
    if fastener.fastener_type == "heat_set_insert":
        return fastener.insert.hole_diameter / 2.0
    if fastener.fastener_type == "self_tapping":
        return _resolve_self_tap(fastener) / 2.0
    maj_d, _ = _resolve_thread(fastener)
    return (maj_d + fastener.thread_clearance) / 2.0


@dataclass(frozen=True)
class _Layout:
    z_mount: float
    z_bottom: float
    dovetail: DovetailSpec
    x_bolt: float
    x_pocket_min: float


def _layout(params: TSlotPanelMountBlockParams) -> _Layout:
    """Compute shared block, 45° dovetail, and fastener coordinates."""
    profile = params.profile
    panel = params.panel
    fastener = params.fastener

    z_mount = (profile.profile_width / 2.0) - panel.panel_thickness - panel.flush_offset
    neck_w = max(2.5, profile.slot_opening - 2.0 * params.lug.width_clearance)
    lug_half_z = max(neck_w + 1.2, profile.slot_inner_width - 2.0 * params.lug.cavity_clearance) / 2.0
    radius = _hole_radius(fastener)
    x_center = min(panel.bolt_edge_offset, _max_bolt_center(params))
    x_feature_min = x_center - radius

    if fastener.fastener_type == "square_nut":
        pocket_h = fastener.nut_thickness + fastener.nut_clearance
        pocket_w = fastener.nut_width + fastener.nut_clearance
        nut_z_bottom = z_mount - panel.top_wall_thickness - pocket_h
        z_bottom = min(-lug_half_z, nut_z_bottom - 2.0)
    elif fastener.fastener_type == "heat_set_insert":
        z_bottom = min(-lug_half_z, z_mount - fastener.insert.length - 2.5)
    else:  # self_tapping, printed_thread
        z_bottom = min(-lug_half_z, z_mount - 12.0)

    if z_mount <= z_bottom + 6.0:
        raise ValueError("Panel thickness + flush setback leaves insufficient block height inside the extrusion width.")

    dt = compute_dovetail_spec(
        params.lug,
        profile,
        slide_axis="Z",
        max_depth=min(4.2, max(_MIN_DOVETAIL_DEPTH, x_feature_min - _socket_wall(params))),
        max_flare=min(3.2, max(1.2, (panel.block_length - neck_w) / 2.0 - 2.5)),
        z_bottom=z_bottom,
        max_z_top=z_mount,
    )

    if fastener.fastener_type == "square_nut":
        pocket_w = fastener.nut_width + fastener.nut_clearance
        min_x = dt.depth + _WALL
        max_x = panel.block_depth - pocket_w - _WALL
        if max_x < min_x - 1e-6:
            raise ValueError(
                "Block depth is too shallow for a closed-front side-entry square nut pocket; increase block_depth."
            )
        x_pocket_min = min(max_x, max(min_x, x_feature_min))
        x_bolt = x_pocket_min + pocket_w / 2.0
    else:
        x_bolt = max(dt.depth + _socket_wall(params) + radius, x_center)
        x_pocket_min = x_bolt

    return _Layout(z_mount=z_mount, z_bottom=z_bottom, dovetail=dt, x_bolt=x_bolt, x_pocket_min=x_pocket_min)


def _build_main_block(params: TSlotPanelMountBlockParams, lay: _Layout) -> Part:
    """Build the upright main panel block with a 45°-stopped vertical half-dovetail socket."""
    panel = params.panel
    fastener = params.fastener
    block_height = lay.z_mount - lay.z_bottom
    socket_cutter = create_lug_dovetail_socket(lay.dovetail, sweep_width=panel.block_length + 4.0)

    with BuildPart() as block:
        with Locations((0, 0, lay.z_bottom)):
            Box(panel.block_depth, panel.block_length, block_height, align=(Align.MIN, Align.CENTER, Align.MIN))
        outer_v_edges = [e for e in block.edges().filter_by(Axis.Z) if e.center().X > panel.block_depth * 0.5]
        if outer_v_edges:
            fillet(outer_v_edges, radius=2.0)

        insert(socket_cutter, mode=Mode.SUBTRACT)

        if fastener.fastener_type == "square_nut":
            pocket_h = fastener.nut_thickness + fastener.nut_clearance
            pocket_w = fastener.nut_width + fastener.nut_clearance
            nut_z_bottom = lay.z_mount - panel.top_wall_thickness - pocket_h
            nut_z_top = nut_z_bottom + pocket_h
            effective_travel = min(fastener.slide_travel, max(0.0, panel.block_length - pocket_w - 4.0))

            # Side-entry square nut pocket (+Y entry) keeps both -X and +X walls solid
            # so the bridge span stays fixed at pocket_w (~10.3 mm) regardless of slide_travel.
            y_pocket_min = -(pocket_w + effective_travel) / 2.0
            y_pocket_max = panel.block_length / 2.0 + 1.0
            with Locations((lay.x_pocket_min, y_pocket_min, nut_z_bottom)):
                Box(
                    pocket_w,
                    y_pocket_max - y_pocket_min,
                    pocket_h,
                    align=(Align.MIN, Align.MIN, Align.MIN),
                    mode=Mode.SUBTRACT,
                )

            # 2-step bridge ceiling above the nut pocket so the bolt slot never prints in midair:
            # Step 1 bridges across X (pocket_w); Step 2 bridges across Y onto Step 1's shelf.
            step_h = min(0.25, max(0.0, (panel.top_wall_thickness - 1.0) / 2.0))
            slot_total_y = effective_travel + fastener.bolt_hole_diameter
            if step_h >= 0.15:
                with Locations((lay.x_bolt, 0.0, nut_z_top)):
                    Box(
                        pocket_w,
                        slot_total_y,
                        step_h,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                        mode=Mode.SUBTRACT,
                    )
                with Locations((lay.x_bolt, 0.0, nut_z_top + step_h)):
                    Box(
                        fastener.bolt_hole_diameter,
                        slot_total_y,
                        step_h,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                        mode=Mode.SUBTRACT,
                    )

            if effective_travel > 0.0:
                slot_plane = Plane(origin=(lay.x_bolt, 0.0, lay.z_mount + 0.5), x_dir=(0, 1, 0), z_dir=(0, 0, 1))
                with BuildSketch(slot_plane):
                    SlotCenterToCenter(effective_travel, fastener.bolt_hole_diameter)
                extrude(amount=-(block_height + 1.0), mode=Mode.SUBTRACT)
            else:
                with Locations((lay.x_bolt, 0, lay.z_bottom - 0.5)):
                    Cylinder(
                        radius=fastener.bolt_hole_diameter / 2.0,
                        height=block_height + 1.0,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                        mode=Mode.SUBTRACT,
                    )
        elif fastener.fastener_type == "heat_set_insert":
            ins_d = fastener.insert.hole_diameter
            # Room below the insert, so a long bolt does not bottom out.
            bolt_clear = 1.1 * fastener.insert.thread_diameter
            with Locations((lay.x_bolt, 0, lay.z_bottom - 0.5)):
                Cylinder(
                    radius=bolt_clear / 2.0,
                    height=block_height + 1.0,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
            with Locations((lay.x_bolt, 0, lay.z_mount + 0.5)):
                Cylinder(
                    radius=ins_d / 2.0,
                    height=fastener.insert.length + 0.5,
                    align=(Align.CENTER, Align.CENTER, Align.MAX),
                    mode=Mode.SUBTRACT,
                )
            with Locations((lay.x_bolt, 0, lay.z_mount - 0.6)):
                Cone(
                    bottom_radius=ins_d / 2.0,
                    top_radius=ins_d / 2.0 + 0.6,
                    height=0.8,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
        elif fastener.fastener_type == "self_tapping":
            pilot_d = _resolve_self_tap(fastener)
            with Locations((lay.x_bolt, 0, lay.z_bottom - 0.5)):
                Cylinder(
                    radius=pilot_d / 2.0,
                    height=block_height + 1.0,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
            with Locations((lay.x_bolt, 0, lay.z_mount - 0.8)):
                Cone(
                    bottom_radius=pilot_d / 2.0,
                    top_radius=pilot_d / 2.0 + 0.8,
                    height=1.0,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
            with Locations((lay.x_bolt, 0, lay.z_bottom - 0.2)):
                Cone(
                    bottom_radius=pilot_d / 2.0 + 0.5,
                    top_radius=pilot_d / 2.0,
                    height=0.7,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
        else:  # printed_thread
            maj_d, pitch = _resolve_thread(fastener)
            bore_cutter, thread_ridge = create_internal_thread_features(
                major_diameter=maj_d,
                pitch=pitch,
                z_bottom=lay.z_bottom,
                z_top=lay.z_mount,
                clearance=fastener.thread_clearance,
            )
            with Locations((lay.x_bolt, 0, 0)):
                insert(bore_cutter, mode=Mode.SUBTRACT)
                insert(thread_ridge, mode=Mode.ADD)

    part = Pos(0, 0, -lay.z_bottom) * block.part
    part.label = "Panel Mount Block"
    return part


def create_tslot_panel_mount_block(params: TSlotPanelMountBlockParams) -> Part | Compound:
    """Build the support-free 2-piece quarter-turn flush panel mount block."""
    lay = _layout(params)
    mode = params.panel.part_mode

    if mode == "block":
        return _build_main_block(params, lay)

    lug_assembled = create_tslot_quarter_turn_lug(params.lug, dovetail=lay.dovetail)

    if mode == "lug":
        return orient_lug_for_print(lug_assembled, lay.dovetail)

    main_block = _build_main_block(params, lay)

    if mode == "assembled":
        lug_in_place = Pos(0, 0, -lay.z_bottom) * lug_assembled
        lug_in_place.label = "Quarter-Turn Lug Insert"
        return Compound(children=[main_block, lug_in_place])

    # Default: "print_plate" — both pieces sitting flat on Z=0 with clean spacing.
    flat_lug = orient_lug_for_print(lug_assembled, lay.dovetail)
    lug_bb = flat_lug.bounding_box()
    placed_lug = Pos(-lug_bb.min.X, params.panel.block_length / 2.0 + 8.0 - lug_bb.min.Y, 0) * flat_lug
    placed_lug.label = "Quarter-Turn Lug Insert"
    return Compound(children=[main_block, placed_lug])


def preview_tslot_panel_mount_block(params: TSlotPanelMountBlockParams) -> Compound | Part:
    """Context T-slot extrusion bar and mating panel aligned to the active part mode."""
    lay = _layout(params)
    profile = params.profile
    panel = params.panel

    if panel.part_mode == "lug":
        canonical_bar = Pos(-profile.profile_width / 2.0, 0, 0) * Rot(90, 0, 0) * reference_extrusion(profile, 60.0)
        ref_bar = orient_lug_for_print(canonical_bar, lay.dovetail)
        ref_bar.label = "Reference Extrusion"
        return ref_bar

    ref_bar = Pos(-profile.profile_width / 2.0, 0, -lay.z_bottom) * Rot(90, 0, 0) * reference_extrusion(profile, 60.0)
    ref_bar.label = "Reference Extrusion"

    ref_panel = Pos(0.5, 0, lay.z_mount - lay.z_bottom) * Box(
        45.0, 50.0, panel.panel_thickness, align=(Align.MIN, Align.CENTER, Align.MIN)
    )
    ref_panel.label = "Reference Panel"
    ref_panel.color = Color(0.35, 0.62, 0.85, 0.28)
    shapes = [ref_bar, ref_panel]
    if params.fastener.fastener_type == "heat_set_insert":
        brass = params.fastener.insert
        shapes.append(Pos(lay.x_bolt, 0, lay.z_mount - lay.z_bottom - brass.length) * reference_insert(brass))
    return Compound(children=shapes)


def export_filename(params: TSlotPanelMountBlockParams) -> str:
    return (
        f"tslot_panel_mount_block_{params.profile.profile_width:g}mm_"
        f"p{params.panel.panel_thickness:g}mm_"
        f"{params.fastener.fastener_type}_{params.panel.part_mode}"
    )


if __name__ == "__main__":
    from slidercad import main

    main()
