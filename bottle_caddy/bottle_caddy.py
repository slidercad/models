"""Storage caddy for round bottles, with a flat or Gridfinity base.

Two copies can close into a carrying case held shut by magnets.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Literal

from build123d import *
from slidercad import group, param, register_libraries

register_libraries(__file__)

from components.gridfinity_base import (
    GRIDFINITY_CORNER_RADIUS,
    GRIDFINITY_FOOT_HEIGHT,
    GridfinityBaseParams,
    compute_gridfinity_footprint,
    create_gridfinity_base,
)
from helpers.limits import fitting_range
from specs.magnet_disc import MagnetDiscParams

MODEL_NAME: str = "Bottle Caddy"
_BRIDGE_WIDTH_RATIO = 0.65  # Of the well's diameter.


@dataclass(frozen=True)
class _Well:
    """Single cylindrical bottle well placement in XY (centered at origin)."""

    cx: float
    cy: float
    row: int
    col: int


@dataclass(frozen=True)
class _Plan:
    """The caddy seen from above."""

    well_d: float
    wells: list[_Well]
    grid_x: int
    grid_y: int
    outer_x: float
    outer_y: float
    corner_r: float
    scalloped: bool
    lead_in: float
    window: tuple[float, float] | None


def _range(path: str, low: float, high: float, step: float) -> dict:
    """The ``min`` and ``max`` of a slider that stops where the case magnets no longer fit."""
    return fitting_range(lambda p: _magnets_fit(p), path, low, high, step)


@dataclass
class BottleParams:
    """The bottle and how it sits in its well."""

    diameter: float = param(
        35.0,
        description="Measure the widest part of the bottle that goes into the well",
        unit="mm",
        min=_range("bottle.diameter", 10.0, 120.0, 0.1)["min"],
        max=120.0,
        step=0.1,
    )
    clearance: float = param(
        1.0,
        label="Diametral Fit Clearance",
        description="Extra diameter added to each well; raise it if the bottles are hard to drop in",
        unit="mm",
        step=0.1,
        **_range("bottle.clearance", 0.0, 4.0, 0.1),
    )
    wall_height: float = param(
        42.0, description="How far the well walls rise above the floor", unit="mm", min=10.0, max=120.0, step=0.5
    )


@dataclass
class LayoutParams:
    """How the bottles are arranged."""

    pattern: Literal["grid", "staggered"] = param(
        "grid",
        description="grid: rows line up. staggered: every other row shifts by half a bottle, which packs tighter",
    )
    columns: int = param(
        3, description="Bottles in each row, left to right", step=1, **_range("layout.columns", 1, 12, 1)
    )
    rows: int = param(2, description="Rows of bottles, front to back", step=1, **_range("layout.rows", 1, 8, 1))
    stagger_row_ends: Literal["offset", "trim", "extend"] = param(
        "offset",
        label="Staggered Row Ends",
        description=(
            "offset: shifted rows stick out to the right. trim: shifted rows lose a bottle. extend: shifted rows gain a bottle and stick out on both sides"
        ),
        when={"pattern": "staggered"},
    )
    contour: Literal["rectangular", "scalloped"] = param(
        "rectangular",
        label="Outer Silhouette",
        description="rectangular: a block with rounded corners. scalloped: walls that follow the bottles",
        when={"gridfinity_base": None},
    )


@dataclass
class StructureParams:
    """Walls, floor and edges."""

    outer_wall_thickness: float = param(
        2.6,
        description="Thinnest point of the outside wall",
        unit="mm",
        step=0.1,
        **_range("structure.outer_wall_thickness", 1.6, 8.0, 0.1),
    )
    divider_thickness: float = param(
        2.4,
        description="Thinnest point between neighboring wells; thicker dividers make room for case magnets",
        unit="mm",
        step=0.1,
        **_range("structure.divider_thickness", 1.2, 8.0, 0.1),
    )
    floor_thickness: float = param(
        3.0, description="Solid floor under the bottles", unit="mm", min=1.2, max=8.0, step=0.1
    )
    outer_corner_radius: float = param(
        5.0,
        description="Rounds the vertical corners of the block",
        unit="mm",
        step=0.1,
        when={"gridfinity_base": None, "layout.contour": "rectangular"},
        **_range("structure.outer_corner_radius", 0.0, 20.0, 0.1),
    )
    top_lead_in_chamfer: float = param(
        1.2,
        label="Top Lead-In Chamfer",
        description="Bevel around the top of each well that guides the bottle in",
        unit="mm",
        min=0.0,
        max=_range("structure.top_lead_in_chamfer", 0.0, 3.0, 0.1)["max"],
        step=0.1,
    )
    bottom_chamfer: float = param(
        0.8,
        description="Bevel around the bottom edge that hides elephant's foot",
        unit="mm",
        min=0.0,
        max=3.0,
        step=0.1,
        when={"gridfinity_base": None},
    )


@dataclass
class FeaturesParams:
    """Label windows and drain holes."""

    viewing_windows: bool = param(
        True,
        label="Label Viewing Windows",
        description="Cut openings in the front and back walls, to read the labels and grip the bottles",
    )
    window_width_ratio: float = param(
        0.7,
        label="Window Width Ratio",
        description="Window width as a fraction of the well diameter",
        step=0.05,
        when={"viewing_windows": True},
        **_range("features.window_width_ratio", 0.25, 0.75, 0.05),
    )
    window_depth_ratio: float = param(
        0.7,
        label="Window Depth Ratio",
        description="How far each window reaches down from the rim, as a fraction of the wall height",
        min=0.20,
        max=0.75,
        step=0.05,
        when={"viewing_windows": True},
    )
    drain_holes: bool = param(
        False,
        label="Bottom Drain Holes",
        description="Cut a hole through the floor of each well; leave off to catch drips",
        when={"gridfinity_base": None},
    )
    drain_hole_ratio: float = param(
        0.45,
        label="Drain Hole Ratio",
        description="Hole diameter as a fraction of the well diameter",
        min=0.20,
        max=0.75,
        step=0.05,
        when={"gridfinity_base": None, "drain_holes": True},
    )


@dataclass
class TestFitParams:
    """One short collar to check the bottle fit before printing the full caddy."""

    enabled: bool = param(False, description="Build the test collar instead of the caddy")
    height: float = param(
        15.0,
        label="Test Collar Height",
        description="A shorter collar prints faster",
        unit="mm",
        min=6.0,
        max=50.0,
        step=0.5,
    )
    open_bottom: bool = param(True, description="Leave out the floor so the collar slides over the bottle")


@dataclass
class CaseMagnetParams:
    """Magnet pockets in the top face that let two copies of the caddy close into a case."""

    magnet: MagnetDiscParams = group(
        MagnetDiscParams,
        preset="disc_6x2",
        description="The magnets you are using: pick a size, or add your own measured size to the Magnet Disc spec",
        compatible=lambda s, p: _magnet_compatible(s, p),
    )
    clearance: float = param(
        0.2,
        label="Diametral Clearance",
        description="Extra pocket diameter over the magnet (lower for a press fit, higher for glue)",
        unit="mm",
        min=-0.2,
        max=_range("magnets.clearance", -0.2, 0.6, 0.05)["max"],
        step=0.05,
    )
    recess: float = param(
        0.2,
        description="Extra pocket depth so magnets sit just below the top face",
        unit="mm",
        min=0.0,
        max=1.0,
        step=0.05,
    )
    polarity: Literal["matched_pair", "interchangeable"] = param(
        "matched_pair",
        label="Polarity Style",
        description=(
            "matched_pair: magnets go one way up in one half and the other way up in the other. interchangeable: a dot marks the pockets that take their magnet the other way up, so any two copies close together"
        ),
    )
    count: int | None = param(
        None,
        label="Magnet Count",
        description=(
            "Magnets in each half (Auto = every spot that fits). Only some counts are possible; one in between takes the next lower one"
        ),
        min=lambda p: _count_limit(p, upper=False),
        max=lambda p: _count_limit(p, upper=True),
        step=1,
    )


@dataclass
class BottleCaddyParams:
    """Parameters for the bottle caddy."""

    bottle: BottleParams = group(BottleParams)
    layout: LayoutParams = group(LayoutParams)
    gridfinity_base: GridfinityBaseParams | None = group(GridfinityBaseParams, enabled=False, label="Gridfinity Base")
    structure: StructureParams = group(StructureParams)
    features: FeaturesParams = group(FeaturesParams)
    magnets: CaseMagnetParams | None = group(
        CaseMagnetParams,
        enabled=False,
        label="Case Magnets",
        description=("Print the caddy twice and flip one onto the other to close it into a case"),
    )
    test_fit: TestFitParams = group(TestFitParams)


def _build_wells(well_d: float, layout: LayoutParams, divider: float) -> list[_Well]:
    """Compute centered XY well positions for grid or hex-staggered layouts."""
    pitch_x = well_d + divider
    raw: list[_Well] = []

    if layout.pattern == "staggered" and layout.rows > 1:
        pitch_y = pitch_x * (math.sqrt(3.0) / 2.0)
        for r in range(layout.rows):
            is_odd = (r % 2) == 1
            cols_in_row = layout.columns
            x_offset = (pitch_x / 2.0) if is_odd else 0.0
            if is_odd:
                if layout.stagger_row_ends == "trim" and layout.columns > 1:
                    # One fewer well, still shifted right: both X edges land flush.
                    cols_in_row = layout.columns - 1
                elif layout.stagger_row_ends == "extend":
                    # One extra well, shifted left instead: the row overhangs
                    # half a pitch on each side, so the caddy stays symmetric.
                    cols_in_row = layout.columns + 1
                    x_offset = -pitch_x / 2.0
            for c in range(cols_in_row):
                raw.append(_Well(cx=c * pitch_x + x_offset, cy=r * pitch_y, row=r, col=c))
    else:
        pitch_y = pitch_x
        for r in range(layout.rows):
            for c in range(layout.columns):
                raw.append(_Well(cx=c * pitch_x, cy=r * pitch_y, row=r, col=c))

    min_x = min(w.cx for w in raw)
    max_x = max(w.cx for w in raw)
    min_y = min(w.cy for w in raw)
    max_y = max(w.cy for w in raw)
    mid_x = (min_x + max_x) / 2.0
    mid_y = (min_y + max_y) / 2.0

    return [_Well(cx=w.cx - mid_x, cy=w.cy - mid_y, row=w.row, col=w.col) for w in raw]


def _build_test_fit_collar(params: BottleCaddyParams) -> Part:
    """Build a fast-printing single circular collar for bottle fit verification."""
    b = params.bottle
    s = params.structure
    tf = params.test_fit

    well_d = b.diameter + b.clearance
    well_r = well_d / 2.0
    outer_r = well_r + s.outer_wall_thickness
    floor_h = 0.0 if tf.open_bottom else s.floor_thickness
    total_h = floor_h + tf.height

    lead_in = min(s.top_lead_in_chamfer, s.outer_wall_thickness * 0.65, tf.height * 0.35)
    bot_ch = min(s.bottom_chamfer, s.outer_wall_thickness * 0.5, total_h * 0.35)

    with BuildPart() as bp:
        with BuildSketch(Plane.XY):
            Circle(outer_r)
        extrude(amount=total_h)

        if bot_ch > 0.05:
            bot_edges = bp.edges().filter_by(lambda e: abs(e.center().Z) < 0.05)
            if bot_edges:
                chamfer(bot_edges, length=bot_ch)

        with BuildSketch(Plane.XY.offset(floor_h)):
            Circle(well_r)
        extrude(amount=tf.height + 0.1, mode=Mode.SUBTRACT)

        if lead_in > 0.05:
            with Locations((0.0, 0.0, total_h - lead_in)):
                Cone(
                    bottom_radius=well_r,
                    top_radius=well_r + lead_in + 0.05,
                    height=lead_in + 0.05,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )

    assert bp.part is not None, "Failed to build bottle test-fit collar"
    return bp.part


def _bridge_limit(well_d: float, divider: float) -> float:
    """The furthest apart two wells can be and still count as neighbors."""
    return (well_d + divider) * 1.15


def _bridges(wells: list[_Well], well_d: float, divider: float) -> list[tuple[_Well, _Well]]:
    """Neighboring wells that a scalloped outline joins, even where their circles of wall do not meet."""
    pitch_limit = _bridge_limit(well_d, divider)
    return [
        (a, b)
        for a, b in itertools.combinations(wells, 2)
        if 1e-3 < math.hypot(b.cx - a.cx, b.cy - a.cy) <= pitch_limit
    ]


def _webs(bridges: list[tuple[_Well, _Well]]) -> list[tuple[_Well, _Well, _Well]]:
    """Threes of wells that all neighbor each other; the middle is filled, or thick dividers leave a pinhole."""
    after: dict[_Well, list[_Well]] = {}
    for a, b in bridges:
        after.setdefault(a, []).append(b)
    return [(a, b, c) for a, b in bridges for c in after.get(b, []) if c in after[a]]


def _outline_sketch(plan: _Plan, s: StructureParams) -> Sketch:
    """Build the caddy's plan-view silhouette on Plane.XY."""
    with BuildSketch() as sk:
        if plan.scalloped:
            with Locations([(w.cx, w.cy) for w in plan.wells]):
                Circle(plan.well_d / 2.0 + s.outer_wall_thickness)
            bridges = _bridges(plan.wells, plan.well_d, s.divider_thickness)
            for w1, w2 in bridges:
                middle = ((w1.cx + w2.cx) / 2.0, (w1.cy + w2.cy) / 2.0, 0.0)
                angle = math.degrees(math.atan2(w2.cy - w1.cy, w2.cx - w1.cx))
                with Locations(Location(middle, (0.0, 0.0, angle))):
                    Rectangle(math.hypot(w2.cx - w1.cx, w2.cy - w1.cy), plan.well_d * _BRIDGE_WIDTH_RATIO)
            for web in _webs(bridges):
                Polygon(*[(w.cx, w.cy) for w in web], align=None)
        elif plan.corner_r > 0.05:
            RectangleRounded(plan.outer_x, plan.outer_y, plan.corner_r)
        else:
            Rectangle(plan.outer_x, plan.outer_y)
    return sk.sketch


