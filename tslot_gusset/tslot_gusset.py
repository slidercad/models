"""90° corner bracket for joining two T-slot extrusions."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from build123d import (
    Align,
    BuildPart,
    BuildSketch,
    Compound,
    Location,
    Locations,
    Mode,
    Part,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    Rot,
    extrude,
    insert,
)
from slidercad import group, param, register_libraries

register_libraries(__file__)
from components.tslot_extrusion import reference_extrusion
from helpers.fasteners import ResolvedFastener, countersink_depth, create_fastener_cutout, resolve_fastener
from helpers.tslot import (
    AlignmentTabParams,
    TSlotFastenerParams,
    _floor_step,
    create_alignment_tab,
    slot_center_offsets,
)
from specs.tslot_profile import TSlotProfileParams

MODEL_NAME: str = "T-Slot Corner Gusset"

_MAX_ARM_LENGTH = 300.0
_UNDER_HEAD = 3.5  # plastic left below a recessed bolt head
_BESIDE_HEAD = 1.0  # between a bolt head and a web or rib
_BETWEEN_HEADS = 3.0  # between neighbouring bolt heads, or the slots they slide in
_HOLE_TO_TAB = 1.5
_TAB_LENGTH = 12.0  # create_alignment_tab limits the lead-in chamfer to a quarter of this


@dataclass
class GussetCoreParams:
    """Arm size, width and bracing."""

    holes_x: int = param(
        1,
        label="Holes Along X Arm",
        description="Fastener holes in each slot along the horizontal arm",
        min=1,
        max=6,
        step=1,
    )
    holes_z: int = param(
        1,
        label="Holes Along Z Arm",
        description="Fastener holes in each slot along the vertical arm",
        min=1,
        max=6,
        step=1,
    )
    slot_count: int = param(
        1,
        label="Slot Width Count",
        description="Slots side by side that the bracket covers; use 2 for a double extrusion",
        min=1,
        max=4,
        step=1,
    )
    wall_thickness: float = param(
        8.0,
        label="Wall Thickness",
        description="Thickness of the two mounting flanges",
        unit="mm",
        min=lambda p: _min_wall(p),
        max=20.0,
        step=0.5,
    )
    rib_style: Literal["side_webs", "center_rib", "enclosed", "none"] = param(
        "side_webs",
        label="Rib Style",
        description="Bracing style: side webs, center rib, enclosed solid, or open L-bracket",
    )
    rib_thickness: float = param(
        5.0,
        label="Rib Thickness",
        description="Thickness of side webs or center bracing rib",
        unit="mm",
        min=lambda p: min(2.5, _max_rib_thickness(p)),
        max=lambda p: _max_rib_thickness(p),
        step=0.5,
        when={"rib_style": ["side_webs", "center_rib"]},
    )
    arm_length_x: float | None = param(
        None,
        label="X Arm Length Override",
        description="Auto sizes the arm from its holes and the profile",
        unit="mm",
        min=lambda p: _min_arm_length(p, p.core.holes_x),
        max=_MAX_ARM_LENGTH,
        step=1.0,
    )
    arm_length_z: float | None = param(
        None,
        label="Z Arm Length Override",
        description="Auto sizes the arm from its holes and the profile",
        unit="mm",
        min=lambda p: _min_arm_length(p, p.core.holes_z),
        max=_MAX_ARM_LENGTH,
        step=1.0,
    )
    edge_chamfer: float = param(
        1.0,
        label="Outer Edge Chamfer",
        description="Chamfer on the outer corner and flange tip edges",
        unit="mm",
        min=0.0,
        max=lambda p: _max_edge_chamfer(p),
        step=0.1,
    )


@dataclass
class TSlotGussetParams:
    """Parameters for a 90° T-slot corner gusset bracket."""

    profile: TSlotProfileParams = group(TSlotProfileParams, preset="15_series")
    core: GussetCoreParams = group(GussetCoreParams)
    fastener: TSlotFastenerParams = group(TSlotFastenerParams, params={"head_style": "through"})
    tabs: AlignmentTabParams = group(AlignmentTabParams)

    def max_fastener_head_depth(self) -> float:
        """The deepest recess that leaves enough plastic under the bolt head."""
        return self.core.wall_thickness - _UNDER_HEAD


def _resolve_fastener(params: TSlotGussetParams) -> ResolvedFastener:
    return resolve_fastener(params.fastener, auto_bolt=params.profile.default_bolt)


def _width(params: TSlotGussetParams) -> float:
    return params.core.slot_count * params.profile.profile_width - 0.6


def _min_wall(params: TSlotGussetParams) -> float:
    """The thinnest flange, which still holds the whole cone of a countersunk head."""
    resolved = _resolve_fastener(params)
    if resolved.head_style != "countersunk":
        return 4.0
    return max(4.0, math.ceil((countersink_depth(resolved) + 0.5) * 2.0 - 1e-9) / 2.0)


def _wall(params: TSlotGussetParams) -> float:
    return max(_min_wall(params), params.core.wall_thickness)


def _max_rib_thickness(params: TSlotGussetParams) -> float:
    """The thickest side web or center rib that leaves room for the bolt heads."""
    pitch = params.profile.profile_width
    head_d = _resolve_fastener(params).head_diameter
    if params.core.rib_style != "center_rib":
        room = (pitch - 0.6 - head_d) / 2.0 - _BESIDE_HEAD
    elif params.core.slot_count > 1:
        room = pitch - head_d - 2.0 * _BESIDE_HEAD
    else:
        room = _width(params) * 0.4  # over the bolts, so it is cut away around them instead
    return max(1.0, _floor_step(min(12.0, room), 0.5))


def _max_edge_chamfer(params: TSlotGussetParams) -> float:
    return _floor_step(min(4.0, _wall(params) * 0.3), 0.1)


def _edge_chamfer(params: TSlotGussetParams) -> float:
    return min(params.core.edge_chamfer, _max_edge_chamfer(params))


def _tab_span(params: TSlotGussetParams, resolved: ResolvedFastener) -> tuple[float, float]:
    """Return how far a tab stays from the center of the last hole, and from the end of the arm."""
    from_hole = (resolved.hole_diameter + resolved.slot_elongation) / 2.0 + _HOLE_TO_TAB
    return from_hole, max(1.5, _edge_chamfer(params) + 0.5)


def _arm_spacing(params: TSlotGussetParams, resolved: ResolvedFastener) -> tuple[float, float, float]:
    """Return the least distance from the corner to the first hole, between holes, and from the last hole to the end."""
    head_len = resolved.head_diameter + resolved.slot_elongation
    first = max(
        _wall(params) + resolved.head_diameter * 0.75 + 4.0 + resolved.slot_elongation / 2.0,
        params.profile.profile_width * 0.6,
    )
    end = head_len / 2.0 + 6.0
    if params.tabs.enabled:
        end = max(end, sum(_tab_span(params, resolved)) + _TAB_LENGTH)
    return first, head_len + _BETWEEN_HEADS, end


def _min_arm_length(params: TSlotGussetParams, count: int) -> float:
    first, between, end = _arm_spacing(params, _resolve_fastener(params))
    return min(_MAX_ARM_LENGTH, float(math.ceil(first + (count - 1) * between + end - 1e-9)))


def _compute_arm_holes(
    params: TSlotGussetParams, resolved: ResolvedFastener, count: int, length_override: float | None
) -> tuple[float, list[float]]:
    """Return (arm_length, hole_positions) along an arm starting at 0."""
    first, between, end = _arm_spacing(params, resolved)
    pitch = params.profile.profile_width

    if length_override is None:
        spacing = max(pitch, between)
        holes = [first + i * spacing for i in range(count)]
        return max(pitch, holes[-1] + end), holes

    arm_len = max(first + (count - 1) * between + end, length_override)
    if count == 1:
        return arm_len, [max(first, min(arm_len - end, arm_len * 0.55))]
    spacing = (arm_len - end - first) / (count - 1)
    return arm_len, [first + i * spacing for i in range(count)]


def _layout(params: TSlotGussetParams):
    core = params.core
    resolved = _resolve_fastener(params)
    lx, x_holes = _compute_arm_holes(params, resolved, core.holes_x, core.arm_length_x)
    lz, z_holes = _compute_arm_holes(params, resolved, core.holes_z, core.arm_length_z)
    return resolved, lx, x_holes, lz, z_holes


def _print_transform(params: TSlotGussetParams) -> Location:
    """Orient the gusset for support-free FDM printing flush on Z=0.

    Ribbed styles rest flat on their diagonal hypotenuse (with both arms rising at 45°);
    open L-brackets (rib_style='none') lie flat on their side.
    """
    core = params.core
    if core.rib_style == "none":
        return Pos(0, 0, _width(params) / 2.0) * Rot(-90, 0, 0)

    wall = _wall(params)
    _, lx, _, lz, _ = _layout(params)
    dx = lx - wall
    dz = lz - wall
    theta = math.pi - math.atan2(dz, dx)
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)
    x1 = lx * cos_t + wall * sin_t
    x2 = wall * cos_t + lz * sin_t
    z_hyp = -lx * sin_t + wall * cos_t
    return Pos(-(x1 + x2) / 2.0, 0, -z_hyp) * Rot(0, math.degrees(theta), 0)


def create(params: TSlotGussetParams) -> Part:
    """Build a 90° T-slot corner gusset bracket."""
    core = params.core
    profile = params.profile
    wall = _wall(params)
    width = _width(params)

    resolved, lx, x_holes, lz, z_holes = _layout(params)

    y_slots = slot_center_offsets(core.slot_count, profile.profile_width)
    enclosed = core.rib_style == "enclosed"
    rib_t = min(core.rib_thickness, _max_rib_thickness(params))

    # The chamfers are part of the outline, as seams left by the ribs can make chamfer() fail.
    c = _edge_chamfer(params)
    outline = [(c, 0), (lx - c, 0), (lx, c), (lx, wall), (wall, wall), (wall, lz), (c, lz), (0, lz - c), (0, c)]

    with BuildPart() as bracket:
        with BuildSketch(Plane.XZ):
            Polygon(*dict.fromkeys(outline), align=Align.NONE)
        extrude(amount=width / 2.0, both=True)

        rib_poly = [(wall - 1.0, wall - 1.0), (lx, wall - 1.0), (lx, wall), (wall, lz), (wall - 1.0, lz)]
        if core.rib_style == "side_webs":
            for sign in (-1.0, 1.0):
                y_center = sign * (width / 2.0 - rib_t / 2.0)
                with BuildSketch(Plane.XZ.offset(-y_center)):
                    Polygon(*rib_poly, align=Align.NONE)
                extrude(amount=rib_t / 2.0, both=True)
        elif core.rib_style == "center_rib":
            if core.slot_count == 1:
                # The rib runs over the bolts: clear a channel above each one, and keep only what still touches the arms.
                half = (resolved.head_diameter + resolved.slot_elongation) / 2.0 + _BESIDE_HEAD
                with BuildSketch(Plane.XZ) as rib:
                    Polygon(*rib_poly, align=Align.NONE)
                    for hx in x_holes:
                        with Locations((hx, wall)):
                            Rectangle(2.0 * half, lz, align=(Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
                    for hz in z_holes:
                        with Locations((wall, hz)):
                            Rectangle(lx, 2.0 * half, align=(Align.MIN, Align.CENTER), mode=Mode.SUBTRACT)
                extrude(min(rib.sketch.faces(), key=lambda f: f.bounding_box().min.X), amount=rib_t / 2.0, both=True)
            else:
                for ry in slot_center_offsets(core.slot_count - 1, profile.profile_width):
                    with BuildSketch(Plane.XZ.offset(-ry)):
                        Polygon(*rib_poly, align=Align.NONE)
                    extrude(amount=rib_t / 2.0, both=True)
        elif core.rib_style == "enclosed":
            with BuildSketch(Plane.XZ):
                Polygon(*rib_poly, align=Align.NONE)
            extrude(amount=width / 2.0, both=True)

        # Fasteners through Arm A (Z=0 face, cutting along -Z) and Arm B (X=0 face, cutting along -X).
        for places, reach in (
            ([Pos(hx, hy, 0) for hy in y_slots for hx in x_holes], lz),
            ([Pos(0, hy, hz) * Rot(0, 90, 0) for hy in y_slots for hz in z_holes], lx),
        ):
            cutter = create_fastener_cutout(
                resolved,
                depth=wall,
                head_face_z=wall,
                head_clearance_above=reach if enclosed else 0.5,
                min_remaining_wall=_UNDER_HEAD,
                slot_axis="X",
            )
            with Locations(*places):
                insert(cutter, mode=Mode.SUBTRACT)

        # Anti-rotation alignment tabs.
        if params.tabs.enabled:
            tab = create_alignment_tab(params.tabs, profile, length=_TAB_LENGTH)
            from_hole, from_end = _tab_span(params, resolved)
            tx = (x_holes[-1] + from_hole + lx - from_end) / 2.0
            tz = (z_holes[-1] + from_hole + lz - from_end) / 2.0
            for hy in y_slots:
                insert(Pos(tx, hy, 0) * tab)
                insert(Pos(0, hy, tz) * Rot(0, 90, 0) * tab)

    part = _print_transform(params) * bracket.part
    part.label = "Gusset"
    return part


def reference(params: TSlotGussetParams) -> Compound:
    """90° context T-slot extrusion bar(s) mating with the gusset."""
    profile = params.profile
    pw = profile.profile_width
    _, lx, _, lz, _ = _layout(params)
    y_slots = slot_center_offsets(params.core.slot_count, pw)
    xform = _print_transform(params)

    x_start = -pw
    x_end = max(45.0, lx + 15.0)
    z_start = 0.0
    z_end = max(45.0, lz + 15.0)

    bars: list[Part] = []
    for idx, hy in enumerate(y_slots):
        suffix = f" {idx + 1}" if len(y_slots) > 1 else ""
        bar_x = (
            xform
            * Pos((x_start + x_end) / 2.0, hy, -pw / 2.0)
            * Rot(0, 90, 0)
            * reference_extrusion(profile, x_end - x_start)
        )
        bar_x.label = f"Reference Extrusion X{suffix}"
        bars.append(bar_x)

        bar_z = xform * Pos(-pw / 2.0, hy, (z_start + z_end) / 2.0) * reference_extrusion(profile, z_end - z_start)
        bar_z.label = f"Reference Extrusion Z{suffix}"
        bars.append(bar_z)

    return Compound(children=bars)


def export_filename(params: TSlotGussetParams) -> str:
    return (
        f"tslot_gusset_{params.profile.profile_width:g}mm_"
        f"{params.core.holes_x}x{params.core.holes_z}h_{params.core.rib_style}"
    )


if __name__ == "__main__":
    from slidercad import main

    main()
