"""Straight, L-corner, T-shape, and cross spacers for drawers and enclosures."""

import math
from dataclasses import dataclass
from typing import Literal, NamedTuple

from build123d import *
from slidercad import group, param, param_list, register_libraries

register_libraries(__file__)

from helpers.limits import furthest
from helpers.tslot import _floor_step

_MIN_HEIGHT = 2.0
_MAX_HEIGHT = 250.0
_MIN_BRIDGE = 1.5  # solid left above or below a cutout so that it does not cut a leg in two
_MIN_NECK = 3.0  # narrowest spacer that has room for a hollow
_MIN_SCOOP_RADIUS = 4.0
_MIN_SCOOP_DEPTH = 0.5
_FLAT = 0.1  # straight stretch left between two rounded corners


@dataclass
class SpacerCutout:
    """One notch, pocket or hole in a leg of the spacer."""

    leg: Literal["x", "y"] = param("x", description="Which leg to cut; a straight spacer has only the one")
    align: Literal["start", "center", "end"] = param(
        "start", description="Where to measure from along the leg; on a corner piece, start is the corner end"
    )
    offset: float = param(
        0.0, description="Distance in from that end, or sideways from the center", unit="mm", step=1.0
    )
    v_align: Literal["top", "center", "bottom"] = param(
        "top", label="Vertical Align", description="Where to measure from up the side of the spacer"
    )
    v_offset: float = param(
        0.0,
        label="Vertical Offset",
        description="Distance in from the top or bottom, or up from the center; 0 leaves a notch open at that edge",
        unit="mm",
        step=1.0,
    )
    length: float = param(50.0, description="Size of the cutout along the leg", unit="mm", min=1.0, max=300.0, step=1.0)
    height: float = param(
        20.0, description="Size of the cutout up the side of the spacer", unit="mm", min=1.0, max=250.0, step=1.0
    )
    shape: Literal["rectangle", "circle", "chamfer"] = param(
        "rectangle", description="Outline of the cutout; chamfer slopes the corners of a rectangle"
    )
    radius: float = param(
        0.0,
        description="rectangle: rounds the inside corners. circle: radius of the circle (0 = sized to fit). chamfer: width of the slope (0 = 45°)",
        unit="mm",
        min=0.0,
        max=50.0,
        step=0.5,
    )
    entry_radius: float = param(
        0.0,
        description="Rounds or bevels the corners where the cutout opens at the top or bottom edge",
        unit="mm",
        min=0.0,
        max=20.0,
        step=0.5,
    )
    entry_treatment: Literal["fillet", "chamfer"] = param(
        "fillet", description="fillet: rounded corners. chamfer: beveled corners"
    )
    depth: float | None = param(
        None,
        description="How far into the leg to cut (Auto = all the way through)",
        unit="mm",
        min=0.5,
        max=150.0,
        step=0.5,
    )
    side: Literal["outer", "inner"] = param(
        "outer", description="Which face a partial cut starts from; outer is the side against the wall"
    )


def _min_leg_length(other_length: float) -> float:
    """A leg can be left out only while the other one is there."""
    return 0.0 if other_length > 0 else 1.0


def _legs(core: "CoreParams") -> tuple[float, float]:
    """The lengths of the legs that are built; 0 for one that is left out.

    A leg no longer than the other is wide does not stick out past it. When neither does, the longer one stays.
    """
    lx = max(0.0, core.leg_x_length)
    ly = max(0.0, core.leg_y_length)
    x_hidden = lx <= core.leg_y_width
    y_hidden = ly <= core.leg_x_width
    if lx > 0 and ly > 0 and (x_hidden or y_hidden):
        if x_hidden and (not y_hidden or ly >= lx):
            lx = 0.0
        else:
            ly = 0.0
    return lx, ly


def _align_position(align: str, max_pos: float, leg_name: str) -> float:
    """Where a leg starts along the other one before its offset."""
    mode = align.strip().lower()
    if mode == "start":
        return 0.0
    if mode == "center":
        return max_pos / 2.0
    if mode == "end":
        return max_pos
    raise ValueError(f"Invalid {leg_name}_align '{align}'. Expected 'start', 'center', or 'end'.")


def _end_position(core: "CoreParams", leg_name: str) -> float:
    """Where a leg sits when it is flush with the far end of the other one."""
    lx, ly = _legs(core)
    return lx - core.leg_y_width if leg_name == "leg_y" else ly - core.leg_x_width


def _offset_range(core: "CoreParams", align: str, leg_name: str) -> tuple[float, float]:
    """The offsets that still move a leg: it slides no further than the ends of the other one."""
    if not _is_junction(core):
        return 0.0, 0.0  # A straight spacer ignores the offsets.
    end = _end_position(core, leg_name)
    base = _align_position(align, end, leg_name)
    return -_floor_step(base, 0.5), _floor_step(end - base, 0.5)


def _leg_position(core: "CoreParams", align: str, offset: float, leg_name: str) -> float:
    """Where a leg of a two-leg spacer starts along the other one."""
    end = _end_position(core, leg_name)
    position = _align_position(align, end, leg_name) + offset
    # Less than one slider step from an end is flush with it.
    if position < 0.5:
        return 0.0
    return end if position > end - 0.5 else position