def _window_size(b: BottleParams, feat: FeaturesParams, well_d: float) -> tuple[float, float] | None:
    """Return (width, depth) of the U-shaped viewing windows, or None if none are cut."""
    if not feat.viewing_windows:
        return None
    win_w = max(6.0, min(well_d * feat.window_width_ratio, well_d - 3.0))
    win_depth = min(b.wall_height * feat.window_depth_ratio, max(0.0, b.wall_height - 4.0))
    if win_depth <= win_w / 2.0 + 1.0:
        return None
    return (win_w, win_depth)


def _window_sides(w: _Well, rows: int) -> list[int]:
    """Return the Y directions (-1 front, +1 back) a well's viewing windows open toward."""
    sides: list[int] = []
    if w.row == 0:
        sides.append(-1)
    if rows >= 2 and w.row == rows - 1:
        sides.append(+1)
    return sides


def _plan(params: BottleCaddyParams) -> _Plan:
    """Lay out the caddy from above."""
    b = params.bottle
    lay = params.layout
    s = params.structure
    gf = params.gridfinity_base

    well_d = b.diameter + b.clearance
    wells = _build_wells(well_d, lay, s.divider_thickness)
    outer_x = max(w.cx for w in wells) - min(w.cx for w in wells) + well_d + 2.0 * s.outer_wall_thickness
    outer_y = max(w.cy for w in wells) - min(w.cy for w in wells) + well_d + 2.0 * s.outer_wall_thickness
    if gf is not None:
        grid_x, grid_y, outer_x, outer_y = compute_gridfinity_footprint(
            outer_x, outer_y, grid_x=gf.grid_x, grid_y=gf.grid_y
        )
        corner_r = GRIDFINITY_CORNER_RADIUS
    else:
        grid_x, grid_y = 0, 0
        corner_r = min(s.outer_corner_radius, outer_x / 2.0 - 0.2, outer_y / 2.0 - 0.2)

    # Clamp lead-in chamfer so it never breaks through walls or dividers
    min_wall = min(s.outer_wall_thickness, s.divider_thickness / 2.0)
    lead_in = min(s.top_lead_in_chamfer, max(0.0, min_wall - 0.25), b.wall_height * 0.25)

    return _Plan(
        well_d=well_d,
        wells=wells,
        grid_x=grid_x,
        grid_y=grid_y,
        outer_x=outer_x,
        outer_y=outer_y,
        corner_r=corner_r,
        scalloped=gf is None and lay.contour == "scalloped",
        lead_in=lead_in,
        window=_window_size(b, params.features, well_d),
    )


