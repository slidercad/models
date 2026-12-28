"""Flat straight, L, T or cross plate for joining T-slot extrusions."""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from typing import Literal

from build123d import (
    Axis,
    BuildPart,
    BuildSketch,
    Compound,
    Location,
    Mode,
    Part,
    Plane,
    Polygon,
    Pos,
    Rot,
    chamfer,
    extrude,
    fillet,
    insert,
)
from slidercad import group, param, register_libraries

register_libraries(__file__)
from components.tslot_extrusion import reference_extrusion
from components.tslot_quarter_turn_lug.tslot_quarter_turn_lug import _ceil_step
from helpers.fasteners import ResolvedFastener, countersink_depth, create_fastener_cutout, resolve_fastener
from helpers.tslot import AlignmentTabParams, TSlotFastenerParams, _floor_step, create_alignment_tab
from specs.tslot_profile import TSlotProfileParams

MODEL_NAME: str = "T-Slot Joining Plate"

# Solid kept beside a bolt head, between two heads, and under a recessed head.
_RIM: float = 2.0
_BETWEEN_HEADS: float = 3.0
_HEAD_FLOOR: float = 2.0
# Gap between an alignment tab and a hole or the end of a perpendicular extrusion, and the shortest tab worth printing.
_TAB_HOLE_GAP: float = 2.0
_SEAM_GAP: float = 1.0
_MIN_TAB_LENGTH: float = 3.0


@dataclass
class JoiningPlateCoreParams:
    """Plate shape, hole counts, thickness, and edge finishing."""

    shape: Literal["straight", "L", "T", "cross"] = param(
        "straight",
        label="Plate Shape",
        description="Straight joins end to end; the others join extrusions where they meet",
    )
    holes_x: int = param(
        2, label="Holes Along X", description="Number of holes along the primary horizontal arm", min=2, max=10, step=1
    )
    holes_y: int = param(
        2,
        label="Holes Along Y",
        description="Number of holes along the perpendicular arm, with any it shares with the X arm",
        min=lambda p: _min_holes_y(p.core),
        max=8,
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
        min=lambda p: _min_thickness(_resolve_bolt(p)),
        max=20.0,
        step=0.5,
    )
    width_override: float | None = param(
        None,
        label="Arm Width Override",
        description="Auto is slightly narrower than the extrusion",
        unit="mm",
        min=lambda p: _min_width(_resolve_bolt(p)),
        max=150.0,
        step=0.5,
    )
    hole_pitch_override: float | None = param(
        None,
        label="Hole Pitch Override",
        description="Distance between hole centers; Auto uses the extrusion width, or more if the bolts need it",
        unit="mm",
        min=lambda p: _min_pitch(p),
        max=150.0,
        step=0.5,
    )
    corner_radius: float = param(
        3.0,
        label="Corner Radius",
        description="2D fillet radius on outer plate corners",
        unit="mm",
        min=0.0,
        max=lambda p: _layout(p).max_corner_radius,
        step=0.5,
    )
    top_chamfer: float = param(
        0.8,
        label="Top Edge Chamfer",
        description="Chamfer around the top outer perimeter of the plate",
        unit="mm",
        min=0.0,
        max=lambda p: _layout(p).max_top_chamfer,
        step=0.1,
    )


@dataclass
class TSlotJoiningPlateParams:
    """Parameters for a T-slot joining plate."""

    profile: TSlotProfileParams = group(TSlotProfileParams, preset="15_series")
    core: JoiningPlateCoreParams = group(JoiningPlateCoreParams)
    fastener: TSlotFastenerParams = group(TSlotFastenerParams, params={"head_style": "through"})
    tabs: AlignmentTabParams = group(AlignmentTabParams)

    def max_fastener_head_depth(self) -> float:
        """The deepest bolt head recess, which limits its slider."""
        return self.core.plate_thickness - _HEAD_FLOOR


def _resolve_bolt(params: TSlotJoiningPlateParams) -> ResolvedFastener:
    return resolve_fastener(params.fastener, auto_bolt=params.profile.default_bolt)