def _is_junction(core: "CoreParams") -> bool:
    return min(_legs(core)) > 0


@dataclass
class CoreParams:
    """Size of the spacer and its two legs."""

    height: float = param(
        56.0,
        description="How tall the spacer stands",
        unit="mm",
        min=lambda p: _min_height(p),
        max=_MAX_HEIGHT,
        step=1.0,
    )
    leg_x_length: float = param(
        0.0,
        description="Length along the X wall; 0 leaves this leg out",
        unit="mm",
        min=lambda p: _min_leg_length(p.core.leg_y_length),
        max=350.0,
        step=1.0,
    )
    leg_x_width: float = param(
        15.0,
        description="Width of the gap this leg fills",
        unit="mm",
        min=3.0,
        max=150.0,
        step=0.5,
        when=lambda p: _legs(p.core)[0] > 0,
    )
    leg_y_length: float = param(
        238.0,
        description="Length along the Y wall; 0 leaves this leg out",
        unit="mm",
        min=lambda p: _min_leg_length(p.core.leg_x_length),
        max=350.0,
        step=1.0,
    )
    leg_y_width: float = param(
        15.0,
        description="Width of the gap this leg fills",
        unit="mm",
        min=3.0,
        max=150.0,
        step=0.5,
        when=lambda p: _legs(p.core)[1] > 0,
    )


@dataclass
class JunctionParams:
    """Where the two legs meet, and mirrored versions."""

    mirror_x: bool = param(
        False, description="Flip left to right, for the opposite corner", when=lambda p: _can_mirror(p)
    )
    mirror_y: bool = param(
        False, description="Flip front to back, for the opposite corner", when=lambda p: _can_mirror(p)
    )
    leg_y_align: Literal["start", "center", "end"] = param(
        "start", description="Where Leg Y joins Leg X; center makes a T", when=lambda p: _is_junction(p.core)
    )
    leg_y_offset: float = param(
        0.0,
        description="Moves Leg Y along Leg X from that position",
        unit="mm",
        min=lambda p: _offset_range(p.core, p.junction.leg_y_align, "leg_y")[0],
        max=lambda p: _offset_range(p.core, p.junction.leg_y_align, "leg_y")[1],
        step=0.5,
        when=lambda p: _is_junction(p.core),
    )
    leg_x_align: Literal["start", "center", "end"] = param(
        "start", description="Where Leg X joins Leg Y; center makes a T", when=lambda p: _is_junction(p.core)
    )
    leg_x_offset: float = param(
        0.0,
        description="Moves Leg X along Leg Y from that position",
        unit="mm",
        min=lambda p: _offset_range(p.core, p.junction.leg_x_align, "leg_x")[0],
        max=lambda p: _offset_range(p.core, p.junction.leg_x_align, "leg_x")[1],
        step=0.5,
        when=lambda p: _is_junction(p.core),
    )


@dataclass
class EdgeTreatmentParams:
    """Rounded corners and the top edge."""

    corner_radius: float = param(
        2.0,
        description="Rounds the vertical corners",
        unit="mm",
        min=0.0,
        max=lambda p: _max_corner_radius(p),
        step=0.5,
        when=lambda p: _uses_corner_radius(p),
    )
    outer_corner_radius: float | None = param(
        None,
        description="Rounds the outside of the corner where the legs meet (Auto = same as Corner Radius)",
        unit="mm",
        min=0.0,
        max=lambda p: _max_outer_radius(p),
        step=0.5,
        when=lambda p: _layout(p).is_corner,
    )
    inner_corner_radius: float | None = param(
        4.0,
        description="Rounds the inside of the corner where the legs meet (Auto = same as Corner Radius)",
        unit="mm",
        min=0.0,
        max=lambda p: _max_inner_radius(p),
        step=0.5,
        when=lambda p: _is_junction(p.core),
    )
    end_corner_radius: float = param(
        0.0,
        description="Rounds the ends of the legs on corner pieces; leave at 0 to butt against another spacer",
        unit="mm",
        min=0.0,
        max=lambda p: _max_end_radius(p),
        step=0.5,
        when=lambda p: _is_junction(p.core),
    )
    edge_radius: float = param(
        1.0,
        description="Size of the rounding or bevel around the top edge",
        unit="mm",
        min=0.0,
        max=lambda p: _max_edge_radius(p),
        step=0.2,
    )
    edge_treatment: Literal["fillet", "chamfer"] = param(
        "fillet", description="fillet: rounded edge. chamfer: beveled edge", when=lambda p: p.edges.edge_radius > 0
    )


@dataclass
class HollowParams:
    """Hollows out the underside to save filament."""

    enabled: bool = param(
        False, description="Leave the underside open and hollow", when=lambda p: _has_room_for_hollow(p)
    )
    wall_thickness: float = param(
        2.0,
        description="Thickness of the side walls around the hollow",
        unit="mm",
        min=1.0,
        max=lambda p: _max_wall(p),
        step=0.2,
        when=lambda p: _is_hollow(p),
    )
    top_thickness: float = param(
        2.0,
        description="Thickness of the top above the hollow",
        unit="mm",
        min=1.0,
        max=lambda p: _max_top(p),
        step=0.2,
        when=lambda p: _is_hollow(p),
    )