def _material_test(params: BottleCaddyParams, plan: _Plan) -> Callable[[float, float, float], bool]:
    """Return a test of whether a disc at (x, y) with radius r is all plastic at the rim.

    Plain arithmetic rather than a boolean of sketches, because the slider limits run it too.
    """
    s = params.structure
    slack = 0.004  # Ignore a sliver of overlap; pockets set in from a corner often just touch a well.
    hole_r = plan.well_d / 2.0 + plan.lead_in + 0.05  # A well, widened by its chamfer.
    wall_r = plan.well_d / 2.0 + s.outer_wall_thickness
    half_bridge = plan.well_d * _BRIDGE_WIDTH_RATIO / 2.0
    bridges = _bridges(plan.wells, plan.well_d, s.divider_thickness) if plan.scalloped else []
    webs = _webs(bridges)

    # Each window as the rectangle it takes out of the rim, from the well's center outward.
    windows: list[tuple[float, float, float, float]] = []
    if plan.window is not None:
        half_w = plan.window[0] / 2.0
        for w in plan.wells:
            for side in _window_sides(w, params.layout.rows):
                y0, y1 = sorted((w.cy, w.cy + side * plan.outer_y))
                windows.append((w.cx - half_w, w.cx + half_w, y0, y1))

    def in_bridge(px: float, py: float, a: _Well, b: _Well) -> bool:
        length = math.hypot(b.cx - a.cx, b.cy - a.cy)
        ux, uy = (b.cx - a.cx) / length, (b.cy - a.cy) / length
        along = (px - a.cx) * ux + (py - a.cy) * uy
        across = (py - a.cy) * ux - (px - a.cx) * uy
        return -slack <= along <= length + slack and abs(across) <= half_bridge + slack

    def in_web(px: float, py: float, web: tuple[_Well, _Well, _Well]) -> bool:
        sides = [
            (b.cx - a.cx) * (py - a.cy) - (b.cy - a.cy) * (px - a.cx)
            for a, b in zip(web, web[1:] + web[:1], strict=True)
        ]
        return all(v >= 0 for v in sides) or all(v <= 0 for v in sides)

    def in_scalloped(x: float, y: float, r: float) -> bool:
        # Sample the disc: the outline is a union of shapes, which can leave gaps between wells.
        near_wells = [w for w in plan.wells if math.hypot(w.cx - x, w.cy - y) <= wall_r + r]
        near_bridges = [
            (a, b)
            for a, b in bridges
            if math.hypot((a.cx + b.cx) / 2.0 - x, (a.cy + b.cy) / 2.0 - y)
            <= math.hypot(b.cx - a.cx, b.cy - a.cy) / 2.0 + half_bridge + r
        ]
        reach = _bridge_limit(plan.well_d, s.divider_thickness) + r
        near_webs = [web for web in webs if any(math.hypot(w.cx - x, w.cy - y) <= reach for w in web)]
        points = [(x, y)] + [
            (x + ring * math.cos(i * math.tau / 48), y + ring * math.sin(i * math.tau / 48))
            for ring in (r, r / 2.0)
            for i in range(48)
        ]
        return all(
            any(math.hypot(w.cx - px, w.cy - py) <= wall_r + slack for w in near_wells)
            or any(in_bridge(px, py, a, b) for a, b in near_bridges)
            or any(in_web(px, py, web) for web in near_webs)
            for px, py in points
        )

    def in_block(x: float, y: float, r: float) -> bool:
        ax, ay = abs(x), abs(y)
        if ax + r > plan.outer_x / 2.0 + slack or ay + r > plan.outer_y / 2.0 + slack:
            return False
        if plan.corner_r <= 0.05:
            return True
        dx = ax - (plan.outer_x / 2.0 - plan.corner_r)
        dy = ay - (plan.outer_y / 2.0 - plan.corner_r)
        return dx <= 0 or dy <= 0 or math.hypot(dx, dy) + r <= plan.corner_r + slack

    def test(x: float, y: float, r: float) -> bool:
        if any(math.hypot(w.cx - x, w.cy - y) < hole_r + r - slack for w in plan.wells):
            return False
        if any(math.hypot(x - min(max(x, x0), x1), y - min(max(y, y0), y1)) < r - slack for x0, x1, y0, y1 in windows):
            return False
        return in_scalloped(x, y, r) if plan.scalloped else in_block(x, y, r)

    return test


