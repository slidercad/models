"""Snap-on clip that keeps parts from sliding along a rod or shaft.

It goes on from the side, so nothing has to come off the shaft first.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, replace

from build123d import *
from slidercad import group, param, register_libraries

register_libraries(__file__)

from helpers.limits import fitting_range
from helpers.tslot import _floor_step

MODEL_NAME: str = "C-Clip"

# Thinner than this the ring is two perimeters or less and snaps.
_MIN_WALL = 0.8
# Rounding smaller than this does not show in a print, and OpenCASCADE cannot chamfer around it.
_MIN_FILLET = 0.1
# Bore left between two rounded corners, in radians.
_BORE_GAP = math.radians(0.5)
# The sharpest edge a curved jaw may leave at the shaft, in radians; past this the curve turns back into the bore.
_MIN_JAW_EDGE = math.radians(15.0)


def _fits(params: "CClipParams") -> bool:
    """True if the clip can be built."""
    try:
        _solve(params)
    except ValueError:
        return False
    return True


def _range(path: str, low: float, high: float, step: float) -> dict:
    """The ``min`` and ``max`` of a slider that stops where the clip can no longer be built."""
    group_name, name = path.split(".")

    def auto(params: "CClipParams") -> float:
        core, notch = _resolve_auto(params)
        if name == "spine_wall":
            return (core.outside_diameter - core.inside_diameter - core.fit_clearance) / 2.0
        return getattr(core if group_name == "core" else notch, name)

    ends = fitting_range(_fits, path, low, high, step, auto=auto)
    # An Auto size is rarely on a step, and it is the end when no step beyond it fits.
    return {
        "min": lambda params: -_floor_step(-ends["min"](params), step),
        "max": lambda params: _floor_step(ends["max"](params), step),
    }


def _cap(most: Callable[["CClipParams"], float], high: float, step: float) -> Callable[["CClipParams"], float]:
    """The ``max`` of a slider that stops at the ``most`` that is built, or at 0 for a clip that cannot be built."""

    def limit(params: "CClipParams") -> float:
        try:
            return min(high, _floor_step(most(params), step))
        except ValueError:
            return 0.0

    return limit


def _min_spine_wall(params: "CClipParams") -> float:
    """The spine wall that the plain ring already leaves behind the cutout; less than that changes nothing."""
    core, notch = _resolve_auto(params)
    wall = (core.outside_diameter - core.inside_diameter - core.fit_clearance) / 2.0
    fitting = _SPINE_WALL_RANGE["min"](params)
    return min(max(fitting, _floor_step(wall - notch.depth, 0.5)), _SPINE_WALL_RANGE["max"](params))


_SPINE_WALL_RANGE = _range("removal_notch.spine_wall", 1.5, 30.0, 0.5)


@dataclass
class CoreParams:
    """Size of the clip and the shaft it fits."""

    thickness: float = param(
        12.0, description="How much of the shaft's length the clip covers", unit="mm", min=2.0, max=100.0, step=0.1
    )
    inside_diameter: float = param(
        44.0,
        description="Measure the diameter of the shaft",
        unit="mm",
        step=0.1,
        **_range("core.inside_diameter", 6.0, 200.0, 0.1),
    )
    outside_diameter: float | None = param(
        None,
        description="A larger clip is stiffer and holds back wider parts (Auto = sized from the shaft)",
        unit="mm",
        step=0.1,
        **_range("core.outside_diameter", 12.0, 280.0, 0.1),
    )
    fit_clearance: float = param(
        0.2,
        description="Added to the shaft diameter; lower it for a tighter grip",
        unit="mm",
        step=0.01,
        **_range("core.fit_clearance", -0.5, 1.0, 0.01),
    )


@dataclass
class JawParams:
    """The opening that snaps over the shaft."""

    opening_angle: float = param(
        120.0,
        description="A wider opening snaps on more easily but holds less firmly",
        unit="°",
        step=1.0,
        **_range("jaw.opening_angle", 20.0, 165.0, 1.0),
    )
    jaw_flare_angle: float = param(
        8.0,
        description="Angle of the jaw faces; 0 makes them parallel and higher values open them outward",
        unit="°",
        step=1.0,
        **_range("jaw.jaw_flare_angle", -20.0, 45.0, 1.0),
    )
    jaw_curve_depth: float = param(
        1.2,
        description="How deeply each jaw face curves in (0 = straight)",
        unit="mm",
        min=0.0,
        max=_cap(lambda p: _solve(p, most_curve=True).jaw["sag"], 6.0, 0.1),
        step=0.1,
    )
    inner_tip_fillet: float = param(
        4.0,
        description="Rounds the edge where each jaw meets the shaft (0 = sharp)",
        unit="mm",
        min=0.0,
        # Rounded up to the step, so the last one gives the largest rounding there is room for.
        max=_cap(lambda p: -_floor_step(-_max_inner_fillet(_solve(p)), 0.2), 10.0, 0.2),
        step=0.2,
    )
    outer_tip_fillet: float = param(
        2.4,
        description="Rounds the outside corner of each jaw (0 = sharp)",
        unit="mm",
        min=0.0,
        max=_cap(lambda p: _solve(p, most_outer_fillet=True).jaw["r_tip"], 10.0, 0.2),
        step=0.2,
    )


@dataclass
class RemovalNotchParams:
    """Cutout beside the shaft for a finger or tool, to pull the clip off."""

    enabled: bool = param(True, description="Add the cutout")
    width: float | None = param(
        None,
        description="How wide the cutout is along the shaft's edge (Auto = sized from the shaft)",
        unit="mm",
        step=1.0,
        **_range("removal_notch.width", 4.0, 60.0, 1.0),
    )
    depth: float | None = param(
        None,
        description="How far the cutout reaches out from the shaft (Auto = sized from the ring)",
        unit="mm",
        step=0.5,
        **_range("removal_notch.depth", 0.5, 35.0, 0.5),
    )
    angle: float = param(
        180.0,
        description="Where the cutout sits around the clip; 180 is opposite the opening",
        unit="°",
        step=5.0,
        **_range("removal_notch.angle", 0.0, 360.0, 5.0),
    )
    fillet: float = param(
        0.6,
        description="Rounds the edges where the cutout meets the shaft (0 = sharp)",
        unit="mm",
        min=0.0,
        max=_cap(lambda p: _max_notch_fillet(_solve(p), p), 5.0, 0.1),
        step=0.1,
    )
    reinforce_outer: bool = param(
        False,
        label="Reinforce Outer Wall",
        description="Bulge the outside of the clip behind the cutout, so a deep cutout does not weaken it",
    )
    spine_wall: float | None = param(
        None,
        label="Spine Wall",
        description="Thickness left behind the cutout (Auto = same as the ring)",
        unit="mm",
        step=0.5,
        when={"reinforce_outer": True},
        min=_min_spine_wall,
        max=_SPINE_WALL_RANGE["max"],
    )


@dataclass
class EdgeChamferParams:
    """Bevel on the top and bottom edges."""

    enabled: bool = param(True, description="Bevel the edges to avoid elephant's foot and sharp corners")
    size: float = param(
        0.3,
        description="How much is taken off each edge",
        unit="mm",
        min=0.0,
        max=_cap(lambda p: _max_chamfer(_solve(p), p), 3.0, 0.1),
        step=0.1,
    )


@dataclass
class CClipParams:
    """Parameters for the C-clip."""

    core: CoreParams = group(CoreParams)
    jaw: JawParams = group(JawParams)
    removal_notch: RemovalNotchParams = group(RemovalNotchParams)
    edge_chamfer: EdgeChamferParams = group(EdgeChamferParams)


def _shortest_angle_diff_deg(a: float, b: float) -> float:
    """Return absolute shortest angular distance in degrees in [0, 180]."""
    diff = (a - b) % 360.0
    if diff > 180.0:
        diff = 360.0 - diff
    return abs(diff)


def _solve_nose_and_jaw_arc(
    r_out: float,
    x_in: float,
    y_in: float,
    dx: float,
    dy: float,
    flare_rad: float,
    b_dot: float,
    h_jaw: float,
    wall_thickness: float,
    requested_outer_fillet: float,
    requested_jaw_curve: float,
) -> dict | None:
    """Solve G1-tangent outer nose circle and concave C-curve jaw arc geometry.

    Returns ``None`` when ``requested_outer_fillet <= 0`` (or cannot fit), in
    which case the caller falls back to a crisp outer jaw tip.
    """
    hi_r = min(requested_outer_fillet, (r_out - h_jaw) * 0.45, wall_thickness * 0.65)
    if hi_r < _MIN_FILLET:
        return None

    def _tip_center(r: float) -> tuple[float, float] | None:
        rad_sq = (r_out - r) ** 2 - (h_jaw + r) ** 2
        if rad_sq <= 0.0:
            return None
        u_tip = math.sqrt(rad_sq)
        if u_tip <= b_dot + max(0.5, r * 0.25):
            return None
        return (u_tip * dx - (h_jaw + r) * dy, u_tip * dy + (h_jaw + r) * dx)

    center = _tip_center(hi_r)
    if center is None:
        lo_r, cur_hi = 0.0, hi_r
        for _ in range(24):
            mid_r = 0.5 * (lo_r + cur_hi)
            if _tip_center(mid_r) is not None:
                lo_r = mid_r
            else:
                cur_hi = mid_r
        r_tip = lo_r
        center = _tip_center(r_tip)
        if center is None or r_tip < _MIN_FILLET:
            return None
    else:
        r_tip = hi_r

    cx, cy = center
    outer_tan_rad = math.atan2(cy, cx)
    px_tan = r_out * math.cos(outer_tan_rad)
    py_tan = r_out * math.sin(outer_tan_rad)
    base_phi = flare_rad - math.pi / 2.0
    steepest_rad = math.atan2(y_in, x_in) + math.pi / 2.0 - _MIN_JAW_EDGE

    def _eval_delta(delta: float) -> dict | None:
        phi = base_phi - delta
        nose_sweep = (outer_tan_rad - phi) % (2.0 * math.pi)
        if nose_sweep <= 1e-3 or nose_sweep >= math.radians(225.0):
            return None

        ux, uy = math.cos(phi), math.sin(phi)
        tx, ty = cx + r_tip * ux, cy + r_tip * uy
        vx, vy = x_in - tx, y_in - ty
        chord = math.hypot(vx, vy)
        if chord <= 0.5:
            return None

        mid_nose_rad = outer_tan_rad - 0.5 * nose_sweep
        nose_mid = (cx + r_tip * math.cos(mid_nose_rad), cy + r_tip * math.sin(mid_nose_rad))

        if delta <= 1e-5:
            return {
                "r_tip": r_tip,
                "outer_tan_rad": outer_tan_rad,
                "p_tan": (px_tan, py_tan),
                "nose_mid": nose_mid,
                "p_tan_jaw": (tx, ty),
                "jaw_mid": (0.5 * (tx + x_in), 0.5 * (ty + y_in)),
                "sag": 0.0,
                "chord": chord,
                "in_dir": (-vx / chord, -vy / chord),
            }

        denom = 2.0 * (vx * ux + vy * uy)
        if denom <= 1e-6:
            return None
        r_jaw = (vx * vx + vy * vy) / denom
        if r_jaw <= 0.5 * chord + 1e-5:
            return None

        sag = r_jaw - math.sqrt(max(0.0, r_jaw * r_jaw - 0.25 * chord * chord))
        cx_jaw = tx + r_jaw * ux
        cy_jaw = ty + r_jaw * uy
        a_start = math.atan2(ty - cy_jaw, tx - cx_jaw)
        a_end = math.atan2(y_in - cy_jaw, x_in - cx_jaw)
        jaw_sweep = (a_end - a_start) % (2.0 * math.pi)
        if jaw_sweep <= 1e-5 or jaw_sweep >= math.radians(150.0):
            return None

        in_dir = (math.sin(a_end), -math.cos(a_end))
        if math.atan2(in_dir[1], in_dir[0]) > steepest_rad:
            return None

        mid_jaw_rad = a_start + 0.5 * jaw_sweep
        jaw_mid = (cx_jaw + r_jaw * math.cos(mid_jaw_rad), cy_jaw + r_jaw * math.sin(mid_jaw_rad))
        if math.hypot(jaw_mid[0], jaw_mid[1]) >= r_out * 0.96:
            return None

        return {
            "r_tip": r_tip,
            "outer_tan_rad": outer_tan_rad,
            "p_tan": (px_tan, py_tan),
            "nose_mid": nose_mid,
            "p_tan_jaw": (tx, ty),
            "jaw_mid": jaw_mid,
            "sag": sag,
            "chord": chord,
            "in_dir": in_dir,
        }

    straight = _eval_delta(0.0)
    if straight is None:
        return None
    if requested_jaw_curve <= 1e-4:
        return straight

    target_sag = min(requested_jaw_curve, straight["chord"] * 0.22, wall_thickness * 0.45)
    if target_sag <= 1e-4:
        return straight

    lo_d, hi_d = 0.0, math.radians(70.0)
    best = straight
    for _ in range(30):
        mid_d = 0.5 * (lo_d + hi_d)
        cand = _eval_delta(mid_d)
        if cand is None or cand["sag"] > min(target_sag, cand["chord"] * 0.25, wall_thickness * 0.45):
            hi_d = mid_d
        else:
            best = cand
            lo_d = mid_d

    return best


def _solve_sharp_jaw(
    r_out: float,
    x_in: float,
    y_in: float,
    x_out: float,
    y_out: float,
    flare_rad: float,
    wall_thickness: float,
    requested_jaw_curve: float,
) -> dict:
    """The jaw face up to a crisp outer tip, in the same terms as ``_solve_nose_and_jaw_arc``."""
    nx, ny = -math.sin(flare_rad), math.cos(flare_rad)
    chord = math.hypot(x_out - x_in, y_out - y_in)
    x_mid, y_mid = 0.5 * (x_in + x_out), 0.5 * (y_in + y_out)
    # As deep as the middle of the face can go and stay inside the outer edge.
    m_dot = x_mid * nx + y_mid * ny
    inside = m_dot * m_dot + (r_out * 0.96) ** 2 - x_mid * x_mid - y_mid * y_mid
    deepest = math.sqrt(inside) - m_dot if inside > 0.0 else 0.0
    most_turn = math.atan2(y_in, x_in) + math.pi / 2.0 - _MIN_JAW_EDGE - flare_rad
    not_into_bore = 0.5 * chord * math.tan(most_turn / 2.0)
    sag = max(0.0, min(requested_jaw_curve, chord * 0.22, wall_thickness * 0.45, deepest, not_into_bore))
    in_rad = flare_rad + 2.0 * math.atan2(2.0 * sag, chord)
    return {
        "r_tip": 0.0,
        "p_tan_jaw": (x_out, y_out),
        "jaw_mid": (x_mid + sag * nx, y_mid + sag * ny),
        "sag": sag,
        "chord": chord,
        "in_dir": (math.cos(in_rad), math.sin(in_rad)),
    }


@dataclass(frozen=True)
class _ShallowNotch:
    """A cutout too wide for its depth to be an ellipse, in notch-local coordinates.

    A wide, shallow ellipse reaches further out beside its middle than at it, far enough to cut a thin ring in two.
    This one runs in an arc around the shaft instead, with straight sides and rounded corners.
    """

    reach: float
    side_rad: float
    corner_radius: float

    @property
    def corner(self) -> tuple[float, float]:
        """The center of the rounded corner on the +Y side."""
        from_center = self.reach - self.corner_radius
        at = self.side_rad - math.asin(self.corner_radius / from_center)
        return from_center * math.cos(at), from_center * math.sin(at)


def _shallow_notch(r_in: float, notch_width: float, notch_depth: float) -> _ShallowNotch | None:
    """The shape of a wide, shallow cutout, or ``None`` for one that is an ellipse."""
    half_w = notch_width / 2.0
    x_entry = math.sqrt(r_in * r_in - half_w * half_w)
    x_radius = r_in + notch_depth - x_entry
    if half_w**2 - x_radius**2 <= x_entry * x_radius:
        return None
    return _ShallowNotch(r_in + notch_depth, math.asin(half_w / r_in), notch_depth * 0.4)


def _is_flat(a: float, b: float) -> bool:
    """True if an ellipse is more than twice as long as it is wide."""
    return max(a, b) > 2.0 * min(a, b)


def _lobe_points(x_e: float, a: float, b: float, t: float, end: float, count: int) -> list[tuple[float, float]]:
    """Points ``t`` outside the ellipse ``((x_e, 0), a, b)``, between the ellipse angles ``-end`` and ``end``."""
    if _is_flat(a, b):
        # A flat ellipse turns sharply at its ends, so space the points by the direction they face.
        faces = math.atan2(a * math.sin(end), b * math.cos(end))
        turns = [faces * (2.0 * i / (count - 1) - 1.0) for i in range(count)]
        angles = [math.atan2(b * math.sin(turn), a * math.cos(turn)) for turn in turns]
    else:
        angles = [-end + (2.0 * end) * i / (count - 1) for i in range(count)]
    pts = []
    for th in angles:
        ct, st = math.cos(th), math.sin(th)
        nx, ny = b * ct, a * st
        nlen = math.hypot(nx, ny)
        nx /= nlen
        ny /= nlen
        pts.append((x_e + a * ct + t * nx, b * st + t * ny))
    return pts


def _solve_reinforced_lobe(
    r_in: float, r_out: float, notch_width: float, notch_depth: float, spine_wall: float
) -> dict | None:
    """Solve G1-tangent reinforced outer lobe geometry in notch-local coordinates.

    Computes the exact outward ``spine_wall`` offset of the removal notch
    (extending along ``+X``) joined by common external tangent lines to the
    outer circle of radius ``r_out``. Returns ``None`` when the notch offset
    already fits inside ``r_out``.
    """
    b = notch_width / 2.0
    x_e = math.sqrt(r_in * r_in - b * b)
    a = (r_in + notch_depth) - x_e
    t = spine_wall

    # Already fits strictly inside r_out: no outer expansion needed
    if r_in + notch_depth + t <= r_out + 1e-3:
        return None

    r_prime = r_out - t

    shallow = _shallow_notch(r_in, notch_width, notch_depth)
    if shallow is not None:
        corner = shallow.corner
        corner_rad = math.atan2(corner[1], corner[0])
        cap = t + shallow.corner_radius
        phi = corner_rad + math.acos(max(-1.0, min(1.0, (r_out - cap) / math.hypot(*corner))))
        u, v = math.cos(phi), math.sin(phi)
        return {
            "phi_deg": math.degrees(phi),
            "p_c_neg": (r_out * u, -r_out * v),
            "p_c_pos": (r_out * u, r_out * v),
            "p_lobe_neg": (corner[0] + cap * u, -corner[1] - cap * v),
            "p_lobe_pos": (corner[0] + cap * u, corner[1] + cap * v),
            "arc_radius": shallow.reach + t,
            "arc_half_deg": math.degrees(corner_rad),
            "cap_sweep_deg": math.degrees(phi - corner_rad),
            "cap_radius": cap,
            "cap_center_neg": (corner[0], -corner[1]),
            "cap_center_pos": corner,
        }

    # Solve exact common external tangent between circle(0, r_out) and the
    # t-offset of ellipse((x_e, 0), a, b):
    #   sqrt(a^2 u^2 + b^2 (1 - u^2)) = (r_out - t) - x_e * u,   u = cos(phi)
    a_q = a * a - b * b - x_e * x_e
    b_q = 2.0 * r_prime * x_e
    c_q = b * b - r_prime * r_prime

    candidates: list[float] = []
    if abs(a_q) < 1e-12:
        if abs(b_q) > 1e-12:
            candidates.append(-c_q / b_q)
    else:
        disc = b_q * b_q - 4.0 * a_q * c_q
        if disc >= 0.0:
            sq = math.sqrt(max(0.0, disc))
            candidates.append((-b_q + sq) / (2.0 * a_q))
            candidates.append((-b_q - sq) / (2.0 * a_q))

    valid_u: float | None = None
    for u_cand in candidates:
        if 1e-6 < u_cand < 1.0 - 1e-9:
            rhs = r_prime - x_e * u_cand
            if rhs > 1e-9:
                lhs = math.sqrt(max(0.0, a * a * u_cand * u_cand + b * b * (1.0 - u_cand * u_cand)))
                if abs(lhs - rhs) < 1e-5:
                    valid_u = u_cand
                    break

    if valid_u is not None:
        u = valid_u
        v = math.sqrt(max(0.0, 1.0 - u * u))
        phi = math.acos(u)
        s = r_prime - x_e * u
        cos_th = max(-1.0, min(1.0, a * u / s))
        sin_th = max(-1.0, min(1.0, b * v / s))
        theta_1 = math.atan2(sin_th, cos_th)

        x1 = x_e + a * cos_th + t * u
        y1 = b * sin_th + t * v
        xc = r_out * u
        yc = r_out * v

        if theta_1 <= 1e-4 or math.hypot(x1 - xc, y1 - yc) <= 1e-3:
            return None

        return {
            "phi_deg": math.degrees(phi),
            "p_c_neg": (xc, -yc),
            "p_c_pos": (xc, yc),
            "p_lobe_neg": (x1, -y1),
            "p_lobe_pos": (x1, y1),
            "pts": _lobe_points(x_e, a, b, t, theta_1, 33),
            "flat": _is_flat(a, b),
            "t_start": (v, u),
            "t_end": (-v, u),
            "cap_sweep_deg": 0.0,
            "cap_radius": t,
            "cap_center_neg": (x_e, -b),
            "cap_center_pos": (x_e, b),
        }

    # When spine_wall >= r_out - b, the tangent touches the circular radius-t
    # offset cap around the notch entry corner (x_e, ±b).
    ratio = r_prime / r_in
    if ratio <= -1.0 + 1e-6 or ratio >= 1.0 - 1e-6:
        raise ValueError(
            f"removal_notch.spine_wall ({spine_wall}mm) is too large to blend into outside_diameter ({2.0 * r_out:g}mm)"
        )
    alpha = math.atan2(b, x_e)
    phi = alpha + math.acos(ratio)
    if phi >= math.pi - 1e-3:
        raise ValueError(
            f"removal_notch.spine_wall ({spine_wall}mm) causes the reinforced lobe to engulf the outer perimeter"
        )

    u, v = math.cos(phi), math.sin(phi)
    xc, yc = r_out * u, r_out * v
    x1, y1 = x_e + t * u, b + t * v

    cap_sweep_deg = max(0.0, math.degrees(phi) - 90.0)
    return {
        "phi_deg": math.degrees(phi),
        "p_c_neg": (xc, -yc),
        "p_c_pos": (xc, yc),
        "p_lobe_neg": (x1, -y1),
        "p_lobe_pos": (x1, y1),
        "pts": _lobe_points(x_e, a, b, t, math.pi / 2.0, 17),
        "flat": _is_flat(a, b),
        "t_start": (1.0, 0.0),
        "t_end": (-1.0, 0.0),
        "cap_sweep_deg": cap_sweep_deg,
        "cap_radius": t,
        "cap_center_neg": (x_e, -b),
        "cap_center_pos": (x_e, b),
    }


def _rotate_2d(pt: tuple[float, float], angle_rad: float) -> tuple[float, float]:
    """Rotate a 2D point or vector counter-clockwise by ``angle_rad``."""
    ca, sa = math.cos(angle_rad), math.sin(angle_rad)
    return (pt[0] * ca - pt[1] * sa, pt[0] * sa + pt[1] * ca)


def _resolve_auto(params: CClipParams) -> tuple[CoreParams, RemovalNotchParams]:
    """Fill Auto (``None``) sizes from the shaft diameter and resulting wall.

    The caps are the proportions of the 44 mm default clip: 10 mm wall, 32 mm wide and
    6 mm deep cutout. Smaller shafts scale down from there.
    """
    core = params.core
    notch = params.removal_notch
    outside = core.outside_diameter
    if outside is None:
        outside = core.inside_diameter + 2.0 * min(10.0, max(3.0, core.inside_diameter * 5.0 / 22.0))
    wall = (outside - core.inside_diameter) / 2.0
    return (
        replace(core, outside_diameter=outside),
        replace(
            notch,
            width=min(32.0, core.inside_diameter * 8.0 / 11.0) if notch.width is None else notch.width,
            depth=min(6.0, wall * 0.6) if notch.depth is None else notch.depth,
        ),
    )


@dataclass(frozen=True)
class _Outline:
    """The clip's plan-view sizes, solved and checked."""

    core: CoreParams
    notch: RemovalNotchParams
    r_in: float
    r_out: float
    x_in: float
    y_in: float
    notch_x_entry: float
    target_spine_wall: float
    jaw: dict
    outer_arc_start_deg: float
    lobe: dict | None
    lobe_start_deg: float
    lobe_end_deg: float