@dataclass
class FingerNotchParams:
    """Scoop in the top for lifting the spacer out."""

    enabled: bool = param(False, description="Add the scoop", when=lambda p: _has_room_for_scoop(p))
    radius: float = param(
        12.0,
        description="A larger radius makes a wider, shallower scoop",
        unit="mm",
        min=_MIN_SCOOP_RADIUS,
        max=lambda p: _max_scoop_radius(p),
        step=0.5,
        when=lambda p: _has_scoop(p),
    )
    depth: float = param(
        2.5,
        description="How far the scoop cuts into the top; lower the radius to go deeper",
        unit="mm",
        min=_MIN_SCOOP_DEPTH,
        max=lambda p: _max_scoop_depth(p),
        step=0.1,
        when=lambda p: _has_scoop(p),
    )


@dataclass
class CutoutsParams:
    """Notches and holes for drawer locks, latches and bolts."""

    enabled: bool = param(False, description="Cut the notches and holes in the list")
    items: list[SpacerCutout] = param_list(
        lambda: [
            SpacerCutout(
                leg="x",
                align="end",
                offset=12.0,
                length=42.0,
                height=16.0,
                shape="rectangle",
                radius=2.0,
                entry_radius=2.0,
            )
        ],
        description="Notch, pocket, and pass-through cutout definitions",
        item_label="Cutout",
        when={"enabled": True},
    )


@dataclass
class SpacerParams:
    """Parameters for the spacer."""

    core: CoreParams = group(CoreParams)
    junction: JunctionParams = group(JunctionParams)
    edges: EdgeTreatmentParams = group(EdgeTreatmentParams, label="Edge Treatment")
    hollow: HollowParams = group(HollowParams)
    finger_notch: FingerNotchParams = group(FingerNotchParams)
    cutouts: CutoutsParams = group(CutoutsParams)


class _Layout(NamedTuple):
    """The legs that are built and where they meet, in plan."""

    lx: float
    wx: float
    ly: float
    wy: float
    x0: float  # where Leg Y starts along Leg X
    y0: float  # where Leg X starts along Leg Y

    @property
    def is_junction(self) -> bool:
        return self.lx > 0 and self.ly > 0

    @property
    def arms(self) -> tuple[float, float, float, float]:
        """How far the legs stick out of the crossing: left, right, front and back."""
        right, back = self.lx - self.x0 - self.wy, self.ly - self.y0 - self.wx
        return self.x0, round(right, 6), self.y0, round(back, 6)

    @property
    def shortest_arm(self) -> float:
        return min(arm for arm in self.arms if arm > 0)

    @property
    def is_corner(self) -> bool:
        """Whether this is an L, the only shape with an outside corner where the legs meet."""
        return self.is_junction and sum(arm > 0 for arm in self.arms) == 2

    @property
    def rects(self) -> list[tuple[float, float, float, float]]:
        """Each leg that is built, as x, y and its size along both."""
        legs = [(0.0, self.y0, self.lx, self.wx), (self.x0, 0.0, self.wy, self.ly)]
        return [leg for leg in legs if min(leg[2:]) > 0]

    def inset(self, amount: float) -> "_Layout":
        """The same shape with every side moved in, measured from its own corner."""
        return self._replace(**{side: getattr(self, side) - 2.0 * amount for side in ("lx", "wx", "ly", "wy")})


class _Radii(NamedTuple):
    """The vertical corners of a spacer with two legs; a straight one has only `end`."""

    outer: float
    inner: float
    end: float


def _layout(p: SpacerParams) -> _Layout:
    core, junction = p.core, p.junction
    lx, ly = _legs(core)
    if lx <= 0 or ly <= 0:
        # The width of a leg that is left out does not count.
        return _Layout(lx, core.leg_x_width if lx > 0 else 0.0, ly, core.leg_y_width if ly > 0 else 0.0, 0.0, 0.0)
    x0 = _leg_position(core, junction.leg_y_align, junction.leg_y_offset, "leg_y")
    y0 = _leg_position(core, junction.leg_x_align, junction.leg_x_offset, "leg_x")
    return _Layout(lx, core.leg_x_width, ly, core.leg_y_width, x0, y0)


def _can_mirror(p: SpacerParams) -> bool:
    """A plain straight spacer is the same mirrored."""
    return _is_junction(p.core) or p.cutouts.enabled


# The most each size can be. The sliders stop here and `create` clamps to it, so the two always agree.


def _leg_width(at: _Layout) -> float:
    """The narrowest side of the legs; a short straight spacer can be narrower along its length."""
    if at.is_junction:
        return min(at.wx, at.wy)
    return min((min(dx, dy) for _, _, dx, dy in at.rects), default=0.0)


def _max_straight_radius(at: _Layout) -> float:
    return max(0.0, _floor_step(min(20.0, _leg_width(at) / 2.0 - _FLAT), 0.5))


def _max_outer_radius(p: SpacerParams) -> float:
    """The largest outside corner that does not cut the L too thin at its inside corner."""
    at = _layout(p)
    if not at.is_corner:
        return 20.0
    neck = max(_MIN_NECK, 0.6 * _leg_width(at))
    a, b = at.wx - neck, at.wy - neck
    return _floor_step(min(20.0, min(at.lx, at.ly) / 2.0, neck + a + b + math.sqrt(2.0 * a * b)), 0.5)


