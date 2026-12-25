"""Flat straight, L, T or cross plate for joining T-slot extrusions."""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import Literal

from build123d import (
    Align,
    Axis,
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
    chamfer,
    extrude,
    fillet,
    insert,
)
from slidercad import group, param, register_libraries

register_libraries(__file__)
from components.tslot_extrusion import reference_extrusion
from helpers.fasteners import create_fastener_cutout, resolve_fastener
from helpers.tslot import AlignmentTabParams, TSlotFastenerParams, create_alignment_tab
from specs.tslot_profile import TSlotProfileParams

MODEL_NAME: str = "T-Slot Joining Plate"


@dataclass
class JoiningPlateCoreParams:
    """Plate shape, hole counts, thickness, and edge finishing."""

    shape: Literal["straight", "L", "T", "cross"] = param(
        "straight",
        label="Plate Shape",
        description="Straight joins end to end; the others join extrusions where they meet",
    )
    holes_x: int = param(
        2, label="Holes Along X", description="Number of holes along the primary horizontal arm", min=2, max=8, step=1
    )
    holes_y: int = param(
        2,
        label="Holes Along Y",
        description="Number of holes along the perpendicular arm",
        min=2,
        max=6,
        step=1,
        when={"shape": ["L", "T", "cross"]},
    )
    gusset_corner: bool = param(
        False,
        label="Corner Web Gusset",
        description="Fill the inside corner(s) with a triangular stiffening web",
        when={"shape": ["L", "T"]},
    )
    plate_thickness: float = param(
        6.0,
        label="Plate Thickness",
        description="Overall thickness of the joining plate",
        unit="mm",
        min=2.5,
        max=15.0,
        step=0.5,
    )
    width_override: float | None = param(
        None,
        label="Arm Width Override",
        description="Auto is slightly narrower than the extrusion",
        unit="mm",
        min=12.0,
        max=80.0,
        step=0.5,
    )
    hole_pitch_override: float | None = param(
        None,
        label="Hole Pitch Override",
        description="Distance between hole centers; Auto uses the extrusion width",
        unit="mm",
        min=15.0,
        max=80.0,
        step=0.5,
    )
    corner_radius: float = param(
        3.0,
        label="Corner Radius",
        description="2D fillet radius on outer plate corners",
        unit="mm",
        min=0.0,
        max=12.0,
        step=0.5,
    )
    top_chamfer: float = param(
        0.8,
        label="Top Edge Chamfer",
        description="Chamfer around the top outer perimeter of the plate",
        unit="mm",
        min=0.0,
        max=3.0,
        step=0.1,
    )


@dataclass
class TSlotJoiningPlateParams:
    """Parameters for a T-slot joining plate."""

    profile: TSlotProfileParams = group(TSlotProfileParams, preset="15_series")
    core: JoiningPlateCoreParams = group(JoiningPlateCoreParams)
    fastener: TSlotFastenerParams = group(TSlotFastenerParams, params={"head_style": "through"})
    tabs: AlignmentTabParams = group(AlignmentTabParams)


