"""L-bracket for holding equipment in a 19-inch or 10-inch rack.

The front slots line up with the rail holes of the rack picked from the Equipment Rack spec.
"""

import math
from dataclasses import dataclass
from typing import Literal

from build123d import *
from slidercad import group, param, register_libraries

register_libraries(__file__)

from specs.equipment_rack import EquipmentRackParams

MODEL_NAME: str = "Rack Bracket"

# Least plastic left between a side hole and the opening, and between a rack slot and the ear's edge.
_HOLE_WALL = 1.0
_SLOT_WALL = 2.0


@dataclass
class CoreParams:
    """Size of the bracket."""

    u_count: int = param(
        2, label="Rack Units", description="Bracket height in rack units", unit="U", min=1, max=8, step=1
    )
    height_margin: float = param(
        1.2,
        description="Taken off the total height so stacked brackets do not bind",
        unit="mm",
        min=0.0,
        max=4.0,
        step=0.1,
    )
    bracket_length: float = param(
        150.0, description="How far the side plate reaches back into the rack", unit="mm", min=40.0, max=350.0, step=5.0
    )
    front_flange_width: float = param(
        20.0,
        description="Width of the ear that bolts to the rail",
        unit="mm",
        min=lambda p: _min_flange_width(p),
        max=40.0,
        step=1.0,
    )
    thickness: float = param(
        3.0, description="Thickness of the ear and the side plate", unit="mm", min=1.5, max=8.0, step=0.5
    )
    inner_bend_radius: float = param(
        1.5, description="Rounds and strengthens the inside of the bend", unit="mm", min=0.0, max=5.0, step=0.5
    )
    outer_corner_radius: float = param(
        1.5,
        description="Rounds the outside edges of the ear and the rear end; thicker walls allow more",
        unit="mm",
        min=0.0,
        max=lambda p: _max_corner_radius(p.core),
        step=0.5,
    )


@dataclass
class SideHolesParams:
    """Holes in the side plate for screwing on the equipment."""

    enabled: bool = param(True, description="Cut the rows of holes in the side plate")
    diameter: float = param(
        3.3,
        description="Pilot hole for an M4 screw that threads straight into the plastic",
        unit="mm",
        min=2.0,
        max=6.0,
        step=0.1,
        when={"enabled": True},
    )
    spacing_x: float = param(
        25.0,
        label="Column Spacing (X)",
        description="Distance between columns of holes",
        unit="mm",
        min=10.0,
        max=60.0,
        step=1.0,
        when={"enabled": True},
    )
    rear_offset: float = param(
        15.0,
        description="Distance from the rear end to the first column of holes",
        unit="mm",
        min=5.0,
        max=lambda p: max(5.0, min(40.0, _hole_run(p.core) - p.side_holes.min_front_clearance)),
        step=1.0,
        when={"enabled": True},
    )
    min_front_clearance: float = param(
        10.0,
        description="Space behind the ear that is kept free of holes",
        unit="mm",
        min=5.0,
        max=lambda p: max(5.0, min(60.0, _hole_run(p.core) - p.side_holes.rear_offset)),
        step=1.0,
        when={"enabled": True},
    )
    edge_offset: float | None = param(
        None,
        description="Distance from the top and bottom edges to the outer rows of holes (Auto = 9.7 mm, or 5 mm on 1U)",
        unit="mm",
        min=5.0,
        max=lambda p: _max_edge_offset(p),
        step=0.1,
        when=lambda p: _has_edge_rows(p),
    )
    rows: list[float] | None = param(
        None,
        description="Exact height of each row, from the bottom of the bracket (Auto = placed to suit the height)",
        item_label="Row",
        unit="mm",
        step=0.5,
        when={"enabled": True},
    )