def _min_holes_y(core: JoiningPlateCoreParams) -> int:
    """A cross needs a hole on each side of the X arm, besides the one the arms share if there is one."""
    return 3 if core.shape == "cross" and core.holes_x % 2 == 1 else 2


def _min_thickness(resolved: ResolvedFastener) -> float:
    """The thinnest plate, which is one that holds the whole cone of a countersunk head."""
    if resolved.head_style != "countersunk":
        return 2.5
    return max(2.5, _ceil_step(countersink_depth(resolved) + 0.5, 0.5))


def _min_width(resolved: ResolvedFastener) -> float:
    """The narrowest arm with a rim on both sides of the bolt heads."""
    return max(12.0, _ceil_step(resolved.head_diameter + 2.0 * _RIM, 0.5))


def _tab_hole_clear(resolved: ResolvedFastener) -> float:
    """Length along the slot that a hole keeps free of alignment tabs."""
    return resolved.hole_diameter + resolved.slot_elongation + 2.0 * _TAB_HOLE_GAP


def _min_pitch(p: TSlotJoiningPlateParams) -> float:
    """The closest holes can be with solid between the heads, room for the tabs, and each hole over its own bar."""
    resolved = _resolve_bolt(p)
    pitch = resolved.head_diameter + resolved.slot_elongation + _BETWEEN_HEADS
    if p.tabs.enabled:
        pitch = max(pitch, _tab_hole_clear(resolved) + _MIN_TAB_LENGTH)
    if p.core.shape != "straight":
        # The perpendicular bar starts half a profile from the X arm's centerline.
        hole_reach = (resolved.hole_diameter + resolved.slot_elongation) / 2.0
        pitch = max(pitch, p.profile.profile_width / 2.0 + _SEAM_GAP + hole_reach)
    return max(15.0, _ceil_step(pitch, 0.5))


@dataclass(frozen=True)
class PlateLayout:
    """Plate outline and hole positions in XY, with the limits that follow from them."""

    resolved: ResolvedFastener
    pitch: float
    thickness: float
    outline: list[tuple[float, float]]
    x_holes: list[float]
    y_holes: list[float]  # Leaves out a hole shared with the X arm.
    corner_radius: float
    max_corner_radius: float
    max_top_chamfer: float


def _inside_corner(
    params: TSlotJoiningPlateParams, half_w: float, pitch: float, x_end: float, y_end: float
) -> list[tuple[float, float]]:
    """Points from the X arm to the Y arm around an inside corner, for arms toward +X and +Y."""
    core = params.core
    if not core.gusset_corner or core.shape == "cross":
        return [(half_w, half_w)]

    def reach(end: float) -> float:
        # Run to the end of a short arm rather than leave a sliver of its side.
        return end if end - half_w < 1.4 * pitch else half_w + pitch

    return [(reach(x_end), half_w), (half_w, reach(y_end))]


def _max_fillet(outline: list[tuple[float, float]]) -> float:
    """The largest radius that fits every corner of ``outline`` at once."""
    count = len(outline)
    edges = [(outline[i], outline[(i + 1) % count]) for i in range(count)]
    angles = [math.atan2(y1 - y0, x1 - x0) for (x0, y0), (x1, y1) in edges]
    # A fillet of radius r uses r * tan(turn / 2) of both edges at its corner.
    turns = [abs(math.remainder(angles[i] - angles[i - 1], math.tau)) for i in range(count)]
    use = [math.tan(turn / 2.0) for turn in turns]
    return min((math.dist(*edge) - 0.1) / (use[i] + use[(i + 1) % count]) for i, edge in enumerate(edges))