def _solve(params: CClipParams, *, most_outer_fillet: bool = False, most_curve: bool = False) -> _Outline:
    """Work out the outline, raising ``ValueError`` for a clip that cannot be built.

    ``most_outer_fillet`` and ``most_curve`` give the jaw as much of that as fits rather than what was asked for.
    """
    core, notch = _resolve_auto(params)
    jaw = params.jaw
    chamf = params.edge_chamfer

    if core.thickness <= 0:
        raise ValueError(f"thickness must be positive, got {core.thickness}")
    if core.inside_diameter <= 0:
        raise ValueError(f"inside_diameter must be positive, got {core.inside_diameter}")

    bore_diameter = core.inside_diameter + core.fit_clearance
    if bore_diameter <= 0:
        raise ValueError(
            f"Effective bore diameter ({bore_diameter:.3f}mm) must be positive "
            f"(inside_diameter={core.inside_diameter}, fit_clearance={core.fit_clearance})"
        )
    if core.outside_diameter < bore_diameter + 2.0 * _MIN_WALL - 1e-6:
        raise ValueError(
            f"outside_diameter ({core.outside_diameter}mm) must leave a wall of at least {_MIN_WALL:g}mm around "
            f"the effective bore diameter ({bore_diameter:.3f}mm)"
        )
    if not (0.0 < jaw.opening_angle < 180.0):
        raise ValueError(
            f"opening_angle must be strictly between 0 and 180 degrees for shaft retention, got {jaw.opening_angle}"
        )
    if not (-45.0 < jaw.jaw_flare_angle < 90.0):
        raise ValueError(f"jaw_flare_angle must be strictly between -45 and 90 degrees, got {jaw.jaw_flare_angle}")
    if jaw.jaw_curve_depth < 0:
        raise ValueError(f"jaw_curve_depth must be non-negative, got {jaw.jaw_curve_depth}")
    if jaw.inner_tip_fillet < 0:
        raise ValueError(f"inner_tip_fillet must be non-negative, got {jaw.inner_tip_fillet}")
    if jaw.outer_tip_fillet < 0:
        raise ValueError(f"outer_tip_fillet must be non-negative, got {jaw.outer_tip_fillet}")
    if chamf.size < 0:
        raise ValueError(f"edge_chamfer.size must be non-negative, got {chamf.size}")

    r_in = bore_diameter / 2.0
    r_out = core.outside_diameter / 2.0
    wall_thickness = r_out - r_in
    half_open_rad = math.radians(jaw.opening_angle / 2.0)
    flare_rad = math.radians(jaw.jaw_flare_angle)

    # Inner jaw corner and ray-circle intersection with outer perimeter
    x_in = r_in * math.cos(half_open_rad)
    y_in = r_in * math.sin(half_open_rad)
    dx = math.cos(flare_rad)
    dy = math.sin(flare_rad)
    b_dot = x_in * dx + y_in * dy
    c_val = r_in * r_in - r_out * r_out
    t_out = -b_dot + math.sqrt(b_dot * b_dot - c_val)
    x_out = x_in + t_out * dx
    y_out = y_in + t_out * dy
    if y_out <= 1e-3:
        raise ValueError(
            f"jaw_flare_angle ({jaw.jaw_flare_angle} deg) causes opposing jaws to cross "
            f"before reaching outside_diameter ({core.outside_diameter}mm)"
        )

    # Validate removal notch geometry before constructing CAD shapes
    notch_half_w = notch.width / 2.0
    notch_x_entry = 0.0
    target_spine_wall = wall_thickness
    if notch.enabled:
        if notch.width <= 0:
            raise ValueError(f"removal_notch.width must be positive, got {notch.width}")
        if notch.depth <= 0:
            raise ValueError(f"removal_notch.depth must be positive, got {notch.depth}")
        if notch.fillet < 0:
            raise ValueError(f"removal_notch.fillet must be non-negative, got {notch.fillet}")
        if notch.width >= bore_diameter * 0.9:
            raise ValueError(
                f"removal_notch.width ({notch.width}mm) must be smaller than "
                f"90% of bore diameter ({bore_diameter * 0.9:.2f}mm)"
            )
        if notch.reinforce_outer:
            if notch.spine_wall is not None and notch.spine_wall <= 0:
                raise ValueError(f"removal_notch.spine_wall must be positive, got {notch.spine_wall}")
            target_spine_wall = wall_thickness if notch.spine_wall is None else notch.spine_wall
        elif notch.depth >= wall_thickness * 0.85:
            raise ValueError(
                f"removal_notch.depth ({notch.depth}mm) must be less than "
                f"85% of radial wall thickness ({wall_thickness * 0.85:.2f}mm) to preserve spine strength "
                f"(or enable removal_notch.reinforce_outer)"
            )

        notch_half_angle_deg = math.degrees(math.asin(notch_half_w / r_in))
        angular_sep = _shortest_angle_diff_deg(notch.angle, 0.0)
        min_required_sep = jaw.opening_angle / 2.0 + notch_half_angle_deg + 5.0
        if angular_sep < min_required_sep:
            raise ValueError(
                f"removal_notch.angle ({notch.angle} deg) overlaps or is too close to "
                f"the C-opening ({jaw.opening_angle} deg centered at 0 deg)"
            )
        notch_x_entry = math.sqrt(r_in * r_in - notch_half_w * notch_half_w)

    # Solve outer nose circle + G1-tangent C-curve jaw geometry (or fall back to sharp outer tip)
    h_jaw_base = -x_in * dy + y_in * dx
    curve = math.inf if most_curve else jaw.jaw_curve_depth
    jaw_sol = _solve_nose_and_jaw_arc(
        r_out=r_out,
        x_in=x_in,
        y_in=y_in,
        dx=dx,
        dy=dy,
        flare_rad=flare_rad,
        b_dot=b_dot,
        h_jaw=h_jaw_base,
        wall_thickness=wall_thickness,
        requested_outer_fillet=math.inf if most_outer_fillet else jaw.outer_tip_fillet,
        requested_jaw_curve=curve,
    )

    if jaw_sol is not None:
        outer_arc_start_deg = math.degrees(jaw_sol["outer_tan_rad"])
    else:
        jaw_sol = _solve_sharp_jaw(r_out, x_in, y_in, x_out, y_out, flare_rad, wall_thickness, curve)
        outer_arc_start_deg = math.degrees(math.atan2(y_out, x_out))
    outer_arc_end_deg = 360.0 - outer_arc_start_deg

    # Solve optional reinforced outer lobe behind the removal cutout
    lobe_sol = None
    lobe_start_deg = 0.0
    lobe_end_deg = 0.0
    notch_angle_norm = notch.angle % 360.0
    if notch.enabled and notch.reinforce_outer:
        lobe_sol = _solve_reinforced_lobe(
            r_in=r_in, r_out=r_out, notch_width=notch.width, notch_depth=notch.depth, spine_wall=target_spine_wall
        )
        if lobe_sol is not None:
            phi_deg = lobe_sol["phi_deg"]
            lobe_start_deg = notch_angle_norm - phi_deg
            lobe_end_deg = notch_angle_norm + phi_deg
            if lobe_start_deg <= outer_arc_start_deg + 0.5 or lobe_end_deg >= outer_arc_end_deg - 0.5:
                raise ValueError(
                    f"Reinforced outer lobe ([{lobe_start_deg:.1f}°, {lobe_end_deg:.1f}°]) "
                    f"extends into the C-opening jaws ([{outer_arc_start_deg:.1f}°, "
                    f"{outer_arc_end_deg:.1f}°]); move removal_notch.angle closer to 180°, "
                    f"reduce spine_wall/width/depth, or narrow opening_angle"
                )

    return _Outline(
        core=core,
        notch=notch,
        r_in=r_in,
        r_out=r_out,
        x_in=x_in,
        y_in=y_in,
        notch_x_entry=notch_x_entry,
        target_spine_wall=target_spine_wall,
        jaw=jaw_sol,
        outer_arc_start_deg=outer_arc_start_deg,
        lobe=lobe_sol,
        lobe_start_deg=lobe_start_deg,
        lobe_end_deg=lobe_end_deg,
    )