def _max_inner_radius(p: SpacerParams) -> float:
    """Half of the shortest arm, which leaves room for the rounding at its end."""
    at = _layout(p)
    return _floor_step(min(20.0, at.shortest_arm / 2.0), 0.5) if at.is_junction else 20.0


def _uses_corner_radius(p: SpacerParams) -> bool:
    """On a spacer with two legs, only the corners left on Auto follow it."""
    at = _layout(p)
    return (
        not at.is_junction
        or p.edges.inner_corner_radius is None
        or (at.is_corner and p.edges.outer_corner_radius is None)
    )


def _max_corner_radius(p: SpacerParams) -> float:
    at = _layout(p)
    if not at.is_junction:
        return _max_straight_radius(at)
    limits = [_max_inner_radius(p)] if p.edges.inner_corner_radius is None else []
    if at.is_corner and p.edges.outer_corner_radius is None:
        limits.append(_max_outer_radius(p))
    return max(limits, default=20.0)


def _inner_radius(p: SpacerParams) -> float:
    radius = p.edges.inner_corner_radius
    return min(p.edges.corner_radius if radius is None else radius, _max_inner_radius(p))


def _max_end_radius(p: SpacerParams) -> float:
    at = _layout(p)
    if not at.is_junction:
        return 10.0
    room = min(_leg_width(at) / 2.0, at.shortest_arm - _inner_radius(p)) - _FLAT
    return max(0.0, _floor_step(min(10.0, room), 0.5))


def _radii(p: SpacerParams) -> _Radii:
    at, edges = _layout(p), p.edges
    if not at.is_junction:
        return _Radii(0.0, 0.0, min(edges.corner_radius, _max_straight_radius(at)))
    outer = edges.corner_radius if edges.outer_corner_radius is None else edges.outer_corner_radius
    return _Radii(
        outer=min(outer, _max_outer_radius(p)) if at.is_corner else 0.0,
        inner=_inner_radius(p),
        end=min(edges.end_corner_radius, _max_end_radius(p)),
    )


def _distance_to_outside(p: SpacerParams, x: float, y: float) -> float:
    """How far a point near the corner of an L, measured from it, is from the outside of the spacer."""
    radius = _radii(p).outer
    if max(x, y) >= radius:
        return min(x, y)
    return radius - math.hypot(radius - x, radius - y)


def _narrowest(p: SpacerParams) -> float:
    """The narrowest the spacer gets, which can be across the corner of an L."""
    at = _layout(p)
    return min(_leg_width(at), _distance_to_outside(p, at.wy, at.wx)) if at.is_corner else _leg_width(at)


def _has_room_for_hollow(p: SpacerParams) -> bool:
    return _narrowest(p) >= _MIN_NECK - 1e-6


def _is_hollow(p: SpacerParams) -> bool:
    return p.hollow.enabled and _has_room_for_hollow(p)


def _max_wall(p: SpacerParams) -> float:
    return max(1.0, _floor_step(min(8.0, _narrowest(p) / 2.0 - 0.5), 0.2))


def _max_top(p: SpacerParams) -> float:
    return min(8.0, p.core.height - 1.0)


def _wall(p: SpacerParams) -> float:
    return min(p.hollow.wall_thickness, _max_wall(p))


def _max_edge_radius(p: SpacerParams) -> float:
    at = _layout(p)
    limits = [8.0, p.core.height * 0.8, _leg_width(at) * 0.45]
    if at.is_corner:
        limits.append(_narrowest(p) * 0.4)  # A sharp inside corner takes up more of the neck.
    if at.is_junction:
        limits.append(at.shortest_arm - _inner_radius(p) - _FLAT)
    # A bevel stays smaller than the rounded corners it goes around, and so does rounding at the ends of the legs.
    radii = _radii(p)
    if p.edges.edge_treatment == "chamfer":
        limits += [radius - _FLAT for radius in (radii.outer, radii.end) if radius > 0]
    elif at.is_junction and radii.end > 0:
        limits.append(radii.end - _FLAT)
    if _is_hollow(p):
        limits.append(_wall(p) * 0.8)
    return _floor_step(min(limits), 0.2)


def _scoop_room(p: SpacerParams) -> float:
    """The distance from the middle of the scoop to the nearest side."""
    at = _layout(p)
    room = _leg_width(at) / 2.0
    return min(room, _distance_to_outside(p, at.wy / 2.0, at.wx / 2.0)) if at.is_corner else room


def _max_scoop_radius(p: SpacerParams) -> float:
    """The widest scoop that stays between the sides at its smallest depth."""
    room, depth = _scoop_room(p), _MIN_SCOOP_DEPTH
    return _floor_step(min(30.0, (room**2 + depth**2) / (2.0 * depth)), 0.5)


def _has_room_for_scoop(p: SpacerParams) -> bool:
    return _max_scoop_radius(p) >= _MIN_SCOOP_RADIUS


def _has_scoop(p: SpacerParams) -> bool:
    return p.finger_notch.enabled and _has_room_for_scoop(p)