def _compute_layout(
    core: JoiningPlateCoreParams, pitch: float, arm_w: float
) -> tuple[
    list[tuple[float, float, float, float]],
    list[list[tuple[float, float]]],
    list[tuple[float, float, Literal["X", "Y"]]],
]:
    """Return (arm_rects, gusset_triangles, holes) in XY."""
    half_w = arm_w / 2.0
    rects: list[tuple[float, float, float, float]] = []
    tris: list[list[tuple[float, float]]] = []
    holes: list[tuple[float, float, Literal["X", "Y"]]] = []

    if core.shape == "straight":
        x_coords = [(i - (core.holes_x - 1) / 2.0) * pitch for i in range(core.holes_x)]
        rects.append((x_coords[0] - half_w, x_coords[-1] + half_w, -half_w, half_w))
        holes = [(x, 0.0, "X") for x in x_coords]
    elif core.shape == "L":
        x_max = (core.holes_x - 1) * pitch + half_w
        y_max = (core.holes_y - 1) * pitch + half_w
        rects.append((-half_w, x_max, -half_w, half_w))
        rects.append((-half_w, half_w, -half_w, y_max))
        if core.gusset_corner:
            gx = min(pitch, (core.holes_x - 1) * pitch)
            gy = min(pitch, (core.holes_y - 1) * pitch)
            tris.append([(half_w, half_w), (half_w + gx, half_w), (half_w, half_w + gy)])
        holes.append((0.0, 0.0, "X"))
        holes.extend((i * pitch, 0.0, "X") for i in range(1, core.holes_x))
        holes.extend((0.0, j * pitch, "Y") for j in range(1, core.holes_y))
    elif core.shape == "T":
        x_coords = [(i - (core.holes_x - 1) / 2.0) * pitch for i in range(core.holes_x)]
        y_min = -((core.holes_y - 1) * pitch + half_w)
        rects.append((x_coords[0] - half_w, x_coords[-1] + half_w, -half_w, half_w))
        rects.append((-half_w, half_w, y_min, half_w))
        if core.gusset_corner:
            gx = min(pitch, max(0.0, x_coords[-1]))
            gy = min(pitch, (core.holes_y - 1) * pitch)
            if gx > 1.0 and gy > 1.0:
                tris.append([(half_w, -half_w), (half_w + gx, -half_w), (half_w, -half_w - gy)])
                tris.append([(-half_w, -half_w), (-half_w - gx, -half_w), (-half_w, -half_w - gy)])
        holes.extend((x, 0.0, "X") for x in x_coords)
        holes.extend((0.0, -j * pitch, "Y") for j in range(1, core.holes_y))
    else:  # cross
        x_coords = [(i - (core.holes_x - 1) / 2.0) * pitch for i in range(core.holes_x)]
        # Keep perpendicular Y holes clear of the butt-joint seams at Y = ±profile_width / 2.
        y_per_side = core.holes_y // 2
        y_coords = [-j * pitch for j in range(y_per_side, 0, -1)]
        if core.holes_y % 2 == 1:
            y_coords.append(0.0)
        y_coords.extend(j * pitch for j in range(1, y_per_side + 1))
        rects.append((x_coords[0] - half_w, x_coords[-1] + half_w, -half_w, half_w))
        rects.append((-half_w, half_w, y_coords[0] - half_w, y_coords[-1] + half_w))
        seen: set[tuple[float, float]] = set()
        for x in x_coords:
            key = (round(x, 4), 0.0)
            seen.add(key)
            holes.append((x, 0.0, "X"))
        for y in y_coords:
            key = (0.0, round(y, 4))
            if key not in seen:
                seen.add(key)
                holes.append((0.0, y, "Y"))

    return rects, tris, holes


def _layout(params: TSlotJoiningPlateParams):
    core = params.core
    profile = params.profile
    pitch = core.hole_pitch_override if core.hole_pitch_override is not None else profile.profile_width
    arm_w = core.width_override if core.width_override is not None else max(12.0, profile.profile_width - 2.0)
    resolved = resolve_fastener(params.fastener, auto_bolt=profile.default_bolt)
    rects, tris, holes = _compute_layout(core, pitch, arm_w)
    return pitch, arm_w, resolved, rects, tris, holes


def _print_transform(params: TSlotJoiningPlateParams) -> Location:
    """Keep the flat plate face on Z=0 (flip upside-down when alignment tabs protrude)."""
    if params.tabs.enabled:
        return Pos(0, 0, params.core.plate_thickness) * Rot(180, 0, 0)
    return Location()


def create_tslot_joining_plate(params: TSlotJoiningPlateParams) -> Part:
    """Build a parametric T-slot joining plate."""
    core = params.core
    profile = params.profile
    pitch, arm_w, resolved, rects, tris, holes = _layout(params)

    with BuildPart() as plate:
        with BuildSketch(Plane.XY) as sk:
            for x_min, x_max, y_min, y_max in rects:
                with Locations(((x_min + x_max) / 2.0, (y_min + y_max) / 2.0)):
                    Rectangle(x_max - x_min, y_max - y_min)
            for tri in tris:
                Polygon(*tri, align=Align.NONE)

            safe_r = min(core.corner_radius, arm_w * 0.4)
            if safe_r > 0.1 and sk.vertices():
                fillet(sk.vertices(), radius=safe_r)

        extrude(amount=core.plate_thickness)

        for hx, hy, axis in holes:
            cutter = create_fastener_cutout(
                resolved,
                depth=core.plate_thickness,
                head_face_z=core.plate_thickness,
                min_remaining_wall=2.0,
                slot_axis=axis,
            )
            with Locations((hx, hy, 0)):
                insert(cutter, mode=Mode.SUBTRACT)

        if params.tabs.enabled:
            hole_clear = resolved.hole_diameter + resolved.slot_elongation + 4.0
            tab_len = max(5.0, pitch - hole_clear)
            tab_part = create_alignment_tab(params.tabs, profile, length=tab_len)
            x_holes = sorted(hx for hx, hy, _ in holes if abs(hy) < 1e-4)
            y_holes = sorted(hy for hx, hy, _ in holes if abs(hx) < 1e-4)
            joint_half = profile.profile_width / 2.0 + 1.0

            for x0, x1 in itertools.pairwise(x_holes):
                mid_x = (x0 + x1) / 2.0
                if all(((hx - mid_x) ** 2 + hy**2) ** 0.5 > (hole_clear / 2.0) for hx, hy, _ in holes):
                    insert(Pos(mid_x, 0, 0) * tab_part)

            for y0, y1 in itertools.pairwise(y_holes):
                mid_y = (y0 + y1) / 2.0
                # Skip tabs that would cross the perpendicular X-bar butt joint at |Y| <= pw/2.
                if abs(mid_y) - tab_len / 2.0 < joint_half:
                    continue
                if all((hx**2 + (hy - mid_y) ** 2) ** 0.5 > (hole_clear / 2.0) for hx, hy, _ in holes):
                    insert(Pos(0, mid_y, 0) * Rot(0, 0, 90) * tab_part)

        safe_chamfer = min(core.top_chamfer, core.plate_thickness * 0.3)
        if safe_chamfer > 0.05:
            top_face = plate.faces().sort_by(Axis.Z)[-1]
            chamfer(top_face.outer_wire().edges(), length=safe_chamfer)

    part = _print_transform(params) * plate.part
    part.label = "Joining Plate"
    return part