def _largest(fits: Callable[[float], bool], high: float) -> float:
    """The largest radius up to ``high`` that fits, or 0 if that is too small to build."""
    if high < _MIN_FILLET:
        return 0.0
    if fits(high):
        return high
    low = 0.0
    for _ in range(24):
        middle = 0.5 * (low + high)
        if fits(middle):
            low = middle
        else:
            high = middle
    return low if low >= _MIN_FILLET else 0.0


def _bore_between(outline: _Outline, opening_angle: float) -> float:
    """The angle of bore between the cutout and the nearest jaw, in radians."""
    to_notch = math.radians(_shortest_angle_diff_deg(outline.notch.angle, 0.0))
    return to_notch - math.asin(outline.notch.width / 2.0 / outline.r_in) - math.radians(opening_angle / 2.0)


def _inner_fillet_fits(outline: _Outline, radius: float, room: float) -> bool:
    """True if rounding the jaw's inner corner takes up no more than ``room`` radians of the bore."""
    jaw = outline.jaw
    at = math.atan2(outline.y_in, outline.x_in) + room
    cx, cy = (outline.r_in + radius) * math.cos(at), (outline.r_in + radius) * math.sin(at)
    nx, ny = -jaw["in_dir"][1], jaw["in_dir"][0]
    if jaw["sag"] <= 1e-4:
        return (cx - outline.x_in) * nx + (cy - outline.y_in) * ny >= radius
    r_jaw = (0.25 * jaw["chord"] ** 2 + jaw["sag"] ** 2) / (2.0 * jaw["sag"])
    return math.hypot(cx - outline.x_in + r_jaw * nx, cy - outline.y_in + r_jaw * ny) >= r_jaw + radius