@dataclass
class CutoutParams:
    """Opening in the side plate for airflow."""

    style: Literal["hex", "window", "none"] = param(
        "hex", description="hex: a honeycomb grille. window: one open rectangle. none: a solid plate"
    )
    align_to_holes: bool = param(
        True,
        label="Align To Side Holes",
        description="Center the opening on the side holes instead of on the plate",
        when={"style": ["hex", "window"], "side_holes.enabled": True},
    )
    width: float | None = param(
        None,
        label="Window Width",
        description="How wide the opening is (Auto = as wide as the side holes)",
        unit="mm",
        min=lambda p: _min_window_width(p),
        max=lambda p: _down(_band_width(p.core), 0.5),
        step=0.5,
        when={"style": ["hex", "window"]},
    )
    offset_x: float = param(
        0.0,
        label="Window X Offset",
        description="Moves the opening along the bracket; higher values move it toward the rear",
        unit="mm",
        min=lambda p: _up(_offset_range(p)[0], 0.5),
        max=lambda p: _down(_offset_range(p)[1], 0.5),
        step=0.5,
        when=lambda p: _can_slide(p),
    )
    margin_z: float | None = param(
        None,
        label="Z Margin",
        description="Solid band kept above and below the opening (Auto = 15 mm, or 8 mm on 1U, and clear of the holes)",
        unit="mm",
        min=lambda p: _up(_min_margin_z(p), 0.5),
        max=lambda p: _last_margin_z(p),
        step=0.5,
        when={"style": ["hex", "window"]},
    )
    corner_radius: float = param(
        1.0,
        description="Rounds the corners of the opening",
        unit="mm",
        min=0.0,
        max=lambda p: _max_window_radius(*_window_size(p)),
        step=0.5,
        when={"style": ["hex", "window"]},
    )
    snap_to_cells: bool = param(
        True,
        label="Snap To Cells",
        description="Shrink the opening slightly so its edges cut the honeycomb cleanly",
        when={"style": "hex"},
    )
    hex_radius: float = param(
        4.5,
        description="Size of each hexagon, from its center to a corner",
        unit="mm",
        min=2.0,
        max=lambda p: _max_hex_radius(p),
        step=0.5,
        when={"style": "hex"},
    )
    hex_wall_thickness: float = param(
        1.5,
        description="Plastic left between neighboring hexagons",
        unit="mm",
        min=0.8,
        max=5.0,
        step=0.1,
        when={"style": "hex"},
    )
    hex_stagger_z: bool = param(
        False,
        label="Stagger Half Row",
        description="Put a gap between rows on the center line instead of a row of hexagons",
        when={"style": "hex"},
    )
    hex_offset_x: float = param(
        0.0,
        label="Hex Offset X",
        description="Moves the honeycomb sideways inside the opening",
        unit="mm",
        min=lambda p: -_max_hex_offset(p.cutout)[0],
        max=lambda p: _max_hex_offset(p.cutout)[0],
        step=0.25,
        when={"style": "hex"},
    )
    hex_offset_z: float = param(
        0.0,
        label="Hex Offset Z",
        description="Moves the honeycomb up or down inside the opening",
        unit="mm",
        min=lambda p: -_max_hex_offset(p.cutout)[1],
        max=lambda p: _max_hex_offset(p.cutout)[1],
        step=0.25,
        when={"style": "hex"},
    )
    hex_min_cell: float = param(
        0.25,
        label="Min Cell Fraction",
        description="Leave out cut-off hexagons smaller than this fraction of a whole one",
        min=0.0,
        max=1.0,
        step=0.05,
        when={"style": "hex"},
    )


@dataclass
class RackSlotsParams:
    """Slots in the front ear for the rack screws."""

    width: float = param(
        9.5,
        label="Slot Length",
        description="A longer slot leaves more room to line the bracket up with the rail",
        unit="mm",
        min=lambda p: _min_slot_length(p),
        max=lambda p: _max_slot_length(p),
        step=0.5,
    )
    clearance: float = param(
        0.5, description="How much taller each slot is than the rack screw", unit="mm", min=0.0, max=2.0, step=0.1
    )
    x_center: float = param(
        10.0,
        label="Slot X Center",
        description="Distance from the outside of the side plate to the middle of the slot",
        unit="mm",
        min=lambda p: _up(_slot_x_range(p)[0], 0.5),
        max=lambda p: _down(_slot_x_range(p)[1], 0.5),
        step=0.5,
    )
    single_slot_1u: bool = param(
        False,
        label="Single Slot (1U)",
        description="Use one slot in the middle instead of one at each end",
        when={"core.u_count": 1},
    )
    z_positions: list[float] | None = param(
        None,
        label="Z Positions",
        description="Exact height of each slot, from the bottom of the bracket (Auto = on the rail holes)",
        item_label="Slot Z",
        unit="mm",
        step=0.5,
    )


@dataclass
class RackBracketParams:
    """Parameters for the rack bracket."""

    rack: EquipmentRackParams = group(
        EquipmentRackParams,
        preset="rack_19in_m6",
        description="The rack this bracket mounts in; sets the unit height, slot positions and screw size",
    )
    core: CoreParams = group(CoreParams)
    side_holes: SideHolesParams = group(SideHolesParams)
    cutout: CutoutParams = group(CutoutParams)
    rack_slots: RackSlotsParams = group(RackSlotsParams)

    @property
    def total_height(self) -> float:
        """Total bracket height including stacking margin deduction."""
        return self.core.u_count * self.rack.unit_height - self.core.height_margin