# Minimum plastic between a magnet pocket and a well, window or outer face. Measured at
# the rim, where the top lead-in chamfer has already widened the wells.
_MAGNET_WALL = 0.8
_MAGNET_MARKER_DIAMETER = 1.6
_MAGNET_MARKER_DEPTH = 0.8
_MAX_MAGNETS = 40


def _is_mirror_image(wells: list[_Well], sx: float, sy: float) -> bool:
    """True if scaling every well center by (sx, sy) lands on another well center."""
    return all(any(abs(w.cx * sx - o.cx) < 1e-6 and abs(w.cy * sy - o.cy) < 1e-6 for o in wells) for w in wells)


def _magnet_sets(params: BottleCaddyParams, plan: _Plan) -> tuple[list[list[tuple[float, float]]], bool, bool]:
    """Group the places a pocket fits into sets that are each other's mirror images, outermost first.

    Also returns whether the sets are mirrored left to right and front to back. Raises ``ValueError``
    if no pocket has a place.

    Closing the case turns one copy face down onto the other, which mirrors it about
    the X or Y axis, so every pocket must land on a pocket: they are placed in sets
    with their mirror images. A layout that mirrors both ways uses sets closed under
    both mirrors, so the lid can be flipped over either axis; that is why a pocket off
    both center lines brings three others with it.

    With a matched pair, each half has all its magnets one way up, so polarity needs
    nothing more. Interchangeable halves instead flip one pocket of each mirror pair,
    so the poles that meet across the seam attract. A pocket on a mirror axis would
    then meet its own twin, which always repels, so none are placed there.
    """
    mag = params.magnets
    assert mag is not None
    wells = plan.wells
    pitch = plan.well_d + params.structure.divider_thickness
    pocket_r = (mag.magnet.diameter + mag.clearance) / 2.0
    rectangular = not plan.scalloped
    outer_x, outer_y, corner_r = plan.outer_x, plan.outer_y, plan.corner_r

    mirror_lr = _is_mirror_image(wells, -1.0, 1.0)
    mirror_fb = _is_mirror_image(wells, 1.0, -1.0)
    if not (mirror_lr or mirror_fb):
        raise ValueError(
            "Case magnets need a layout that is the same when mirrored, so two copies line "
            "up face to face. Staggered rows with 'offset' ends only mirror with an odd "
            "number of rows: use 'trim' or 'extend' instead."
        )

    # Candidates: the web where three or four wells meet, plus the corners and the
    # edges between wells of a rectangular block.
    candidates: list[tuple[float, float]] = []
    reach = pitch * 1.5
    near = [
        [j for j, o in enumerate(wells) if j != i and math.hypot(o.cx - w.cx, o.cy - w.cy) <= reach]
        for i, w in enumerate(wells)
    ]
    for i, a in enumerate(wells):
        for j in near[i]:
            if j <= i:
                continue
            for k in near[j]:
                if k <= j or k not in near[i]:
                    continue
                b, c = wells[j], wells[k]
                den = 2.0 * (a.cx * (b.cy - c.cy) + b.cx * (c.cy - a.cy) + c.cx * (a.cy - b.cy))
                if abs(den) < 1e-9:
                    continue  # Collinear wells have no web between them.
                a2 = a.cx**2 + a.cy**2
                b2 = b.cx**2 + b.cy**2
                c2 = c.cx**2 + c.cy**2
                ux = (a2 * (b.cy - c.cy) + b2 * (c.cy - a.cy) + c2 * (a.cy - b.cy)) / den
                uy = (a2 * (c.cx - b.cx) + b2 * (a.cx - c.cx) + c2 * (b.cx - a.cx)) / den
                candidates.append((ux, uy))

    if rectangular:
        inset = pocket_r + _MAGNET_WALL + 0.05
        ex = outer_x / 2.0 - inset
        ey = outer_y / 2.0 - inset
        xs = sorted({round(w.cx, 6) for w in wells})
        ys = sorted({round(w.cy, 6) for w in wells})
        for x0, x1 in itertools.pairwise(xs):
            candidates += [((x0 + x1) / 2.0, ey), ((x0 + x1) / 2.0, -ey)]
        for y0, y1 in itertools.pairwise(ys):
            candidates += [(ex, (y0 + y1) / 2.0), (-ex, (y0 + y1) / 2.0)]
        if corner_r > inset:
            # Sit the pocket `inset` in from the rounded corner, not from its square corner.
            back = (corner_r - inset) / math.sqrt(2.0)
            cx = outer_x / 2.0 - corner_r + back
            cy = outer_y / 2.0 - corner_r + back
        else:
            cx, cy = ex, ey
        candidates += [(cx, cy), (-cx, cy), (cx, -cy), (-cx, -cy)]

    has_material = _material_test(params, plan)
    fits: dict[tuple[float, float], bool] = {}

    def fits_at(x: float, y: float) -> bool:
        key = (round(x, 4), round(y, 4))
        if key not in fits:
            fits[key] = has_material(x, y, pocket_r + _MAGNET_WALL)
        return fits[key]

    def mirror_sets(use_lr: bool, use_fb: bool, off_axis: bool) -> list[list[tuple[float, float]]]:
        """Group fitting candidates with their mirror images, outermost sets first."""
        sets: dict[tuple[float, float], list[tuple[float, float]]] = {}
        for x, y in candidates:
            if off_axis and ((use_lr and abs(x) < 1e-3) or (use_fb and abs(y) < 1e-3)):
                continue
            kx = abs(x) if use_lr else x
            ky = abs(y) if use_fb else y
            key = (round(kx, 4), round(ky, 4))
            if key in sets:
                continue
            images = {key: (kx, ky)}
            if use_lr:
                images.setdefault((round(-kx, 4) + 0.0, key[1]), (-kx, ky))
            if use_fb:
                for (ix, _), (px, _) in list(images.items()):
                    images.setdefault((ix, round(-ky, 4) + 0.0), (px, -ky))
            members = list(images.values())
            if all(fits_at(px, py) for px, py in members):
                sets[key] = members
        return [sets[k] for k in sorted(sets, key=lambda k: (-math.hypot(*k), k))]

    if mag.polarity == "matched_pair":
        # Every magnet in a half faces the same way, so a pocket only has to land on
        # another pocket: one on a center line lands on itself, which is fine.
        modes = [(mirror_lr, mirror_fb, False)]
    else:
        modes = []
        if mirror_lr and mirror_fb:
            modes.append((True, True, True))
        if mirror_lr:
            modes.append((True, False, True))
        if mirror_fb:
            modes.append((False, True, True))

    for use_lr, use_fb, off_axis in modes:
        sets = mirror_sets(use_lr, use_fb, off_axis)
        if sets:
            return sets, use_lr, use_fb
    raise ValueError(
        f"No room for {2.0 * pocket_r:g} mm magnet pockets with {_MAGNET_WALL:g} mm of wall "
        "around them: thicken the dividers, use smaller magnets, or use a rectangular "
        "silhouette."
    )