def _max_inner_fillet(outline: _Outline) -> float:
    """The most that the edge between jaw and shaft can be rounded."""
    jaw = outline.jaw
    wall = outline.r_out - outline.r_in
    in_rad = math.atan2(outline.y_in, outline.x_in)
    cos_gamma = -math.sin(in_rad) * jaw["in_dir"][0] + math.cos(in_rad) * jaw["in_dir"][1]
    if cos_gamma <= -0.995:
        return 0.0
    k_in = 1.0 / math.tan(math.acos(min(0.999, cos_gamma)) / 2.0)
    most = min(wall * 0.75, outline.r_in, jaw["chord"] * 0.45 / max(k_in, 1e-6))
    # Half of the bore up to the cutout, so that there is always some left to round the cutout's edge.
    room = (math.pi - in_rad) / 2.0
    if outline.notch.enabled:
        room = _bore_between(outline, 2.0 * math.degrees(in_rad)) / 2.0
    return _largest(lambda r: _inner_fillet_fits(outline, r, room - _BORE_GAP), most)


def _least_room(fits: Callable[[float], bool], high: float) -> float:
    """The least room up to ``high`` that is enough."""
    low = 0.0
    for _ in range(24):
        middle = 0.5 * (low + high)
        if fits(middle):
            high = middle
        else:
            low = middle
    return high