def _clip_poly_axis(poly: list[tuple[float, float]], is_inside, intersect_edge) -> list[tuple[float, float]]:
    """Sutherland-Hodgman clip of a 2D polygon against a single half-plane."""
    if not poly:
        return []
    out: list[tuple[float, float]] = []
    prev = poly[-1]
    prev_in = is_inside(prev)
    for curr in poly:
        curr_in = is_inside(curr)
        if curr_in:
            if not prev_in:
                out.append(intersect_edge(prev, curr))
            out.append(curr)
        elif prev_in:
            out.append(intersect_edge(prev, curr))
        prev = curr
        prev_in = curr_in
    return out


def _clip_poly_rect(
    poly: list[tuple[float, float]], x_min: float, x_max: float, z_min: float, z_max: float
) -> list[tuple[float, float]]:
    """Exact clip of a 2D convex polygon against [x_min, x_max] x [z_min, z_max]."""
    p = _clip_poly_axis(
        poly, lambda pt: pt[0] >= x_min, lambda a, b: (x_min, a[1] + (b[1] - a[1]) * (x_min - a[0]) / (b[0] - a[0]))
    )
    p = _clip_poly_axis(
        p, lambda pt: pt[0] <= x_max, lambda a, b: (x_max, a[1] + (b[1] - a[1]) * (x_max - a[0]) / (b[0] - a[0]))
    )
    p = _clip_poly_axis(
        p, lambda pt: pt[1] >= z_min, lambda a, b: (a[0] + (b[0] - a[0]) * (z_min - a[1]) / (b[1] - a[1]), z_min)
    )
    p = _clip_poly_axis(
        p, lambda pt: pt[1] <= z_max, lambda a, b: (a[0] + (b[0] - a[0]) * (z_max - a[1]) / (b[1] - a[1]), z_max)
    )
    cleaned: list[tuple[float, float]] = []
    for pt in p:
        if not cleaned or math.hypot(pt[0] - cleaned[-1][0], pt[1] - cleaned[-1][1]) > 1e-6:
            cleaned.append(pt)
    if len(cleaned) > 1 and math.hypot(cleaned[0][0] - cleaned[-1][0], cleaned[0][1] - cleaned[-1][1]) <= 1e-6:
        cleaned.pop()
    return cleaned


def _poly_area(poly: list[tuple[float, float]]) -> float:
    """Compute unsigned area of a 2D polygon via the shoelace formula."""
    area = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return abs(area) * 0.5


def _hex_pitch(hex_radius: float, hex_wall_thickness: float) -> tuple[float, float]:
    """Distance between neighboring hexagons in a row, and between rows."""
    return math.sqrt(3) * hex_radius + hex_wall_thickness, 1.5 * hex_radius + hex_wall_thickness * math.sqrt(3) / 2.0