def _layout(params: TSlotJoiningPlateParams) -> PlateLayout:
    core = params.core
    resolved = _resolve_bolt(params)
    pitch = max(_min_pitch(params), core.hole_pitch_override or params.profile.profile_width)
    arm_w = max(_min_width(resolved), core.width_override or params.profile.profile_width - 2.0)
    half_w = arm_w / 2.0
    # Slotted holes run along the arm, so its end moves out to keep a rim around them.
    end = max(half_w, (resolved.head_diameter + resolved.slot_elongation) / 2.0 + _RIM)

    x_first = 0.0 if core.shape == "L" else -(core.holes_x - 1) / 2.0 * pitch
    x_holes = [x_first + i * pitch for i in range(core.holes_x)]
    x_end = x_holes[-1] + end
    y_holes: list[float] = []
    if core.shape == "straight":
        outline = [(-x_end, -half_w), (x_end, -half_w), (x_end, half_w), (-x_end, half_w)]
    elif core.shape == "L":
        y_holes = [j * pitch for j in range(1, core.holes_y)]
        y_end = y_holes[-1] + end
        corner = _inside_corner(params, half_w, pitch, x_end, y_end)
        outline = [(-end, -half_w), (x_end, -half_w), (x_end, half_w), *corner, (half_w, y_end), (-end, y_end)]
    elif core.shape == "T":
        y_holes = [-j * pitch for j in range(1, core.holes_y)]
        y_end = end - y_holes[-1]
        corner = _inside_corner(params, half_w, pitch, x_end, y_end)
        right = [(x_end, half_w), (x_end, -half_w), *((x, -y) for x, y in corner), (half_w, -y_end)]
        outline = [*right, *((-x, y) for x, y in reversed(right))]
    else:  # cross
        # Work outward from the X arm on alternate sides, so an odd one out makes the -Y arm longer.
        count = max(core.holes_y, _min_holes_y(core)) - core.holes_x % 2
        y_holes = [(j // 2 + 1) * pitch * (-1 if j % 2 == 0 else 1) for j in range(count)]
        y_low, y_high = min(y_holes) - end, max(y_holes) + end
        right = [
            *((half_w, y_high), (half_w, half_w), (x_end, half_w)),
            *((x_end, -half_w), (half_w, -half_w), (half_w, y_low)),
        ]
        outline = [*right, *((-x, y) for x, y in reversed(right))]
    outline = [point for point, before in zip(outline, [outline[-1], *outline]) if math.dist(point, before) > 1e-6]

    # A corner rounder than the distance to the nearest hole would cut into the rim.
    max_radius = _floor_step(min(25.0, arm_w * 0.4, end - resolved.slot_elongation / 2.0, _max_fillet(outline)), 0.5)
    radius = min(core.corner_radius, max_radius)
    # Leave at least 1 mm flat between the chamfer and a bolt head; the ends have at least as much room as the sides.
    head_room = min(half_w, end - resolved.slot_elongation / 2.0) - resolved.head_diameter / 2.0
    thickness = max(core.plate_thickness, _min_thickness(resolved))
    max_chamfer = min(4.0, thickness * 0.3, head_room - 1.0)
    if radius > 0.0:
        # A chamfer as wide as the corner radius leaves no arc at the top, and cannot be built.
        max_chamfer = min(max_chamfer, radius - 0.1)
    return PlateLayout(
        resolved=resolved,
        pitch=pitch,
        thickness=thickness,
        outline=outline,
        x_holes=x_holes,
        y_holes=y_holes,
        corner_radius=radius,
        max_corner_radius=max_radius,
        max_top_chamfer=max(0.0, _floor_step(max_chamfer, 0.1)),
    )


def _tab_spans(params: TSlotJoiningPlateParams, lay: PlateLayout) -> tuple[list[tuple[float, float]], ...]:
    """Start and end of each alignment tab along the X arm, and along the Y arm."""
    clear = _tab_hole_clear(lay.resolved) / 2.0
    x_spans = [(x0 + clear, x1 - clear) for x0, x1 in itertools.pairwise(lay.x_holes)]
    y_spans: list[tuple[float, float]] = []
    for side in (-1, 1):
        # The perpendicular bar's slot starts at the X bar's side face.
        start = params.profile.profile_width / 2.0 + _SEAM_GAP
        for y in sorted(side * y for y in lay.y_holes if side * y > 0.0):
            if y - clear - start >= _MIN_TAB_LENGTH:
                y_spans.append((side * start, side * (y - clear)))
            start = y + clear
    return x_spans, y_spans


def _print_transform(params: TSlotJoiningPlateParams, thickness: float) -> Location:
    """Keep the flat plate face on Z=0 (flip upside-down when alignment tabs protrude)."""
    if params.tabs.enabled:
        return Pos(0, 0, thickness) * Rot(180, 0, 0)
    return Location()


def create(params: TSlotJoiningPlateParams) -> Part:
    """Build a parametric T-slot joining plate."""
    core = params.core
    lay = _layout(params)

    with BuildPart() as plate:
        with BuildSketch(Plane.XY) as sk:
            Polygon(*lay.outline, align=None)
            if lay.corner_radius > 0.0:
                fillet(sk.vertices(), radius=lay.corner_radius)
        extrude(amount=lay.thickness)

        top_chamfer = min(core.top_chamfer, lay.max_top_chamfer)
        if top_chamfer > 0.0:
            top_face = plate.faces().sort_by(Axis.Z)[-1]
            chamfer(top_face.outer_wire().edges(), length=top_chamfer)

        for slot_axis, centers in (("X", [(x, 0.0) for x in lay.x_holes]), ("Y", [(0.0, y) for y in lay.y_holes])):
            cutter = create_fastener_cutout(
                lay.resolved,
                depth=lay.thickness,
                head_face_z=lay.thickness,
                min_remaining_wall=_HEAD_FLOOR,
                slot_axis=slot_axis,
            )
            for x, y in centers:
                insert(Pos(x, y, 0) * cutter, mode=Mode.SUBTRACT)

        if params.tabs.enabled:
            x_spans, y_spans = _tab_spans(params, lay)
            for turn, spans in ((Rot(), x_spans), (Rot(0, 0, 90), y_spans)):
                for start, stop in spans:
                    tab = create_alignment_tab(params.tabs, params.profile, length=abs(stop - start))
                    insert(turn * Pos((start + stop) / 2.0, 0, 0) * tab)

    part = _print_transform(params, lay.thickness) * plate.part
    part.label = "Joining Plate"
    return part


def reference(params: TSlotJoiningPlateParams) -> Compound:
    """Context T-slot extrusion bars mating with the joining plate."""
    core = params.core
    profile = params.profile
    half_pw = profile.profile_width / 2.0
    lay = _layout(params)
    xform = _print_transform(params, lay.thickness)
    xs, ys = zip(*lay.outline, strict=True)
    x_min, x_max, y_min, y_max = min(xs) - 15.0, max(xs) + 15.0, min(ys) - 15.0, max(ys) + 15.0

    def bar(label: str, start: float, stop: float, *, along_y: bool = False) -> Part:
        turn = Rot(0, 0, 90) if along_y else Rot()
        part = (
            xform
            * turn
            * Pos((start + stop) / 2.0, 0, -half_pw)
            * Rot(0, 90, 0)
            * reference_extrusion(profile, stop - start)
        )
        part.label = f"Reference Extrusion {label}"
        return part

    if core.shape == "straight":
        # The bars meet midway between two holes, never under one.
        seam = 0.0 if core.holes_x % 2 == 0 else lay.pitch / 2.0
        return Compound(children=[bar("-X", x_min, seam), bar("+X", seam, x_max)])

    bars = [bar("X", -half_pw if core.shape == "L" else x_min, x_max)]
    if core.shape in ("T", "cross"):
        bars.append(bar("-Y", y_min, -half_pw, along_y=True))
    if core.shape in ("L", "cross"):
        bars.append(bar("+Y", half_pw, y_max, along_y=True))
    return Compound(children=bars)


def export_filename(params: TSlotJoiningPlateParams) -> str:
    shape = params.core.shape.lower()
    return f"tslot_joining_plate_{params.profile.profile_width:g}mm_{shape}_{params.core.holes_x}h"


if __name__ == "__main__":
    from slidercad import main

    main()