def _inner_fillet(outline: _Outline, params: CClipParams) -> float:
    radius = min(params.jaw.inner_tip_fillet, _max_inner_fillet(outline))
    return radius if radius >= _MIN_FILLET else 0.0


def _notch_fillet_angle(outline: _Outline, radius: float) -> float | None:
    """The angle of bore that rounding the cutout's edge takes up, or ``None`` if the cutout has no room for it."""
    r_in, notch = outline.r_in, outline.notch
    shallow = _shallow_notch(r_in, notch.width, notch.depth)
    if shallow is not None:
        along_side = math.sqrt((r_in + radius) ** 2 - radius * radius)
        corner_starts = math.sqrt((shallow.reach - shallow.corner_radius) ** 2 - shallow.corner_radius**2)
        return math.asin(radius / (r_in + radius)) if along_side < corner_starts else None

    x_e, b = outline.notch_x_entry, notch.width / 2.0
    a = r_in + notch.depth - x_e

    def center(th: float) -> tuple[float, float]:
        nx, ny = b * math.cos(th), a * math.sin(th)
        length = math.hypot(nx, ny)
        return x_e + a * math.cos(th) + radius * nx / length, b * math.sin(th) + radius * ny / length

    low, high = 0.0, math.pi / 2.0
    # The rounding touches the bore where its center is one radius outside it.
    if math.hypot(*center(low)) < r_in + radius:
        return None
    for _ in range(30):
        middle = 0.5 * (low + high)
        if math.hypot(*center(middle)) < r_in + radius:
            high = middle
        else:
            low = middle
    x, y = center(low)
    return math.atan2(y, x) - math.atan2(b, x_e)