def _build_hex_wires(
    window_center_x: float,
    window_center_z: float,
    window_width: float,
    window_height: float,
    corner_radius: float,
    hex_radius: float,
    hex_wall_thickness: float,
    stagger_z: bool = False,
    offset_x: float = 0.0,
    offset_z: float = 0.0,
    min_cell_fraction: float = 0.0,
) -> list[Wire]:
    """Build exact clipped honeycomb wires on Y=0 (Plane.XZ) without quadratic 2D booleans.

    The lattice is anchored on the window centre rather than its lower-left corner, so
    top and bottom (and left and right) are always clipped symmetrically. ``stagger_z``
    seats a row gap on the centreline instead of a row, ``offset_x`` / ``offset_z`` nudge
    the lattice from there, and ``min_cell_fraction`` drops edge slivers below that
    fraction of a whole hex's area.
    """
    flat_to_flat = math.sqrt(3) * hex_radius
    pitch_x, pitch_z = _hex_pitch(hex_radius, hex_wall_thickness)

    half_w = window_width / 2.0
    half_h = window_height / 2.0

    angles = [math.radians(30 + 60 * i) for i in range(6)]
    hex_offsets = [(hex_radius * math.cos(a), hex_radius * math.sin(a)) for a in angles]
    hex_half_x = flat_to_flat / 2.0
    hex_half_z = hex_radius

    x_min = window_center_x - half_w
    x_max = window_center_x + half_w
    z_min = window_center_z - half_h
    z_max = window_center_z + half_h
    cr = max(0.0, min(corner_radius, half_w, half_h))

    hex_area = 1.5 * math.sqrt(3) * hex_radius * hex_radius
    min_area = max(1e-4, min_cell_fraction * hex_area) - 1e-9

    # Lattice phase: a row (or, staggered, a gap) on the window centreline, then nudged.
    base_z = offset_z + (pitch_z / 2.0 if stagger_z else 0.0)
    rows = math.ceil((half_h + hex_half_z + abs(base_z)) / pitch_z)
    cols = math.ceil((half_w + hex_half_x + abs(offset_x) + pitch_x) / pitch_x)

    wires: list[Wire] = []
    corner_hex_2d: list[list[tuple[float, float]]] = []

    for row in range(-rows, rows + 1):
        hz = window_center_z + base_z + row * pitch_z
        if hz - hex_half_z >= z_max - 1e-6 or hz + hex_half_z <= z_min + 1e-6:
            continue
        x_stagger = (pitch_x / 2.0) if (row % 2) else 0.0
        for col in range(-cols, cols + 1):
            hx = window_center_x + offset_x + x_stagger + col * pitch_x
            if hx + hex_half_x <= x_min + 1e-6 or hx - hex_half_x >= x_max - 1e-6:
                continue

            poly = [(hx + dx, hz + dz) for dx, dz in hex_offsets]

            # Hexes overlapping a rounded corner square use exact OCCT face intersection;
            # all interior and straight-edge hexes clip directly in pure Python.
            touches_corner = False
            if cr > 0:
                near_x = (hx - hex_half_x < x_min + cr) or (hx + hex_half_x > x_max - cr)
                near_z = (hz - hex_half_z < z_min + cr) or (hz + hex_half_z > z_max - cr)
                touches_corner = near_x and near_z

            if touches_corner:
                corner_hex_2d.append(poly)
            else:
                clipped = _clip_poly_rect(poly, x_min, x_max, z_min, z_max)
                if len(clipped) >= 3 and _poly_area(clipped) >= min_area:
                    wires.append(Wire.make_polygon([(px, 0.0, pz) for px, pz in clipped]))

    if corner_hex_2d:
        with BuildSketch() as win_sk:
            with Locations((window_center_x, window_center_z)):
                RectangleRounded(window_width, window_height, radius=cr)
        win_face_xy = win_sk.face()
        for poly in corner_hex_2d:
            hf_xy = Face(Wire.make_polygon([(px, pz, 0.0) for px, pz in poly]))
            res = hf_xy.intersect(win_face_xy)
            if res is not None:
                for f in res.faces():
                    if f.area >= min_area:
                        wires.append(Plane.XZ.from_local_coords(f.outer_wire()))

    return wires


def _snap_window_to_cells(
    width: float, height: float, hex_radius: float, hex_wall_thickness: float, stagger_z: bool
) -> tuple[float, float]:
    """Shrink a window so its edges land cleanly on the honeycomb lattice.

    The lattice is centred on the window, so the fit is set by how many whole pitches
    reach out from the centreline. Shrinking rather than growing keeps the result inside
    whatever span the caller already decided it could afford.

    Vertically the rows are discrete, so the edge can sit tangent to the outermost
    tips and every row comes out whole. Horizontally it cannot: a staggered lattice
    offsets alternate rows by half a pitch, and an odd row's cell always spans the gap
    between two even-row cells, so a straight edge has to cut one parity. Snapping the
    width to a whole multiple of the pitch puts the edge through one parity's cell centres,
    which cuts those into clean half cells and leaves every other row whole with half a wall
    to spare - the tidiest a rectangular honeycomb edge can be. An odd multiple halves the
    staggered rows, an even one halves the rows through the centreline; both read the same,
    so either is taken and the width never falls by more than a single pitch.
    """
    pitch_x, pitch_z = _hex_pitch(hex_radius, hex_wall_thickness)

    pitches = math.floor(width / pitch_x + 1e-9)
    if pitches >= 1:
        width = pitches * pitch_x

    reach = (height / 2.0 - hex_radius) / pitch_z + 1e-9
    if stagger_z:
        rows = math.floor(reach + 0.5)
        if rows >= 1:
            height = 2.0 * ((rows - 0.5) * pitch_z + hex_radius)
    else:
        rows = math.floor(reach)
        if rows >= 0:
            height = 2.0 * (rows * pitch_z + hex_radius)

    return width, height


def _down(value: float, step: float) -> float:
    """The last slider step at or below a limit."""
    return round(math.floor(value / step + 1e-6) * step, 6)


def _up(value: float, step: float) -> float:
    """The first slider step at or above a limit."""
    return -_down(-value, step)


def _slot_height(p: RackBracketParams) -> float:
    """Height of each front slot: the rack screw plus its clearance."""
    return p.rack.screw_diameter + p.rack_slots.clearance


def _slot_length(p: RackBracketParams) -> float:
    """Length of each front slot, which has to be longer than it is tall."""
    return max(p.rack_slots.width, _slot_height(p) + 0.1)


def _min_slot_length(p: RackBracketParams) -> float:
    """The first half millimetre longer than the slot is tall."""
    return max(5.0, _down(_slot_height(p) + 0.5, 0.5))


