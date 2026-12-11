"""
Parametric benchtop and Gridfinity storage caddy for cylindrical bottles.

Builds a sturdy, 100% support-free 3D-printable caddy for cylindrical bottles
such as RC shock oil & diff fluid bottles (e.g. Team Losi Racing 2 oz 6-pack),
CA/tire glue, threadlocker, and hobby paint dropper bottles.

Features:
- Configurable bottle diameter, XY fit clearance, and well wall height
- Rectangular grid or compact staggered (hex-offset) bottle layouts
- Flat pit-table base (rectangular or contour-hugging scalloped walls) or
  auto-sized 42 mm Gridfinity modular base via `components/gridfinity_base`
- Support-free conical top lead-in chamfer on every well for easy drop-in
- Optional U-shaped label-viewing & finger-grip windows on outer rows
- Solid drip-catching floor by default, with optional bottom cleanout/drain holes
- Optional top-face magnet pockets so two identical caddies close into a case
- Single-well Test Fit collar mode for fast clearance verification
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from typing import Literal

from build123d import *
from slidercad import base_preset, group, param, register_libraries

register_libraries(__file__)

from components.gridfinity_base import (
    GRIDFINITY_CORNER_RADIUS,
    GRIDFINITY_FOOT_HEIGHT,
    GridfinityBaseParams,
    compute_gridfinity_footprint,
    create_gridfinity_base,
)
from specs.magnet_disc import MagnetDiscParams

MODEL_NAME: str = "Bottle Caddy"

# ==============================================================================
# Standardized Export Configuration
# ==============================================================================
EXPORT_STL: bool = False  # Save .stl to repo-root exports/ (default: False)
EXPORT_STEP: bool = False  # Save .step to repo-root exports/ (default: False)


@dataclass(frozen=True)
class _Well:
    """Single cylindrical bottle well placement in XY (centered at origin)."""

    cx: float
    cy: float
    row: int
    col: int


@dataclass
class BottleParams:
    """Target bottle diameter, fit clearance, and well height."""

    diameter: float = param(
        35.0,
        desc="Nominal bottle outer diameter (TLR 2 oz shock oil is ~35–35.5 mm)",
        unit="mm",
        min=10.0,
        max=120.0,
        step=0.1,
    )
    clearance: float = param(
        1.0,
        label="Diametral Fit Clearance",
        desc="Total extra diameter added to each well for smooth bottle insertion",
        unit="mm",
        min=0.0,
        max=4.0,
        step=0.1,
    )
    wall_height: float = param(
        42.0,
        desc="Interior well wall height above the floor",
        unit="mm",
        min=10.0,
        max=120.0,
        step=0.5,
    )


@dataclass
class LayoutParams:
    """Bottle arrangement, count, and exterior silhouette."""

    pattern: Literal["grid", "staggered"] = param(
        "grid",
        desc="Aligned rectangular grid or hex-offset staggered rows for tighter packing",
    )
    columns: int = param(
        3,
        desc="Number of bottle wells per row (along X)",
        min=1,
        max=12,
        step=1,
    )
    rows: int = param(
        2,
        desc="Number of rows (along Y)",
        min=1,
        max=8,
        step=1,
    )
    stagger_row_ends: Literal["offset", "trim", "extend"] = param(
        "offset",
        label="Staggered Row Ends",
        desc=(
            "How half-pitch offset rows meet the outer X edges: offset keeps every row at "
            "Columns wells and lets odd rows overhang to the right; trim drops a well from "
            "odd rows so both edges stay flush; extend adds a well to odd rows so they bulge "
            "symmetrically on both sides"
        ),
        when={"pattern": "staggered"},
    )
    contour: Literal["rectangular", "scalloped"] = param(
        "rectangular",
        label="Outer Silhouette",
        desc="Clean rounded-rectangle block or contour-hugging scalloped walls (flat base only)",
        when={"gridfinity_base": None},
    )


@dataclass
class StructureParams:
    """Wall thicknesses, corner radius, and lead-in / base chamfers."""

    outer_wall_thickness: float = param(
        2.6,
        desc="Minimum exterior perimeter wall thickness",
        unit="mm",
        min=1.6,
        max=8.0,
        step=0.1,
    )
    divider_thickness: float = param(
        2.4,
        desc="Minimum interior wall thickness between adjacent bottle wells",
        unit="mm",
        min=1.2,
        max=8.0,
        step=0.1,
    )
    floor_thickness: float = param(
        3.0,
        desc="Solid floor thickness beneath the bottle wells",
        unit="mm",
        min=1.2,
        max=8.0,
        step=0.1,
    )
    outer_corner_radius: float = param(
        5.0,
        desc="Outer vertical corner radius for rectangular flat-base caddies",
        unit="mm",
        min=0.0,
        max=20.0,
        step=0.1,
        when={"gridfinity_base": None, "layout.contour": "rectangular"},
    )
    top_lead_in_chamfer: float = param(
        1.2,
        label="Top Lead-In Chamfer",
        desc="Conical top bevel around each well opening for one-handed bottle drop-in",
        unit="mm",
        min=0.0,
        max=3.0,
        step=0.1,
    )
    bottom_chamfer: float = param(
        0.8,
        desc="Outer bottom perimeter bevel to reduce elephant's foot (flat base)",
        unit="mm",
        min=0.0,
        max=3.0,
        step=0.1,
        when={"gridfinity_base": None},
    )


@dataclass
class FeaturesParams:
    """Label-viewing / finger-grip windows and optional bottom drain holes."""

    viewing_windows: bool = param(
        True,
        label="Label Viewing Windows",
        desc="Support-free U-shaped cutouts on front/back outer wells to read bottle labels and grip bottles",
    )
    window_width_ratio: float = param(
        0.7,
        label="Window Width Ratio",
        desc="Viewing window width as a fraction of well diameter",
        min=0.25,
        max=0.75,
        step=0.05,
        when={"viewing_windows": True},
    )
    window_depth_ratio: float = param(
        0.7,
        label="Window Depth Ratio",
        desc="Viewing window depth as a fraction of wall height from the top rim",
        min=0.20,
        max=0.75,
        step=0.05,
        when={"viewing_windows": True},
    )
    drain_holes: bool = param(
        False,
        label="Bottom Drain Holes",
        desc="Cut centered floor holes for airflow/push-out (leave off for a drip-catching oil floor)",
        when={"gridfinity_base": None},
    )
    drain_hole_ratio: float = param(
        0.45,
        label="Drain Hole Ratio",
        desc="Bottom drain hole diameter as a fraction of well diameter",
        min=0.20,
        max=0.75,
        step=0.05,
        when={"gridfinity_base": None, "drain_holes": True},
    )


@dataclass
class TestFitParams:
    """Single-well test-fit mode for fast clearance verification."""

    enabled: bool = param(
        False,
        desc="Generate a single 1×1 circular collar to verify bottle fit before printing the full caddy",
    )
    height: float = param(
        15.0,
        label="Test Collar Height",
        desc="Reduced wall height for a fast fit-check print",
        unit="mm",
        min=6.0,
        max=50.0,
        step=0.5,
    )
    open_bottom: bool = param(
        True,
        desc="Omit the floor so the test collar prints faster and slides over the bottle body",
    )


@dataclass
class CaseMagnetParams:
    """Top-face magnet pockets so two identical caddies close into a carrying case."""

    magnet: MagnetDiscParams = group(
        MagnetDiscParams,
        preset="disc_6x2",
        desc="The magnets you are using: pick a size, or add your own measured size to the Magnet Disc spec",
    )
    clearance: float = param(
        0.2,
        label="Diametral Clearance",
        desc="Extra pocket diameter over the magnet (lower for a press fit, higher for glue)",
        unit="mm",
        min=-0.2,
        max=0.6,
        step=0.05,
    )
    recess: float = param(
        0.2,
        desc="Extra pocket depth so magnets sit just below the top face",
        unit="mm",
        min=0.0,
        max=1.0,
        step=0.05,
    )
    polarity: Literal["matched_pair", "interchangeable"] = param(
        "matched_pair",
        label="Polarity Style",
        desc=(
            "matched_pair: every magnet in one half goes in the same way up, and every magnet "
            "in the other half the opposite way. interchangeable: a dot marks the pockets that "
            "take their magnet the other way up, so any two copies close together, but no "
            "pocket can sit on a center line"
        ),
    )
    count: int | None = param(
        None,
        label="Magnet Count",
        desc=(
            "Magnets per half (Auto = every spot that fits). Pockets come in mirror-image "
            "sets, so only some counts are possible; any other count is an error that lists them"
        ),
        min=1,
        max=40,
        step=1,
    )


@base_preset(
    "2oz Bottle 6-Pack - Flat Base",
    desc="Flat-base pit caddy sized for 6 TLR brand 2oz shock oil bottles (~35 mm OD) with label-viewing windows",
)
@dataclass
class BottleCaddyParams:
    """Master parameter schema for the Bottle Caddy generator."""

    bottle: BottleParams = group(BottleParams)
    layout: LayoutParams = group(LayoutParams)
    gridfinity_base: GridfinityBaseParams | None = group(
        GridfinityBaseParams,
        enabled=False,
        label="Gridfinity Base",
    )
    structure: StructureParams = group(StructureParams)
    features: FeaturesParams = group(FeaturesParams)
    magnets: CaseMagnetParams | None = group(
        CaseMagnetParams,
        enabled=False,
        label="Case Magnets",
        desc=(
            "Magnet pockets in the top face: print the caddy twice and flip one onto the "
            "other to close it into a case. Needs a layout that is the same when mirrored"
        ),
    )
    test_fit: TestFitParams = group(TestFitParams)


def _build_wells(
    well_d: float,
    layout: LayoutParams,
    divider: float,
) -> list[_Well]:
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


def _outline_sketch(
    wells: list[_Well],
    well_d: float,
    s: StructureParams,
    use_scalloped: bool,
    outer_x: float,
    outer_y: float,
    corner_r: float,
) -> Sketch:
    """Build the caddy's plan-view silhouette on Plane.XY."""
    with BuildSketch() as sk:
        if use_scalloped:
            outer_r = well_d / 2.0 + s.outer_wall_thickness
            with Locations([(w.cx, w.cy) for w in wells]):
                Circle(outer_r)
            # Ensure adjacent wells are solidly bridged even if outer_wall <= divider/2
            pitch_limit = (well_d + s.divider_thickness) * 1.15
            bridge_w = well_d * 0.65
            for i, w1 in enumerate(wells):
                for w2 in wells[i + 1 :]:
                    dist = math.hypot(w2.cx - w1.cx, w2.cy - w1.cy)
                    if 1e-3 < dist <= pitch_limit:
                        mx = (w1.cx + w2.cx) / 2.0
                        my = (w1.cy + w2.cy) / 2.0
                        ang = math.degrees(math.atan2(w2.cy - w1.cy, w2.cx - w1.cx))
                        with Locations(Location((mx, my, 0.0), (0.0, 0.0, ang))):
                            Rectangle(dist, bridge_w)
        elif corner_r > 0.05:
            RectangleRounded(outer_x, outer_y, corner_r)
        else:
            Rectangle(outer_x, outer_y)
    return sk.sketch