def _pick_magnets(
    sets: list[list[tuple[float, float]]], spacing: float, target: int | None
) -> list[tuple[float, float]] | None:
    """Take every set that fits, or the outermost combination of exactly ``target`` magnets."""

    def clashes(members: list[tuple[float, float]], chosen: list[tuple[float, float]]) -> bool:
        return any(math.hypot(px - qx, py - qy) < spacing for px, py in members for qx, qy in chosen)

    if target is None:
        chosen: list[tuple[float, float]] = []
        for members in sets:
            if not clashes(members, chosen):
                chosen += members
        return chosen
    # Totals reachable from each suffix of `sets`, ignoring clashes, to prune the search.
    reachable = [{0} for _ in range(len(sets) + 1)]
    for i in range(len(sets) - 1, -1, -1):
        reachable[i] = reachable[i + 1] | {t + len(sets[i]) for t in reachable[i + 1]}

    def search(i: int, left: int, chosen: list[tuple[float, float]]) -> list[tuple[float, float]] | None:
        if left == 0:
            return chosen
        if i == len(sets) or left not in reachable[i]:
            return None
        members = sets[i]
        if len(members) <= left and not clashes(members, chosen):
            found = search(i + 1, left - len(members), chosen + members)
            if found is not None:
                return found
        return search(i + 1, left, chosen)

    return search(0, target, [])