def _scoop_radius(p: SpacerParams) -> float:
    return min(p.finger_notch.radius, _max_scoop_radius(p))


def _max_scoop_depth(p: SpacerParams) -> float:
    """The deepest scoop of this radius that stays between the sides."""
    room, radius = _scoop_room(p), _scoop_radius(p)
    depth = radius - math.sqrt(max(0.0, radius**2 - room**2))
    return _floor_step(min(10.0, p.core.height / 2.0, depth), 0.1)


class _CutBox(NamedTuple):
    """What a cutout takes out of its leg: from `u0` to `u1` along it, `d0` to `d1` across it and `z0` to `z1` up."""

    leg: str
    u0: float
    u1: float
    d0: float
    d1: float
    z0: float
    z1: float


def _cut_box(cutout: SpacerCutout, at: _Layout, h: float) -> _CutBox:
    """Where a cutout goes, by its length, height and depth."""
    leg = cutout.leg.strip().lower()
    if leg not in ("x", "y"):
        raise ValueError(f"Invalid cutout leg '{cutout.leg}'. Expected 'x' or 'y'.")
    # A straight spacer has one leg, so every cutout goes on it.
    if at.lx <= 0:
        leg = "y"
    elif at.ly <= 0:
        leg = "x"
    leg_len, leg_w, leg_base = (at.lx, at.wx, at.y0) if leg == "x" else (at.ly, at.wy, at.x0)

    if cutout.length <= 0:
        raise ValueError(f"Cutout length must be positive: got {cutout.length}")
    if cutout.height <= 0:
        raise ValueError(f"Cutout height must be positive: got {cutout.height}")

    # Resolve horizontal position along leg from align + offset
    h_align = cutout.align.strip().lower()
    if h_align == "start":
        u0 = cutout.offset
    elif h_align == "center":
        u0 = (leg_len - cutout.length) / 2.0 + cutout.offset
    elif h_align == "end":
        u0 = leg_len - cutout.offset - cutout.length
    else:
        raise ValueError(f"Invalid cutout align '{cutout.align}'. Expected 'start', 'center', or 'end'.")

    # Resolve vertical bounds from v_align + v_offset
    v_align = cutout.v_align.strip().lower()
    if v_align == "top":
        z_bot = h - cutout.v_offset - cutout.height
    elif v_align == "bottom":
        z_bot = cutout.v_offset
    elif v_align == "center":
        z_bot = h / 2.0 + cutout.v_offset - cutout.height / 2.0
    else:
        raise ValueError(f"Invalid cutout v_align '{cutout.v_align}'. Expected 'top', 'center', or 'bottom'.")

    side = cutout.side.strip().lower()
    if side not in ("outer", "inner"):
        raise ValueError(f"Invalid cutout side '{cutout.side}'. Expected 'outer' or 'inner'.")

    # Extrusion range across spacer thickness (overshoot by 1mm to avoid coplanar faces)
    overshoot = 1.0
    d_start = leg_base - overshoot
    d_end = leg_base + leg_w + overshoot
    if cutout.depth is not None and cutout.depth < leg_w:
        if cutout.depth <= 0:
            raise ValueError(f"Cutout depth must be positive or None: got {cutout.depth}")
        if side == "outer":
            d_end = leg_base + cutout.depth
        else:
            d_start = leg_base + leg_w - cutout.depth
    return _CutBox(leg, u0, u0 + cutout.length, d_start, d_end, z_bot, z_bot + cutout.height)


def _cut_reach(cutout: SpacerCutout, at: _Layout, h: float) -> _CutBox:
    """The box around what a cutout removes, for working out what it leaves in one piece."""
    box = _cut_box(cutout, at, h)
    u0, u1, z0, z1 = box.u0, box.u1, box.z0, box.z1
    if cutout.shape == "circle" and cutout.radius > 0:
        # A circle with a radius of its own can be larger than its length and height.
        r, u_mid, z_mid = cutout.radius, (u0 + u1) / 2.0, (z0 + z1) / 2.0
        u0, u1 = u_mid - r, u_mid + r
        if (z0 <= 0) == (z1 >= h):  # A closed hole keeps its middle; a notch keeps its closed end.
            z0, z1 = z_mid - r, z_mid + r
    if cutout.shape != "rectangle" or cutout.radius > 0:
        # Past the end of the leg, a rounded or sloped cutout can leave a loose corner behind.
        sliver = 1e-3
        u0 = max(u0, sliver)
        u1 = min(u1, (at.lx if box.leg == "x" else at.ly) - sliver)
    return box._replace(u0=u0, u1=u1, z0=z0, z1=z1)