def preview_tslot_joining_plate(params: TSlotJoiningPlateParams) -> Compound | Part:
    """Context T-slot extrusion bar(s) mating with the joining plate."""
    core = params.core
    profile = params.profile
    pw = profile.profile_width
    _, _, _, rects, _, _ = _layout(params)
    xform = _print_transform(params)

    x_min = min(r[0] for r in rects)
    x_max = max(r[1] for r in rects)
    y_min = min(r[2] for r in rects)
    y_max = max(r[3] for r in rects)

    bars: list[Part] = []

    if core.shape == "L":
        bx_min = -pw / 2.0
        bx_max = max(pw / 2.0 + 20.0, x_max + 15.0)
        bar_x = (
            xform
            * Pos((bx_min + bx_max) / 2.0, 0, -pw / 2.0)
            * Rot(0, 90, 0)
            * reference_extrusion(profile, bx_max - bx_min)
        )
        bar_x.label = "Reference Extrusion X"
        bars.append(bar_x)

        by_min = pw / 2.0
        by_max = max(by_min + 20.0, y_max + 15.0)
        bar_y = (
            xform
            * Pos(0, (by_min + by_max) / 2.0, -pw / 2.0)
            * Rot(90, 0, 0)
            * reference_extrusion(profile, by_max - by_min)
        )
        bar_y.label = "Reference Extrusion Y"
        bars.append(bar_y)
    else:
        bx_min = x_min - 15.0
        bx_max = x_max + 15.0
        bar_x = (
            xform
            * Pos((bx_min + bx_max) / 2.0, 0, -pw / 2.0)
            * Rot(0, 90, 0)
            * reference_extrusion(profile, max(80.0, bx_max - bx_min))
        )
        bar_x.label = "Reference Extrusion X"
        bars.append(bar_x)

        if core.shape in ("T", "cross"):
            by_max = -pw / 2.0
            by_min = min(by_max - 20.0, y_min - 15.0)
            bar_y_neg = (
                xform
                * Pos(0, (by_min + by_max) / 2.0, -pw / 2.0)
                * Rot(90, 0, 0)
                * reference_extrusion(profile, by_max - by_min)
            )
            bar_y_neg.label = "Reference Extrusion -Y"
            bars.append(bar_y_neg)

        if core.shape == "cross":
            by_min = pw / 2.0
            by_max = max(by_min + 20.0, y_max + 15.0)
            bar_y_pos = (
                xform
                * Pos(0, (by_min + by_max) / 2.0, -pw / 2.0)
                * Rot(90, 0, 0)
                * reference_extrusion(profile, by_max - by_min)
            )
            bar_y_pos.label = "Reference Extrusion +Y"
            bars.append(bar_y_pos)

    if len(bars) == 1:
        return bars[0]
    return Compound(children=bars)


def export_filename(params: TSlotJoiningPlateParams) -> str:
    shape = params.core.shape.lower()
    return f"tslot_joining_plate_{params.profile.profile_width:g}mm_{shape}_{params.core.holes_x}h"


if __name__ == "__main__":
    from slidercad import main

    main()