def _magnet_sites(params: BottleCaddyParams, plan: _Plan) -> list[tuple[float, float, bool]]:
    """Choose top-face magnet pockets as (x, y, flipped); a dot marks the flipped ones.

    A count that cannot be placed as mirror images takes the next lower one that can.
    """
    mag = params.magnets
    assert mag is not None
    sets, use_lr, use_fb = _magnet_sets(params, plan)
    spacing = mag.magnet.diameter + mag.clearance + _MAGNET_WALL
    if mag.count is None:
        chosen = _pick_magnets(sets, spacing, None)
    else:
        total = sum(len(members) for members in sets)
        picks = (_pick_magnets(sets, spacing, n) for n in range(min(mag.count, total), 0, -1))
        chosen = next((picked for picked in picks if picked is not None), None)
    if chosen is None:
        total = sum(len(members) for members in sets)
        possible = [n for n in range(1, total + 1) if _pick_magnets(sets, spacing, n) is not None]
        hint = (
            " The matched_pair polarity style also uses the center lines, which allows more."
            if mag.polarity == "interchangeable"
            else ""
        )
        raise ValueError(
            f"{mag.count} magnets cannot be placed as mirror images on this layout. "
            f"Possible counts: {', '.join(str(n) for n in possible)}.{hint}"
        )
    flip = mag.polarity == "interchangeable"
    return [(x, y, flip and ((use_lr and x < 0.0) != (use_fb and y < 0.0))) for x, y in chosen]