def _stays_whole(p: SpacerParams, h: float) -> bool:
    """Whether the cutouts leave a spacer this tall in one piece.

    Seen from above, the edges of the legs and cutouts divide the spacer into cells. A cell holds when enough solid
    is left somewhere up its height, and the cells that hold must all touch.
    """
    at = _layout(p)
    cuts = []
    for box in (_cut_reach(cutout, at, h) for cutout in p.cutouts.items):
        plan = (box.u0, box.d0, box.u1, box.d1) if box.leg == "x" else (box.d0, box.u0, box.d1, box.u1)
        cuts.append((*plan, box.z0, box.z1))
    legs = [(x, y, x + dx, y + dy) for x, y, dx, dy in at.rects]
    xs = sorted({x for rect in (*legs, *cuts) for x in (rect[0], rect[2])})
    ys = sorted({y for rect in (*legs, *cuts) for y in (rect[1], rect[3])})

    def holds(i: int, j: int) -> bool:
        x, y = (xs[i] + xs[i + 1]) / 2.0, (ys[j] + ys[j + 1]) / 2.0
        if not any(x0 < x < x1 and y0 < y < y1 for x0, y0, x1, y1 in legs):
            return False
        solid_from = 0.0
        for z0, z1 in sorted((z0, z1) for x0, y0, x1, y1, z0, z1 in cuts if x0 < x < x1 and y0 < y < y1):
            if min(z0, h) - solid_from >= _MIN_BRIDGE:
                return True
            solid_from = max(solid_from, z1)
        return h - solid_from >= _MIN_BRIDGE

    left = {(i, j) for i in range(len(xs) - 1) for j in range(len(ys) - 1) if holds(i, j)}
    if not left:
        return False
    reached = [left.pop()]
    while reached:
        i, j = reached.pop()
        for cell in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)):
            if cell in left:
                left.remove(cell)
                reached.append(cell)
    return not left


def _min_height(p: SpacerParams) -> float:
    """The lowest spacer that its cutouts leave in one piece."""
    if not p.cutouts.enabled or not p.cutouts.items:
        return _MIN_HEIGHT
    return furthest(lambda h: _stays_whole(p, h), _MAX_HEIGHT, _MIN_HEIGHT, _MAX_HEIGHT, 1.0, upper=False)