def _remaining_spine(outline: _Outline) -> float:
    """The plastic left behind the cutout."""
    wall = outline.r_out - outline.r_in
    if not outline.notch.enabled:
        return wall
    behind = wall - outline.notch.depth
    return max(behind, outline.target_spine_wall) if outline.notch.reinforce_outer else behind


def _max_notch_fillet(outline: _Outline, params: CClipParams) -> float:
    """The most that the edges between cutout and shaft can be rounded."""
    notch = outline.notch
    if not notch.enabled:
        return 0.0
    wall = outline.r_out - outline.r_in
    inner = _inner_fillet(outline, params)
    gap = _bore_between(outline, params.jaw.opening_angle)
    taken = _least_room(lambda room: inner == 0.0 or _inner_fillet_fits(outline, inner, room), gap / 2.0)
    room = gap - taken - _BORE_GAP

    def fits(radius: float) -> bool:
        angle = _notch_fillet_angle(outline, radius)
        return angle is not None and angle <= room

    return _largest(fits, min(notch.depth * 0.45, _remaining_spine(outline) * 0.45, wall * 0.45, notch.width * 0.25))


def _notch_fillet(outline: _Outline, params: CClipParams) -> float:
    radius = min(params.removal_notch.fillet, _max_notch_fillet(outline, params))
    return radius if radius >= _MIN_FILLET else 0.0