def _max_slot_length(p: RackBracketParams) -> float:
    """The longest slot that stays between the side plate and the ear's edge without moving."""
    x = p.rack_slots.x_center
    room = min(x - p.core.thickness, p.core.front_flange_width - _SLOT_WALL - x)
    return max(_min_slot_length(p), min(15.0, _down(2.0 * room, 0.5)))


def _min_flange_width(p: RackBracketParams) -> float:
    """The narrowest ear that holds a whole slot beside the side plate."""
    return max(15.0, _up(p.core.thickness + _slot_length(p) + _SLOT_WALL, 1.0))


def _slot_x_range(p: RackBracketParams) -> tuple[float, float]:
    """Slot centers that keep the slot out of the side plate and inside the ear."""
    half = _slot_length(p) / 2.0
    lowest = p.core.thickness + half
    return lowest, max(lowest, p.core.front_flange_width - _SLOT_WALL - half)


def _hole_run(core: CoreParams) -> float:
    """Length of side plate behind the ear."""
    return core.bracket_length - core.thickness


def _side_hole_columns(core: CoreParams, side: SideHolesParams) -> list[float]:
    """X positions of the side hole columns, walked forward from the rear-most column."""
    if not side.enabled or side.diameter <= 0:
        return []
    min_x = core.thickness + side.min_front_clearance
    columns: list[float] = []
    cur_x = core.bracket_length - side.rear_offset
    while cur_x >= min_x:
        columns.append(cur_x)
        cur_x -= side.spacing_x
    return columns


def _has_edge_rows(p: RackBracketParams) -> bool:
    """Whether the holes sit in rows along the top and bottom edges.

    A solid 1U plate has one row through its middle instead, where an opening would be.
    """
    return p.side_holes.enabled and not p.side_holes.rows and (p.core.u_count > 1 or p.cutout.style != "none")


def _edge_offset(p: RackBracketParams) -> float:
    """Height of the bottom row of holes, and depth of the top one."""
    if p.side_holes.edge_offset is not None:
        return p.side_holes.edge_offset
    return 9.7 if p.core.u_count > 1 else 5.0


def _max_edge_offset(p: RackBracketParams) -> float:
    """The furthest the rows can move in before they reach the opening."""
    if p.cutout.style == "none":
        return 20.0
    margin = p.cutout.margin_z if p.cutout.margin_z is not None else _max_margin_z(p)
    return max(5.0, min(20.0, _down(margin - _HOLE_WALL - p.side_holes.diameter / 2.0, 0.1)))


def _min_margin_z(p: RackBracketParams) -> float:
    """The thinnest band that keeps the opening clear of the rows of holes."""
    if not _has_edge_rows(p):
        return 6.0
    return max(6.0, _edge_offset(p) + p.side_holes.diameter / 2.0 + _HOLE_WALL)


def _max_margin_z(p: RackBracketParams) -> float:
    """The widest band that leaves an opening, one whole hexagon tall for a honeycomb."""
    height = 2.0 * p.cutout.hex_radius if p.cutout.style == "hex" else 5.0
    return min(30.0, (p.total_height - height) / 2.0)


def _wanted_margin_z(p: RackBracketParams) -> float:
    """Solid band above and below the opening as set, with Auto worked out."""
    if p.cutout.margin_z is not None:
        return p.cutout.margin_z
    return max(_min_margin_z(p), 15.0 if p.core.u_count > 1 else 8.0)


def _margin_z(p: RackBracketParams) -> float:
    """Solid band above and below the opening, kept between the holes and a whole hexagon."""
    return max(_min_margin_z(p), min(_wanted_margin_z(p), _max_margin_z(p)))


def _last_margin_z(p: RackBracketParams) -> float:
    """The last margin that changes the opening, which loses whole rows when snapped to the honeycomb."""
    cutout = p.cutout
    most = _down(_max_margin_z(p), 0.5)
    if cutout.style == "hex" and cutout.snap_to_cells:
        height = p.total_height - 2.0 * most
        snapped = _snap_window_to_cells(
            0.0, height, cutout.hex_radius, cutout.hex_wall_thickness, cutout.hex_stagger_z
        )[1]
        if snapped < height:
            # The first step too narrow for one more row at the top and bottom.
            pitch_z = _hex_pitch(cutout.hex_radius, cutout.hex_wall_thickness)[1]
            most = min(most, _up((p.total_height - snapped) / 2.0 - pitch_z, 0.5))
    return max(_up(_min_margin_z(p), 0.5), most)


def _window_band(core: CoreParams) -> tuple[float, float]:
    """Where an opening may start and end: the plate itself, clear of the bend at the front."""
    return core.thickness + core.inner_bend_radius + 2.0, core.bracket_length - 2.0