def _window_size(
    b: BottleParams,
    feat: FeaturesParams,
    well_d: float,
) -> tuple[float, float] | None:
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


# Minimum plastic between a magnet pocket and a well, window or outer face. Measured at
# the rim, where the top lead-in chamfer has already widened the wells.
_MAGNET_WALL = 0.8
_MAGNET_MARKER_DIAMETER = 1.6
_MAGNET_MARKER_DEPTH = 0.8


def _is_mirror_image(wells: list[_Well], sx: float, sy: float) -> bool:
    """True if scaling every well center by (sx, sy) lands on another well center."""
    return all(any(abs(w.cx * sx - o.cx) < 1e-6 and abs(w.cy * sy - o.cy) < 1e-6 for o in wells) for w in wells)


def _magnet_sites(
    wells: list[_Well],
    pitch: float,
    material: Sketch,
    rectangular: bool,
    outer_x: float,
    outer_y: float,
    corner_r: float,
    pocket_r: float,
    polarity: str,
    count: int | None,
) -> list[tuple[float, float, bool]]:
    """Choose top-face magnet pockets as (x, y, flipped).

    Closing the case turns one copy face down onto the other, which mirrors it about
    the X or Y axis, so every pocket must land on a pocket: they are placed in sets
    with their mirror images. A layout that mirrors both ways uses sets closed under
    both mirrors, so the lid can be flipped over either axis; that is why a pocket off
    both center lines brings three others with it.

    With a matched pair, each half has all its magnets one way up, so polarity needs
    nothing more. Interchangeable halves instead flip one pocket of each mirror pair
    (`flipped`, marked by a dot), so the poles that meet across the seam attract. A
    pocket on a mirror axis would then meet its own twin, which always repels, so none
    are placed there.
    """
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

    fits: dict[tuple[float, float], bool] = {}

    def fits_at(x: float, y: float) -> bool:
        key = (round(x, 4), round(y, 4))
        if key not in fits:
            keep_out = Pos(x, y) * Circle(pocket_r + _MAGNET_WALL)
            fits[key] = (keep_out - material).area < 1e-3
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

    spacing = 2.0 * pocket_r + _MAGNET_WALL

    def clashes(members: list[tuple[float, float]], chosen: list[tuple[float, float]]) -> bool:
        return any(math.hypot(px - qx, py - qy) < spacing for px, py in members for qx, qy in chosen)

    def pick(sets: list[list[tuple[float, float]]], target: int | None) -> list[tuple[float, float]] | None:
        """Take every set that fits, or the outermost combination of exactly `target` magnets."""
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

    if polarity == "matched_pair":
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
        if not sets:
            continue
        chosen = pick(sets, count)
        if chosen is None:
            total = sum(len(m) for m in sets)
            possible = [n for n in range(1, total + 1) if pick(sets, n) is not None]
            hint = (
                " The matched_pair polarity style also uses the center lines, which allows more."
                if polarity == "interchangeable"
                else ""
            )
            raise ValueError(
                f"{count} magnets cannot be placed as mirror images on this layout. "
                f"Possible counts: {', '.join(str(n) for n in possible)}.{hint}"
            )
        flip = polarity == "interchangeable"
        return [(x, y, flip and ((use_lr and x < 0.0) != (use_fb and y < 0.0))) for x, y in chosen]
    raise ValueError(
        f"No room for {2.0 * pocket_r:g} mm magnet pockets with {_MAGNET_WALL:g} mm of wall "
        "around them: thicken the dividers, use smaller magnets, or use a rectangular "
        "silhouette."
    )