def _max_chamfer(outline: _Outline, params: CClipParams) -> float:
    """The largest bevel that leaves enough of the walls and fits around every rounded corner."""
    wall = outline.r_out - outline.r_in
    corners = (_inner_fillet(outline, params), outline.jaw["r_tip"], _notch_fillet(outline, params))
    most = [
        outline.core.thickness * 0.35,
        wall * 0.3,
        _remaining_spine(outline) * 0.35,
        outline.jaw["chord"] * 0.35,
        *(radius * 0.8 for radius in corners if radius > 0.0),
    ]
    if outline.notch.enabled:
        most.append(outline.notch.depth * 0.35)
    return min(most)


def _profile(outline: _Outline, params: CClipParams, *, lobe_arcs: bool = False) -> Sketch:
    """The clip seen from above; ``lobe_arcs`` draws a reinforced cutout's bulge as arcs, not a spline."""
    notch = outline.notch
    r_in, r_out = outline.r_in, outline.r_out
    x_in, y_in = outline.x_in, outline.y_in
    jaw_sol, lobe_sol = outline.jaw, outline.lobe
    half_open_deg = params.jaw.opening_angle / 2.0
    notch_half_w = notch.width / 2.0
    notch_x_entry = outline.notch_x_entry
    outer_arc_start_deg = outline.outer_arc_start_deg
    outer_arc_end_deg = 360.0 - outer_arc_start_deg
    lobe_start_deg, lobe_end_deg = outline.lobe_start_deg, outline.lobe_end_deg
    notch_angle_norm = notch.angle % 360.0
    eff_inner_fillet = _inner_fillet(outline, params)
    eff_notch_fillet = _notch_fillet(outline, params)

    # Build the inside-edge notch cutter outside the main sketch so it never crosses the bore center
    notch_cutter = None
    if notch.enabled:
        shallow = _shallow_notch(r_in, notch.width, notch.depth)
        with BuildSketch(Plane.XY) as notch_sk:
            if shallow is not None:
                side_deg = math.degrees(shallow.side_rad)
                corner_x, corner_y = shallow.corner
                corner_deg = math.degrees(math.atan2(corner_y, corner_x))
                along_side = math.hypot(corner_x, corner_y) * math.cos(shallow.side_rad - math.radians(corner_deg))
                sweep = side_deg + 90.0 - corner_deg
                with BuildLine():
                    inner = r_in * 0.9
                    side_x, side_y = math.cos(shallow.side_rad), math.sin(shallow.side_rad)
                    Line((inner * side_x, inner * side_y), (inner * side_x, -inner * side_y))
                    Line((inner * side_x, -inner * side_y), (along_side * side_x, -along_side * side_y))
                    CenterArc((corner_x, -corner_y), shallow.corner_radius, -side_deg - 90.0, sweep)
                    CenterArc((0.0, 0.0), shallow.reach, -corner_deg, 2.0 * corner_deg)
                    CenterArc((corner_x, corner_y), shallow.corner_radius, corner_deg, sweep)
                    Line((along_side * side_x, along_side * side_y), (inner * side_x, inner * side_y))
                make_face()
            else:
                with Locations((notch_x_entry, 0.0)):
                    Ellipse(x_radius=(r_in + notch.depth) - notch_x_entry, y_radius=notch_half_w)
                clip_w = r_in + notch.depth + 1.0
                with Locations((clip_w / 2.0, 0.0)):
                    Rectangle(width=clip_w, height=notch.width + 1.0, mode=Mode.INTERSECT)
        notch_cutter = notch_sk.sketch.rotate(Axis.Z, notch.angle)

    with BuildSketch(Plane.XY) as profile:
        # 1. Base C-clip perimeter with tangent rounded outer nose & curved/straight jaws
        with BuildLine():
            # Outer perimeter: either plain circular arc or G1-tangent reinforced lobe
            if lobe_sol is not None:
                ang_rad = math.radians(notch_angle_norm)
                p_c1 = _rotate_2d(lobe_sol["p_c_neg"], ang_rad)
                p_l1 = _rotate_2d(lobe_sol["p_lobe_neg"], ang_rad)
                p_l2 = _rotate_2d(lobe_sol["p_lobe_pos"], ang_rad)
                p_c2 = _rotate_2d(lobe_sol["p_c_pos"], ang_rad)
                cap_sweep_deg = lobe_sol["cap_sweep_deg"]
                cap_radius = lobe_sol["cap_radius"]

                CenterArc((0.0, 0.0), r_out, outer_arc_start_deg, lobe_start_deg - outer_arc_start_deg)
                Line(p_c1, p_l1)
                if cap_sweep_deg > 1e-3:
                    cap_c1 = _rotate_2d(lobe_sol["cap_center_neg"], ang_rad)
                    CenterArc(cap_c1, cap_radius, lobe_start_deg, cap_sweep_deg)
                if "arc_radius" in lobe_sol:
                    half_deg = lobe_sol["arc_half_deg"]
                    CenterArc((0.0, 0.0), lobe_sol["arc_radius"], notch_angle_norm - half_deg, 2.0 * half_deg)
                else:
                    lobe_pts = [_rotate_2d(p, ang_rad) for p in lobe_sol["pts"]]
                    if lobe_arcs or lobe_sol["flat"]:  # A spline overshoots around a sharp turn.
                        for start, middle, end in zip(lobe_pts[:-2:2], lobe_pts[1:-1:2], lobe_pts[2::2], strict=True):
                            ThreePointArc(start, middle, end)
                    else:
                        tangents = [_rotate_2d(lobe_sol[end], ang_rad) for end in ("t_start", "t_end")]
                        Spline(lobe_pts, tangents=tangents)
                if cap_sweep_deg > 1e-3:
                    cap_c2 = _rotate_2d(lobe_sol["cap_center_pos"], ang_rad)
                    CenterArc(cap_c2, cap_radius, lobe_end_deg - cap_sweep_deg, cap_sweep_deg)
                Line(p_l2, p_c2)
                CenterArc((0.0, 0.0), r_out, lobe_end_deg, outer_arc_end_deg - lobe_end_deg)
            else:
                CenterArc((0.0, 0.0), r_out, outer_arc_start_deg, 360.0 - 2.0 * outer_arc_start_deg)

            tx, ty = jaw_sol["p_tan_jaw"]
            if jaw_sol["r_tip"] > 0.0:
                px_tan, py_tan = jaw_sol["p_tan"]
                mx_nose, my_nose = jaw_sol["nose_mid"]
                ThreePointArc((px_tan, -py_tan), (mx_nose, -my_nose), (tx, -ty))
                ThreePointArc((tx, ty), (mx_nose, my_nose), (px_tan, py_tan))
            if jaw_sol["sag"] > 1e-4:
                mx_jaw, my_jaw = jaw_sol["jaw_mid"]
                ThreePointArc((tx, -ty), (mx_jaw, -my_jaw), (x_in, -y_in))
                ThreePointArc((x_in, y_in), (mx_jaw, my_jaw), (tx, ty))
            else:
                Line((tx, -ty), (x_in, -y_in))
                Line((x_in, y_in), (tx, ty))
            CenterArc((0.0, 0.0), r_in, half_open_deg, 360.0 - 2.0 * half_open_deg)
        make_face()

        # 3. Inside-edge grab/removal cutout bordering the shaft
        if notch_cutter is not None:
            insert(notch_cutter, mode=Mode.SUBTRACT)

            # Smoothly fillet the two entry corners where the notch meets the inner bore
            if eff_notch_fillet > 0.0:
                angle_rad = math.radians(notch.angle)
                expected_entry_pts = []
                for sign in (-1.0, 1.0):
                    lx = notch_x_entry
                    ly = sign * notch_half_w
                    gx = lx * math.cos(angle_rad) - ly * math.sin(angle_rad)
                    gy = lx * math.sin(angle_rad) + ly * math.cos(angle_rad)
                    expected_entry_pts.append((gx, gy))

                notch_verts = profile.vertices().filter_by(
                    lambda v: any(math.hypot(v.X - px, v.Y - py) < 0.05 for px, py in expected_entry_pts)
                )
                if len(notch_verts) > 0:
                    fillet(notch_verts, radius=eff_notch_fillet)

        # 4. Round C-opening inner jaw transitions (outer tips already have exact tangent nose arcs)
        if eff_inner_fillet > 0.0:
            inner_verts = profile.vertices().filter_by(
                lambda v: any(math.hypot(v.X - px, v.Y - py) < 0.05 for px, py in ((x_in, -y_in), (x_in, y_in)))
            )
            if len(inner_verts) > 0:
                fillet(inner_verts, radius=eff_inner_fillet)

    return profile.sketch