def _magnets_fit(params: BottleCaddyParams) -> bool:
    """True if the case magnets can be placed, or none are being cut."""
    if params.magnets is None or params.test_fit.enabled:
        return True
    try:
        _magnet_sites(params, _plan(params))
    except ValueError:
        return False
    return True


def _magnet_compatible(magnet: MagnetDiscParams, params: BottleCaddyParams) -> bool | str:
    if params.magnets is None:
        return True
    changed = replace(params, magnets=replace(params.magnets, magnet=magnet))
    return _magnets_fit(changed) or "No room for its pockets on this layout"


def _count_limit(params: BottleCaddyParams, *, upper: bool) -> int:
    """The most or fewest magnets that can be placed, within the slider's own ends."""
    end = _MAX_MAGNETS if upper else 1
    if params.magnets is None or params.test_fit.enabled:
        return end
    try:
        sets, _, _ = _magnet_sets(params, _plan(params))
    except ValueError:
        return end
    spacing = params.magnets.magnet.diameter + params.magnets.clearance + _MAGNET_WALL
    total = min(_MAX_MAGNETS, sum(len(members) for members in sets))
    counts = range(total, 0, -1) if upper else range(1, total + 1)
    return next((n for n in counts if _pick_magnets(sets, spacing, n) is not None), end)