def create_bottle_caddy(params: BottleCaddyParams) -> Part:
    """Generate the parametric bottle caddy solid."""
    if params.test_fit.enabled:
        return _build_test_fit_collar(params)

    b = params.bottle
    lay = params.layout
    s = params.structure
    feat = params.features
    gf = params.gridfinity_base
    use_gf = gf is not None

    well_d = b.diameter + b.clearance
    well_r = well_d / 2.0
    wells = _build_wells(well_d, lay, s.divider_thickness)

    min_cx = min(w.cx for w in wells)
    max_cx = max(w.cx for w in wells)
    min_cy = min(w.cy for w in wells)
    max_cy = max(w.cy for w in wells)

    min_outer_x = (max_cx - min_cx) + well_d + 2.0 * s.outer_wall_thickness
    min_outer_y = (max_cy - min_cy) + well_d + 2.0 * s.outer_wall_thickness

    if use_gf:
        assert gf is not None
        gx, gy, outer_x, outer_y = compute_gridfinity_footprint(
            min_outer_x,
            min_outer_y,
            grid_x=gf.grid_x,
            grid_y=gf.grid_y,
        )
        base_z = GRIDFINITY_FOOT_HEIGHT
        corner_r = GRIDFINITY_CORNER_RADIUS
        use_scalloped = False
    else:
        gx, gy = 0, 0
        outer_x = min_outer_x
        outer_y = min_outer_y
        base_z = 0.0
        corner_r = min(s.outer_corner_radius, outer_x / 2.0 - 0.2, outer_y / 2.0 - 0.2)
        use_scalloped = lay.contour == "scalloped"

    floor_top_z = base_z + s.floor_thickness
    top_z = floor_top_z + b.wall_height
    body_h = s.floor_thickness + b.wall_height

    # Clamp lead-in chamfer so it never breaks through walls or dividers
    min_wall = min(s.outer_wall_thickness, s.divider_thickness / 2.0)
    lead_in = min(s.top_lead_in_chamfer, max(0.0, min_wall - 0.25), b.wall_height * 0.25)

    outline = _outline_sketch(wells, well_d, s, use_scalloped, outer_x, outer_y, corner_r)
    window = _window_size(b, feat, well_d)

    mag = params.magnets
    magnet_sites: list[tuple[float, float, bool]] = []
    pocket_r = 0.0
    if mag is not None:
        pocket_r = (mag.magnet.diameter + mag.clearance) / 2.0
        # Plastic left at the rim: the outline less the chamfer-widened wells and windows.
        material = outline - (Sketch() + [Pos(w.cx, w.cy) * Circle(well_r + lead_in + 0.05) for w in wells])
        if window is not None:
            reach = outer_y
            material -= Sketch() + [
                Pos(w.cx, w.cy + side * reach / 2.0) * Rectangle(window[0], reach)
                for w in wells
                for side in _window_sides(w, lay.rows)
            ]
        magnet_sites = _magnet_sites(
            wells,
            well_d + s.divider_thickness,
            material,
            rectangular=not use_scalloped,
            outer_x=outer_x,
            outer_y=outer_y,
            corner_r=corner_r,
            pocket_r=pocket_r,
            polarity=mag.polarity,
            count=mag.count,
        )

    with BuildPart() as bp:
        # 1. Optional Gridfinity base feet (z = 0 -> 4.75 mm)
        if use_gf:
            assert gf is not None
            insert(create_gridfinity_base(gf, grid_x=gx, grid_y=gy))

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
                for side in _window_sides(w, lay.rows):
                    # Cut from well center outward past the exterior wall
                    y_span = (
                        (outer_y / 2.0 - side * w.cy) + 2.0
                        if not use_scalloped
                        else (well_r + s.outer_wall_thickness + 2.0)
                    )
                    y_span = max(y_span, well_r + s.outer_wall_thickness + 2.0)
                    plane = Plane(
                        origin=(w.cx, w.cy, top_z),
                        x_dir=(-float(side), 0.0, 0.0),
                        z_dir=(0.0, float(side), 0.0),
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
    from slidercad import run_model

    params = BottleCaddyParams()
    part = create_bottle_caddy(params)
    run_model(part, export_filename(params), stl=EXPORT_STL, step=EXPORT_STEP)