def _band_width(core: CoreParams) -> float:
    low, high = _window_band(core)
    return high - low


def _min_window_width(p: RackBracketParams) -> float:
    """The narrowest opening, one whole hexagon wide for a honeycomb."""
    return max(10.0, _up(math.sqrt(3) * p.cutout.hex_radius, 0.5)) if p.cutout.style == "hex" else 10.0


def _full_window_width(p: RackBracketParams) -> float:
    """Width of the opening before it is snapped to the honeycomb.

    Auto spans the end screw holes outer edge to outer edge, which is the alignment the
    screws actually read as.
    """
    columns = _side_hole_columns(p.core, p.side_holes)
    if p.cutout.width is not None:
        width = p.cutout.width
    elif len(columns) >= 2:
        width = max(columns) - min(columns) + p.side_holes.diameter
    else:
        width = _band_width(p.core)
    return min(max(width, _min_window_width(p)), _band_width(p.core))


def _window_size(p: RackBracketParams) -> tuple[float, float]:
    """Width and height of the opening as it is cut."""
    cutout = p.cutout
    width, height = _full_window_width(p), p.total_height - 2.0 * _margin_z(p)
    if cutout.style == "hex" and cutout.snap_to_cells:
        return _snap_window_to_cells(width, height, cutout.hex_radius, cutout.hex_wall_thickness, cutout.hex_stagger_z)
    return width, height


def _window_anchor(p: RackBracketParams) -> float:
    """Center of the opening before it is offset, moved in where it would run off the plate."""
    low, high = _window_band(p.core)
    half = _window_size(p)[0] / 2.0
    columns = _side_hole_columns(p.core, p.side_holes)
    if p.cutout.align_to_holes and len(columns) >= 2:
        center = (min(columns) + max(columns)) / 2.0
    else:
        center = (low + high) / 2.0
    return min(max(center, low + half), high - half)


def _offset_range(p: RackBracketParams) -> tuple[float, float]:
    """How far the opening can slide toward the front and the rear."""
    low, high = _window_band(p.core)
    half = _window_size(p)[0] / 2.0
    anchor = _window_anchor(p)
    return low + half - anchor, high - half - anchor


def _can_slide(p: RackBracketParams) -> bool:
    """Whether there is an opening with a step of room to slide in."""
    if p.cutout.style == "none":
        return False
    low, high = _offset_range(p)
    return _up(low, 0.5) < _down(high, 0.5)


def _max_window_radius(width: float, height: float) -> float:
    """The largest corner rounding that still leaves the opening straight sides."""
    return min(10.0, _down(min(width, height) / 2.0 - 0.1, 0.5))


def _max_hex_radius(p: RackBracketParams) -> float:
    """The largest hexagon that fits whole in the opening."""
    width = p.cutout.width if p.cutout.width is not None else _full_window_width(p)
    return max(2.0, min(12.0, _down(min(p.total_height / 2.0 - _wanted_margin_z(p), width / math.sqrt(3)), 0.5)))


def _max_hex_offset(cutout: CutoutParams) -> tuple[float, float]:
    """How far the honeycomb can move sideways and up before it repeats."""
    pitch_x, pitch_z = _hex_pitch(cutout.hex_radius, cutout.hex_wall_thickness)
    return _down(pitch_x / 2.0, 0.25), _down(pitch_z, 0.25)


def _max_corner_radius(core: CoreParams) -> float:
    """Largest outer corner radius, kept inside the wall so the fillet can always be built."""
    return min(5.0, core.thickness - 0.5)


def _corner_radius(core: CoreParams) -> float:
    return min(core.outer_corner_radius, _max_corner_radius(core))


def _build_l_profile_solid(core: CoreParams, x_end: float, total_height: float) -> Solid:
    """Extrude the L-bracket base profile from X=0 to X=x_end."""
    with BuildSketch(Plane.XY) as profile:
        with BuildLine():
            Polyline(
                (0, 0),
                (x_end, 0),
                (x_end, core.thickness),
                (core.thickness, core.thickness),
                (core.thickness, core.front_flange_width),
                (0, core.front_flange_width),
                (0, 0),
            )
        make_face()

        inner_vert = profile.vertices().filter_by(
            lambda v: abs(v.X - core.thickness) < 0.01 and abs(v.Y - core.thickness) < 0.01
        )
        if core.inner_bend_radius > 0 and len(inner_vert) > 0:
            fillet(inner_vert, radius=core.inner_bend_radius)

        # Selected after the bend fillet, which rebuilds the face and its vertices.
        outer_verts = profile.vertices().filter_by(
            lambda v: (
                (abs(v.X - core.bracket_length) < 0.01 and abs(v.Y) < 0.01)
                or (abs(v.X) < 0.01 and abs(v.Y - core.front_flange_width) < 0.01)
            )
        )
        if _corner_radius(core) > 0 and len(outer_verts) > 0:
            fillet(outer_verts, radius=_corner_radius(core))

    return extrude(profile.face(), amount=total_height)