def _apply_cutout(cutout: SpacerCutout, at: _Layout, h: float) -> None:
    """Subtract a single SpacerCutout inside an active BuildPart context."""
    shape = cutout.shape.strip().lower()
    if shape not in ("rectangle", "rect", "square", "circle", "round", "arc", "chamfer", "trapezoid", "ramp"):
        raise ValueError(f"Invalid cutout shape '{cutout.shape}'. Expected 'rectangle', 'circle', or 'chamfer'.")

    leg, u0, u1, d_start, d_end, z_bot, z_top = _cut_box(cutout, at, h)
    u_mid = (u0 + u1) / 2.0
    open_top = z_top >= h - 1e-3
    open_bottom = z_bot <= 1e-3
    extrude_amount = d_end - d_start

    # Construct side-elevation sketch plane where:
    #   sketch X (u) = distance along the leg
    #   sketch Y (v) = vertical Z height
    #   sketch +Z    = extrusion direction across spacer thickness
    if leg == "x":
        sketch_plane = Plane(origin=(0.0, d_end, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    else:
        sketch_plane = Plane(origin=(d_start, 0.0, 0.0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))

    z_pad = max(2.0, cutout.radius + 1.0, cutout.entry_radius + 1.0)
    mouth_u0: float | None = None
    mouth_u1: float | None = None
    avail_entry_h = 0.0

    with BuildSketch(sketch_plane) as sk_cut:
        if shape in ("rectangle", "rect", "square"):
            if open_top and open_bottom:
                rect_h = h + 2.0 * z_pad
                v_center = h / 2.0
                eff_r = 0.0
            elif open_top:
                eff_r = (
                    max(0.0, min(cutout.radius, cutout.length / 2.0 - 0.05, (h - z_bot) - 0.05))
                    if cutout.radius > 0
                    else 0.0
                )
                rect_h = (h - z_bot) + z_pad
                v_center = z_bot + rect_h / 2.0
                mouth_u0, mouth_u1 = u0, u1
                avail_entry_h = max(0.0, (h - z_bot) - eff_r - 0.05)
            elif open_bottom:
                eff_r = (
                    max(0.0, min(cutout.radius, cutout.length / 2.0 - 0.05, z_top - 0.05)) if cutout.radius > 0 else 0.0
                )
                rect_h = z_top + z_pad
                v_center = z_top - rect_h / 2.0
                mouth_u0, mouth_u1 = u0, u1
                avail_entry_h = max(0.0, z_top - eff_r - 0.05)
            else:
                # Closed interior window/slot
                eff_r = (
                    max(0.0, min(cutout.radius, cutout.length / 2.0 - 0.05, cutout.height / 2.0 - 0.05))
                    if cutout.radius > 0
                    else 0.0
                )
                rect_h = cutout.height
                v_center = (z_bot + z_top) / 2.0

            with Locations((u_mid, v_center)):
                if eff_r > 0.05:
                    RectangleRounded(cutout.length, rect_h, radius=eff_r)
                else:
                    Rectangle(cutout.length, rect_h)

        elif shape in ("circle", "round", "arc"):
            if open_top and not open_bottom:
                r = cutout.radius if cutout.radius > 0 else cutout.length / 2.0
                eff_h = h - z_bot
                v_c = z_bot + r
                with Locations((u_mid, v_c)):
                    Circle(radius=r)
                if eff_h > r:
                    slot_top = h + z_pad
                    slot_h = slot_top - v_c
                    with Locations((u_mid, v_c + slot_h / 2.0)):
                        Rectangle(2.0 * r, slot_h)
                    mouth_u0, mouth_u1 = u_mid - r, u_mid + r
                    avail_entry_h = max(0.0, eff_h - r - 0.05)
            elif open_bottom and not open_top:
                r = cutout.radius if cutout.radius > 0 else cutout.length / 2.0
                eff_h = z_top
                v_c = z_top - r
                with Locations((u_mid, v_c)):
                    Circle(radius=r)
                if eff_h > r:
                    slot_bot = -z_pad
                    slot_h = v_c - slot_bot
                    with Locations((u_mid, slot_bot + slot_h / 2.0)):
                        Rectangle(2.0 * r, slot_h)
                    mouth_u0, mouth_u1 = u_mid - r, u_mid + r
                    avail_entry_h = max(0.0, eff_h - r - 0.05)
            else:
                # Closed interior circular hole (or full-height)
                r = cutout.radius if cutout.radius > 0 else min(cutout.length, cutout.height) / 2.0
                with Locations((u_mid, (z_bot + z_top) / 2.0)):
                    Circle(radius=r)

        else:  # chamfer / trapezoid / ramp
            raw_c = cutout.radius if cutout.radius > 0 else cutout.height
            if open_top and not open_bottom:
                eff_h = h - z_bot
                c = max(0.0, min(raw_c, cutout.length / 2.0 - 0.05))
                pts = [(u0, h + 2.0), (u1, h + 2.0), (u1, h), (u1 - c, z_bot), (u0 + c, z_bot), (u0, h)]
            elif open_bottom and not open_top:
                c = max(0.0, min(raw_c, cutout.length / 2.0 - 0.05))
                pts = [(u0, -2.0), (u1, -2.0), (u1, 0.0), (u1 - c, z_top), (u0 + c, z_top), (u0, 0.0)]
            else:
                # Closed interior chamfered octagon/window
                c = max(0.0, min(raw_c, cutout.length / 2.0 - 0.05, cutout.height / 2.0 - 0.05))
                pts = [
                    (u0 + c, z_bot),
                    (u1 - c, z_bot),
                    (u1, z_bot + c),
                    (u1, z_top - c),
                    (u1 - c, z_top),
                    (u0 + c, z_top),
                    (u0, z_top - c),
                    (u0, z_bot + c),
                ]
            Polygon(*pts, align=None)

        # Optional mouth/entry rounding or chamfer where an edge cutout meets top or bottom border
        if cutout.entry_radius > 0.05 and mouth_u0 is not None and mouth_u1 is not None and avail_entry_h > 0.05:
            r_e = min(cutout.entry_radius, avail_entry_h)
            is_entry_chamfer = cutout.entry_treatment.strip().lower() == "chamfer"
            if open_top and not open_bottom:
                if is_entry_chamfer:
                    Polygon(
                        (mouth_u0 - r_e, h + z_pad),
                        (mouth_u0, h + z_pad),
                        (mouth_u0, h - r_e),
                        (mouth_u0 - r_e, h),
                        align=None,
                    )
                    Polygon(
                        (mouth_u1, h + z_pad),
                        (mouth_u1 + r_e, h + z_pad),
                        (mouth_u1 + r_e, h),
                        (mouth_u1, h - r_e),
                        align=None,
                    )
                else:
                    flare_h = r_e + z_pad
                    flare_v = h - r_e + flare_h / 2.0
                    with Locations((mouth_u0 - r_e / 2.0, flare_v), (mouth_u1 + r_e / 2.0, flare_v)):
                        Rectangle(r_e, flare_h)
                    with Locations((mouth_u0 - r_e, h - r_e), (mouth_u1 + r_e, h - r_e)):
                        Circle(radius=r_e, mode=Mode.SUBTRACT)
            elif open_bottom and not open_top:
                if is_entry_chamfer:
                    Polygon(
                        (mouth_u0 - r_e, -z_pad), (mouth_u0, -z_pad), (mouth_u0, r_e), (mouth_u0 - r_e, 0.0), align=None
                    )
                    Polygon(
                        (mouth_u1, -z_pad), (mouth_u1 + r_e, -z_pad), (mouth_u1 + r_e, 0.0), (mouth_u1, r_e), align=None
                    )
                else:
                    flare_h = r_e + z_pad
                    flare_v = r_e - flare_h / 2.0
                    with Locations((mouth_u0 - r_e / 2.0, flare_v), (mouth_u1 + r_e / 2.0, flare_v)):
                        Rectangle(r_e, flare_h)
                    with Locations((mouth_u0 - r_e, r_e), (mouth_u1 + r_e, r_e)):
                        Circle(radius=r_e, mode=Mode.SUBTRACT)

    extrude(sk_cut.sketch, amount=extrude_amount, mode=Mode.SUBTRACT)


def _profile(at: _Layout, radii: _Radii) -> Sketch:
    """The outline of the spacer from above, with its corners rounded."""
    with BuildSketch() as sk:
        for x, y, dx, dy in at.rects:
            with Locations((x, y)):
                Rectangle(dx, dy, align=(Align.MIN, Align.MIN))
        outer, inner = [], []
        if at.is_junction:
            left, right, front, back = at.arms
            for x, arm_x in ((at.x0, left), (at.x0 + at.wy, right)):
                for y, arm_y in ((at.y0, front), (at.y0 + at.wx, back)):
                    if arm_x > 0 and arm_y > 0:
                        inner.append((x, y))
                    elif arm_x <= 0 and arm_y <= 0:
                        outer.append((x, y))
        ends = [
            (v.X, v.Y)
            for v in sk.vertices()
            if all(math.dist((v.X, v.Y), corner) > 1e-3 for corner in (*outer, *inner))
        ]
        for corners, radius in ((outer, radii.outer), (inner, radii.inner), (ends, radii.end)):
            if corners and radius > 0:
                fillet(
                    [v for v in sk.vertices() if any(math.dist((v.X, v.Y), corner) < 1e-3 for corner in corners)],
                    radius=radius,
                )
    return sk.sketch


def _hollow_radii(at: _Layout, radii: _Radii, wall: float) -> _Radii:
    """The corners of the hollow, which keep the wall even around the corners of the spacer."""
    end = max(0.0, radii.end - wall)
    inner = min(radii.inner + wall, at.shortest_arm - end - _FLAT) if at.is_junction else 0.0
    return _Radii(max(0.0, radii.outer - wall), inner, end)


def create(params: SpacerParams) -> Part:
    """Build the spacer: straight with one leg, or an L, T or cross with two."""
    core = params.core
    junc = params.junction
    at = _layout(params)
    h = core.height

    if at.lx <= 0 and at.ly <= 0:
        raise ValueError("At least one of leg_x_length or leg_y_length must be strictly greater than 0.")
    if h <= 0:
        raise ValueError(f"Height must be positive: got height={h}")
    if at.lx > 0 and at.wx <= 0:
        raise ValueError(f"leg_x_width must be positive: got {at.wx}")
    if at.ly > 0 and at.wy <= 0:
        raise ValueError(f"leg_y_width must be positive: got {at.wy}")

    radii = _radii(params)
    edge_radius = min(params.edges.edge_radius, _max_edge_radius(params))
    has_scoop = _has_scoop(params)
    scoop_radius = _scoop_radius(params)
    scoop_depth = min(params.finger_notch.depth, _max_scoop_depth(params))
    scoop_x, scoop_y = at.x0 + (at.wy or at.lx) / 2.0, at.y0 + (at.wx or at.ly) / 2.0
    scoop_at = Location((scoop_x, scoop_y, h + scoop_radius - scoop_depth))

    # Hollow underside pocket (if enabled)
    pocket = None
    if _is_hollow(params):
        wall = _wall(params)
        top = min(params.hollow.top_thickness, _max_top(params))
        inside = _profile(at.inset(wall), _hollow_radii(at, radii, wall))
        pocket = Pos(wall, wall) * extrude(inside, amount=h - top)
        if has_scoop:
            # The top keeps its thickness under the scoop, which can fill a small pocket.
            pocket -= scoop_at * Sphere(radius=scoop_radius + top)

    with BuildPart() as builder:
        extrude(_profile(at, radii), amount=h)

        # Top perimeter edge treatment (fillet or chamfer)
        if edge_radius > 0:
            top_edges = builder.faces().sort_by(Axis.Z)[-1].outer_wire().edges()
            if params.edges.edge_treatment == "chamfer":
                chamfer(top_edges, length=edge_radius)
            else:
                fillet(top_edges, radius=edge_radius)

        if pocket:
            insert(pocket, mode=Mode.SUBTRACT)

        # Finger-lift scoop (if enabled)
        if has_scoop:
            with Locations(scoop_at):
                Sphere(radius=scoop_radius, mode=Mode.SUBTRACT)

        # Notches & cutouts (if enabled)
        if params.cutouts.enabled:
            for cutout in params.cutouts.items:
                _apply_cutout(cutout, at, h)

    assert builder.part is not None, "Failed to generate spacer solid"
    part = builder.part
    if (pieces := len(part.solids())) != 1:
        problem = f"cut the spacer into {pieces} pieces" if pieces else "leave nothing of the spacer"
        raise ValueError(f"The cutouts {problem}. Make one smaller or less deep, move it, or raise the height.")

    # Optional mirroring (e.g. invert L-shape for opposite drawer corner)
    if junc.mirror_x:
        part = part.mirror(Plane.YZ)
    if junc.mirror_y:
        part = part.mirror(Plane.XZ)
    if junc.mirror_x or junc.mirror_y:
        bb = part.bounding_box()
        part = part.translate((-bb.min.X, -bb.min.Y, -bb.min.Z))

    return part


def export_filename(params: SpacerParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    at, h = _layout(params), params.core.height
    if at.is_junction:
        dim_str = f"{int(at.lx)}x{int(at.ly)}x{int(h)}mm"
        variant = {2: "corner", 3: "t_shape", 4: "cross"}[sum(arm > 0 for arm in at.arms)]
    else:
        dim_str = f"{int(at.lx or at.ly)}x{int(at.wx or at.wy)}x{int(h)}mm"
        variant = "straight"

    if _can_mirror(params) and (params.junction.mirror_x or params.junction.mirror_y):
        variant += "_mirrored"

    return f"spacer_{dim_str}_{variant}"


if __name__ == "__main__":
    from slidercad import main

    main()