def _beveled(profile: Sketch, thickness: float, size: float) -> Part | None:
    """The profile extruded, with its top and bottom edges beveled, or ``None`` if OpenCASCADE cannot do that."""
    expected = size * size * sum(edge.length for edge in profile.edges())
    plain = extrude(profile, amount=thickness)

    def chamfered() -> Part:
        faces = plain.faces().sort_by(Axis.Z)
        return chamfer(faces[-1].edges() + faces[0].edges(), length=size)

    def tapered() -> Part:
        top = extrude(Pos(0.0, 0.0, thickness - size) * profile, amount=size, taper=45.0)
        middle = extrude(Pos(0.0, 0.0, size) * profile, amount=thickness - 2.0 * size)
        return middle + top + mirror(top, about=Plane.XY.offset(thickness / 2.0))

    try:
        from OCP.Standard import Standard_Failure
        from OCP.StdFail import StdFail_NotDone

        occt_errors: tuple[type[BaseException], ...] = (ValueError, RuntimeError, Standard_Failure, StdFail_NotDone)
    except ImportError:
        occt_errors = (ValueError, RuntimeError)

    for build in (chamfered, tapered):
        try:
            part = build()
        except occt_errors:
            continue
        # OpenCASCADE can also return a valid solid with a side missing or an edge left square.
        removed = plain.volume - part.volume
        if part.is_valid and len(part.solids()) == 1 and abs(removed - expected) <= 0.25 * expected:
            return part
    return None


def create(params: CClipParams) -> Part:
    """Build the C-clip."""
    outline = _solve(params)
    thickness = outline.core.thickness
    profile = _profile(outline, params)
    size = min(params.edge_chamfer.size, _max_chamfer(outline, params)) if params.edge_chamfer.enabled else 0.0
    if size <= 1e-3:
        return extrude(profile, amount=thickness)

    profiles = [profile]
    if outline.lobe is not None and not outline.lobe.get("flat", True):
        profiles.append(_profile(outline, params, lobe_arcs=True))
    # Where OpenCASCADE cannot cut the bevel asked for, a smaller one or square edges are better than no clip.
    for scale in (1.0, 0.75, 0.5, 0.25):
        for shape in profiles:
            part = _beveled(shape, thickness, size * scale)
            if part is not None:
                return part
    return extrude(profile, amount=thickness)


def export_filename(params: CClipParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    core, _ = _resolve_auto(params)
    if not params.removal_notch.enabled:
        variant = "plain"
    elif params.removal_notch.reinforce_outer:
        variant = "reinforced"
    else:
        variant = "notch"
    return f"c_clip_{core.inside_diameter:g}x{core.outside_diameter:g}x{core.thickness:g}mm_{variant}"


if __name__ == "__main__":
    from slidercad import main

    main()