def create(params: RackBracketParams) -> Part:
    """Build the rack bracket."""
    rack = params.rack
    core = params.core
    side = params.side_holes
    cutout = params.cutout
    slots = params.rack_slots
    total_height = params.total_height

    # 1. Front flange mounting slots, on the rail holes (scales with u_count). The bracket is
    #    height_margin short of its units, split evenly top and bottom, so rail hole heights
    #    shift down by half of it. The outermost holes carry the load; each unit in between
    #    adds its centre hole.
    rail_holes = [z - core.height_margin / 2.0 for z in rack.hole_heights(core.u_count)]
    slot_height = _slot_height(params)
    slot_length = _slot_length(params)
    slot_x_min, slot_x_max = _slot_x_range(params)
    slot_x = min(max(slots.x_center, slot_x_min), slot_x_max)
    if slots.z_positions:
        slot_z_positions = [float(z) for z in slots.z_positions]
    elif core.u_count == 1 and slots.single_slot_1u:
        slot_z_positions = [rail_holes[1]]
    else:
        slot_z_positions = [rail_holes[0], rail_holes[-1]]
        for u in range(1, core.u_count - 1):
            slot_z_positions.append(rail_holes[3 * u + 1])

    # 2. Center Window Cutout Wires (Honeycomb grill or open window on Y=0)
    #    The window is sized first, then placed: offset_x slides it along the plate rather
    #    than shrinking it, so asking for a width never costs the ability to position it.
    x_columns = _side_hole_columns(core, side)
    cutout_wires: list[Wire] = []
    if cutout.style != "none":
        window_width, window_height = _window_size(params)
        window_center_z = total_height / 2.0
        offset_min, offset_max = _offset_range(params)
        window_center_x = _window_anchor(params) + min(max(cutout.offset_x, offset_min), offset_max)
        window_radius = min(cutout.corner_radius, _max_window_radius(window_width, window_height))
        if cutout.style == "hex":
            cutout_wires = _build_hex_wires(
                window_center_x,
                window_center_z,
                window_width,
                window_height,
                window_radius,
                cutout.hex_radius,
                cutout.hex_wall_thickness,
                stagger_z=cutout.hex_stagger_z,
                offset_x=cutout.hex_offset_x,
                offset_z=cutout.hex_offset_z,
                min_cell_fraction=cutout.hex_min_cell,
            )
            if not cutout_wires:
                raise ValueError("No hexagon is whole enough to keep: lower Min Cell Fraction or Hex Radius.")
        else:
            with BuildSketch() as win_sk:
                with Locations((window_center_x, window_center_z)):
                    if window_radius > 0:
                        RectangleRounded(window_width, window_height, radius=window_radius)
                    else:
                        Rectangle(window_width, window_height)
            cutout_wires = [Plane.XZ.from_local_coords(win_sk.face().outer_wire())]

    # 3. Dynamic Side Plate Mounting Hole Wires (Scales automatically with u_count)
    z_positions: list[float] = []
    side_hole_wires: list[Wire] = []
    if x_columns:
        if side.rows:
            z_positions = [float(z) for z in side.rows]
        elif not _has_edge_rows(params):
            z_positions = [total_height / 2.0]
        else:
            edge_offset = _edge_offset(params)
            z_positions = [edge_offset, total_height - edge_offset]

            # A solid plate has room for a row at each intermediate U centre.
            if cutout.style == "none":
                for u in range(1, core.u_count - 1):
                    u_center_z = (u + 0.5) * rack.unit_height - (core.height_margin / 2.0)
                    z_positions.append(u_center_z)

        hole_radius = side.diameter / 2.0
        for h_x in x_columns:
            for h_z in z_positions:
                circle_edge = Edge.make_circle(
                    hole_radius, plane=Plane(origin=(h_x, 0.0, h_z), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
                )
                side_hole_wires.append(Wire([circle_edge]))

    # 4. Decide whether all side plate perforations can be extruded directly as a single
    #    planar Face(outer, inner_wires) (avoids costly 3D boolean cuts on 100+ faces).
    all_inner_wires = cutout_wires + side_hole_wires
    seam_x0 = core.thickness + core.inner_bend_radius + 0.5
    can_use_fast_slab = len(all_inner_wires) > 0 and seam_x0 < core.bracket_length - 1.0

    if can_use_fast_slab and side_hole_wires:
        hole_r = side.diameter / 2.0
        # Ensure side holes don't overlap each other
        sorted_x = sorted(x_columns)
        sorted_z = sorted(z_positions)
        if any(sorted_x[i + 1] - sorted_x[i] <= side.diameter + 0.1 for i in range(len(sorted_x) - 1)):
            can_use_fast_slab = False
        if any(sorted_z[i + 1] - sorted_z[i] <= side.diameter + 0.1 for i in range(len(sorted_z) - 1)):
            can_use_fast_slab = False
        # Ensure side holes don't overlap the cutout window
        if can_use_fast_slab and cutout_wires:
            win_x0 = window_center_x - window_width / 2.0
            win_x1 = window_center_x + window_width / 2.0
            win_z0 = window_center_z - window_height / 2.0
            win_z1 = window_center_z + window_height / 2.0
            for h_x in x_columns:
                for h_z in z_positions:
                    in_wx = (h_x + hole_r > win_x0 - 0.05) and (h_x - hole_r < win_x1 + 0.05)
                    in_wz = (h_z + hole_r > win_z0 - 0.05) and (h_z - hole_r < win_z1 + 0.05)
                    if in_wx and in_wz:
                        can_use_fast_slab = False
                        break
                if not can_use_fast_slab:
                    break

    if can_use_fast_slab:
        for w in all_inner_wires:
            bb = w.bounding_box()
            if (
                bb.min.X <= seam_x0 + 0.1
                or bb.max.X >= core.bracket_length - _corner_radius(core) - 0.2
                or bb.min.Z <= 0.1
                or bb.max.Z >= total_height - 0.1
            ):
                can_use_fast_slab = False
                break

    if can_use_fast_slab:
        # Fast path: extrude perforated side slab in one shot and fuse with front L-bend
        front_solid = _build_l_profile_solid(core, seam_x0, total_height)
        if slot_z_positions:
            with BuildSketch(Plane.YZ) as slots_sk:
                with Locations([(slot_x, z_pos) for z_pos in slot_z_positions]):
                    SlotOverall(slot_length, slot_height, rotation=0)
            if len(slots_sk.faces()) > 0:
                slot_cut = extrude(slots_sk.sketch, amount=core.thickness * 4, dir=(1, 0, 0))
                front_solid = front_solid - slot_cut

        # The rear end carries the rounded corner, so the slab with all its holes needs no fillet.
        radius = _corner_radius(core)
        seam_x1 = core.bracket_length - radius - 0.1
        slab_outer = Wire.make_polygon(
            [(seam_x0, 0.0, 0.0), (seam_x1, 0.0, 0.0), (seam_x1, 0.0, total_height), (seam_x0, 0.0, total_height)]
        )
        slab_solid = extrude(Face(slab_outer, inner_wires=all_inner_wires), amount=core.thickness, dir=(0, 1, 0))
        rear_solid = Pos(seam_x1, 0, 0) * Box(
            core.bracket_length - seam_x1, core.thickness, total_height, align=Align.MIN
        )
        if radius > 0:
            rear_edge = rear_solid.edges().filter_by(Axis.Z).sort_by(lambda e: e.center().X - e.center().Y)[-1]
            rear_solid = fillet(rear_edge, radius)

        fused = front_solid.fuse(slab_solid, rear_solid)
        return Part(children=[fused])

    # General fallback path (no side holes/cutouts, or overlapping/edge-clipping user parameters)
    bracket_solid = _build_l_profile_solid(core, core.bracket_length, total_height)
    if slot_z_positions:
        with BuildSketch(Plane.YZ) as slots_sk:
            with Locations([(slot_x, z_pos) for z_pos in slot_z_positions]):
                SlotOverall(slot_length, slot_height, rotation=0)
        if len(slots_sk.faces()) > 0:
            slot_cut = extrude(slots_sk.sketch, amount=core.thickness * 4, dir=(1, 0, 0))
            bracket_solid = bracket_solid - slot_cut

    if cutout_wires:
        cut_solids = [extrude(Face(w), amount=core.thickness * 4, dir=(0, 1, 0)) for w in cutout_wires]
        bracket_solid = bracket_solid - Compound(children=cut_solids)

    if side_hole_wires:
        hole_solids = [extrude(Face(w), amount=core.thickness * 4, dir=(0, 1, 0)) for w in side_hole_wires]
        bracket_solid = bracket_solid - Compound(children=hole_solids)

    return Part(children=[bracket_solid])


def export_filename(params: RackBracketParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    style = "solid" if params.cutout.style == "none" else params.cutout.style
    return f"rack_bracket_{params.core.u_count}u_{style}"


if __name__ == "__main__":
    from slidercad import main

    main()