def create_bottle_caddy(params: BottleCaddyParams) -> Part:
    """Build the bottle caddy, or only the collar when Test Fit is on."""
    if params.test_fit.enabled:
        return _build_test_fit_collar(params)

    b = params.bottle
    s = params.structure
    feat = params.features
    gf = params.gridfinity_base
    use_gf = gf is not None

    plan = _plan(params)
    well_d, wells, window = plan.well_d, plan.wells, plan.window
    outer_y, lead_in = plan.outer_y, plan.lead_in
    use_scalloped = plan.scalloped
    well_r = well_d / 2.0
    base_z = GRIDFINITY_FOOT_HEIGHT if use_gf else 0.0
    floor_top_z = base_z + s.floor_thickness
    top_z = floor_top_z + b.wall_height
    body_h = s.floor_thickness + b.wall_height

    outline = _outline_sketch(plan, s)

    mag = params.magnets
    magnet_sites: list[tuple[float, float, bool]] = []
    pocket_r = 0.0
    if mag is not None:
        pocket_r = (mag.magnet.diameter + mag.clearance) / 2.0
        magnet_sites = _magnet_sites(params, plan)

    with BuildPart() as bp:
        # 1. Optional Gridfinity base feet (z = 0 -> 4.75 mm)
        if use_gf:
            assert gf is not None
            insert(create_gridfinity_base(gf, grid_x=plan.grid_x, grid_y=plan.grid_y))

        # 2. Main caddy body blank (z = base_z -> top_z)
        with BuildSketch(Plane.XY.offset(base_z)):
            insert(outline)
        extrude(amount=body_h)

        # 3. Anti-elephant's-foot bottom perimeter chamfer (flat base only)
        if not use_gf and s.bottom_chamfer > 0.05:
            bot_ch = min(s.bottom_chamfer, s.outer_wall_thickness * 0.5, s.floor_thickness * 0.6)
            if bot_ch > 0.05:
                bot_edges = bp.edges().filter_by(lambda e: abs(e.center().Z) < 0.05)
                if bot_edges:
                    try:
                        chamfer(bot_edges, length=bot_ch)
                    except Exception:
                        pass

        # 4. Subtract cylindrical bottle wells (z = floor_top_z -> top_z)
        with BuildSketch(Plane.XY.offset(floor_top_z)):
            with Locations([(w.cx, w.cy) for w in wells]):
                Circle(well_r)
        extrude(amount=b.wall_height + 0.1, mode=Mode.SUBTRACT)

        # 5. Conical top lead-in chamfers on every well (support-free & kernel-safe)
        if lead_in > 0.05:
            with Locations([(w.cx, w.cy, top_z - lead_in) for w in wells]):
                Cone(
                    bottom_radius=well_r,
                    top_radius=well_r + lead_in + 0.05,
                    height=lead_in + 0.05,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )

        # 6. Support-free U-shaped label-viewing & finger-grip windows on outer rows
        if window is not None:
            win_w, win_depth = window
            win_r = win_w / 2.0
            cut_y_depth = outer_y / 2.0 + 2.0
            for w in wells:
                for side in _window_sides(w, params.layout.rows):
                    # Cut from well center outward past the exterior wall
                    y_span = (
                        (outer_y / 2.0 - side * w.cy) + 2.0
                        if not use_scalloped
                        else (well_r + s.outer_wall_thickness + 2.0)
                    )
                    y_span = max(y_span, well_r + s.outer_wall_thickness + 2.0)
                    plane = Plane(
                        origin=(w.cx, w.cy, top_z), x_dir=(-float(side), 0.0, 0.0), z_dir=(0.0, float(side), 0.0)
                    )
                    with BuildSketch(plane):
                        # Upper rectangular portion from rim down to arc center
                        rect_h = win_depth - win_r
                        with Locations((0.0, -rect_h / 2.0 + 0.1)):
                            Rectangle(win_w, rect_h + 0.2)
                        # Semicircular bottom (support-free U-slot)
                        with Locations((0.0, -rect_h)):
                            Circle(win_r)
                    extrude(amount=min(y_span, cut_y_depth), mode=Mode.SUBTRACT)

        # 7. Optional bottom cleanout / drain holes (flat base only)
        if not use_gf and feat.drain_holes:
            drain_r = max(2.5, (well_d * feat.drain_hole_ratio) / 2.0)
            if drain_r < well_r - 2.0:
                with BuildSketch(Plane.XY.offset(-0.1)):
                    with Locations([(w.cx, w.cy) for w in wells]):
                        Circle(drain_r)
                extrude(amount=s.floor_thickness + 0.3, mode=Mode.SUBTRACT)

        # 8. Case magnet pockets in the top face, with a floor dot on flipped ones
        if magnet_sites:
            assert mag is not None
            pocket_depth = mag.magnet.thickness + mag.recess
            with Locations([(x, y, top_z - pocket_depth) for x, y, _ in magnet_sites]):
                Cylinder(
                    radius=pocket_r,
                    height=pocket_depth + 0.1,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
            flipped = [(x, y) for x, y, flip in magnet_sites if flip]
            if flipped:
                with Locations([(x, y, top_z - pocket_depth) for x, y in flipped]):
                    Cylinder(
                        radius=_MAGNET_MARKER_DIAMETER / 2.0,
                        height=_MAGNET_MARKER_DEPTH,
                        align=(Align.CENTER, Align.CENTER, Align.MAX),
                        mode=Mode.SUBTRACT,
                    )

    assert bp.part is not None, "Failed to generate bottle caddy"
    return bp.part


def export_filename(params: BottleCaddyParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    d_str = f"{params.bottle.diameter:g}mm"
    if params.test_fit.enabled:
        return f"bottle_caddy_{d_str}_test_fit"

    lay = params.layout
    count_str = f"{lay.columns}x{lay.rows}"
    parts = ["bottle_caddy", d_str, count_str]
    if lay.pattern == "staggered":
        parts.append("staggered")
        if lay.rows > 1 and lay.stagger_row_ends != "offset":
            parts.append(lay.stagger_row_ends)
    if params.gridfinity_base is not None:
        parts.append("gridfinity")
    elif lay.contour == "scalloped":
        parts.append("scalloped")
    else:
        parts.append("flat")
    if params.magnets is not None:
        parts.append("magnets")
    return "_".join(parts)


if __name__ == "__main__":
    from slidercad import main

    main()
