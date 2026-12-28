"""T-slot domain helpers: shared slot geometry, alignment tabs, and multi-slot pitch offsets."""

from __future__ import annotations

__role__ = "helper"

import math
from dataclasses import dataclass, fields, is_dataclass
from typing import Any, TypeVar

from build123d import Align, Axis, Box, BuildPart, Locations, Part, chamfer
from slidercad import group, param

from helpers.fasteners import BOLT_TO_SCREW_PRESET, HeadStyle, head_style_compatible
from specs.machine_screw import MachineScrewParams
from specs.tslot_profile import TSlotProfileParams

T = TypeVar("T")


def _floor_step(value: float, step: float) -> float:
    """``value`` rounded down to a multiple of ``step``, for a slider limit."""
    return round(math.floor(value / step + 1e-9) * step, 6)


def _find_group(p: Any, cls: type[T], attr: str) -> T | None:
    """The ``cls`` group of the params ``p``: the one named ``attr``, else the first of that type."""
    named = getattr(p, attr, None)
    if isinstance(named, cls):
        return named
    if not is_dataclass(p):
        return None
    return next((group for f in fields(p) if isinstance(group := getattr(p, f.name), cls)), None)


@dataclass(frozen=True)
class SlotGeometry:
    """Exact derived cross-section geometry for one T-slot face of a profile."""

    width: float
    half: float
    scale: float
    slot_open: float
    lip_t: float
    depth: float
    inner_w: float
    floor_w: float
    corner_r: float
    y_corner_tan: float
    tan_drop: float
    lip_bead_half: float
    has_bead_step: bool
    drop_at_lip: float
    x_lip_tip: float
    x_lip_back: float
    x_floor: float
    x_web_end: float
    has_side_wall: bool
    diag_dx: float
    diag_dy: float
    diag_len: float
    turn_floor: float
    r_floor: float
    r_web: float
    r_cav: float
    r_step_in: float
    r_step_out: float
    r_tip: float


def compute_slot_geometry(profile: TSlotProfileParams) -> SlotGeometry:
    """Compute canonical clamped cross-section dimensions and fillet radii for ``profile``."""
    width = max(12.0, profile.profile_width)
    half = width / 2.0
    scale = width / 38.1

    slot_open = min(profile.slot_opening, width * 0.45)
    lip_t = max(1.0, min(profile.lip_thickness, profile.slot_depth - 1.5))
    depth = max(lip_t + 1.5, min(profile.slot_depth, width * 0.42))
    inner_w = max(slot_open + 1.0, min(profile.slot_inner_width, width - 3.2 * scale))
    floor_w = max(2.0, min(profile.slot_floor_width, inner_w - 0.5))

    corner_r = min(3.18 * scale, max(0.5, (width - inner_w) / 3.0))
    y_corner_tan = half - corner_r
    tan_drop = math.tan(math.radians(max(0.0, profile.drop_lock_angle)))

    # Bulbous retention bead at the slot mouth, stepping thinner behind the bead (EX-1515 ratios).
    lip_bead_half = min(slot_open / 2.0 + 2.795 * scale, slot_open / 2.0 + (inner_w - slot_open) * 0.42)
    has_bead_step = (inner_w / 2.0 - lip_bead_half) >= 1.6 * scale and lip_t >= 2.2

    y_lip_ref = (slot_open / 2.0 + lip_bead_half) / 2.0 + 0.39 * scale
    drop_at_lip = max(0.0, (y_corner_tan - y_lip_ref) * tan_drop)
    x_lip_tip = (half - drop_at_lip) - lip_t

    if has_bead_step:
        lip_back_t = lip_t * (3.21 / 4.06)
        y_back_ref = (lip_bead_half + inner_w / 2.0) / 2.0
        drop_at_back = max(0.0, (y_corner_tan - y_back_ref) * tan_drop)
        x_lip_back = (half - drop_at_back) - lip_back_t
        if x_lip_back <= x_lip_tip + 0.25:
            has_bead_step = False
            x_lip_back = x_lip_tip
    else:
        x_lip_back = x_lip_tip

    x_floor = half - depth
    web_off = x_floor - floor_w / 2.0
    x_web_end = min(inner_w / 2.0 + web_off, x_lip_back - 0.9 * scale)
    has_side_wall = x_web_end > x_floor + 0.8 * scale and x_lip_back - x_web_end >= 0.8 * scale

    diag_dx = (x_web_end if has_side_wall else x_lip_back) - x_floor
    diag_dy = inner_w / 2.0 - floor_w / 2.0
    diag_len = math.hypot(diag_dx, diag_dy)
    turn_floor = math.atan2(diag_dx, diag_dy)
    half_turn_tan = math.tan(turn_floor / 2.0) if turn_floor > 0.05 else 0.414
    max_t_floor = min(floor_w * 0.42, diag_len * 0.45)
    r_floor = min(4.76 * scale, max_t_floor / max(half_turn_tan, 0.1))

    if has_side_wall:
        side_len = x_lip_back - x_web_end
        r_cav = min(
            1.27 * scale,
            side_len * 0.42,
            (inner_w / 2.0 - (lip_bead_half if has_bead_step else slot_open / 2.0)) * 0.42,
        )
        r_web = min(1.0 * scale, (side_len - r_cav) * 0.7, diag_len * 0.25)
    else:
        r_cav = min(
            1.0 * scale, (inner_w / 2.0 - (lip_bead_half if has_bead_step else slot_open / 2.0)) * 0.35, diag_len * 0.25
        )
        r_web = 0.0

    if has_bead_step:
        step_h = x_lip_back - x_lip_tip
        bead_w = lip_bead_half - slot_open / 2.0
        r_step_in = min(0.30 * scale, step_h * 0.38, (inner_w / 2.0 - lip_bead_half - r_cav) * 0.4)
        r_step_out = min(0.40 * scale, step_h * 0.45, bead_w * 0.22)
    else:
        bead_w = inner_w / 2.0 - slot_open / 2.0
        r_step_in = 0.0
        r_step_out = 0.0

    adjacent_r = r_step_out if has_bead_step else r_cav
    r_tip = min(1.50 * scale, lip_t * 0.37, max(0.0, (bead_w - adjacent_r) * 0.65))

    return SlotGeometry(
        width=width,
        half=half,
        scale=scale,
        slot_open=slot_open,
        lip_t=lip_t,
        depth=depth,
        inner_w=inner_w,
        floor_w=floor_w,
        corner_r=corner_r,
        y_corner_tan=y_corner_tan,
        tan_drop=tan_drop,
        lip_bead_half=lip_bead_half,
        has_bead_step=has_bead_step,
        drop_at_lip=drop_at_lip,
        x_lip_tip=x_lip_tip,
        x_lip_back=x_lip_back,
        x_floor=x_floor,
        x_web_end=x_web_end,
        has_side_wall=has_side_wall,
        diag_dx=diag_dx,
        diag_dy=diag_dy,
        diag_len=diag_len,
        turn_floor=turn_floor,
        r_floor=r_floor,
        r_web=r_web,
        r_cav=r_cav,
        r_step_in=r_step_in,
        r_step_out=r_step_out,
        r_tip=r_tip,
    )


def cavity_width_at_depth(
    profile: TSlotProfileParams, depth_from_face: float, *, geom: SlotGeometry | None = None
) -> float:
    """Return the exact clear internal cavity width at ``depth_from_face`` from the outer corner datum."""
    g = geom if geom is not None else compute_slot_geometry(profile)
    x = g.half - depth_from_face

    # Linear envelope: full cavity width along the straight side wall, tapering along the diagonal web to the floor.
    if g.diag_dx > 1e-6:
        y_web = g.floor_w / 2.0 + (g.diag_dy / g.diag_dx) * max(0.0, x - g.x_floor)
        y = min(g.inner_w / 2.0, y_web)
    else:
        y = g.inner_w / 2.0

    # 1. Floor-to-web fillet (r_floor) at (x_floor, floor_w / 2).
    if g.r_floor > 0.15:
        t_floor = g.r_floor * math.tan(g.turn_floor / 2.0)
        x_tan_floor = g.x_floor + t_floor * math.sin(g.turn_floor)
        if x < x_tan_floor:
            dx = (g.x_floor + g.r_floor) - x
            if dx < g.r_floor:
                y_arc = (g.floor_w / 2.0 - t_floor) + math.sqrt(max(0.0, g.r_floor**2 - dx**2))
                y = min(y, y_arc)
            else:
                y = min(y, g.floor_w / 2.0 - t_floor)

    # 2. Web-to-cavity-wall fillet (r_web) at (x_web_end, inner_w / 2).
    if g.has_side_wall and g.r_web > 0.15:
        alpha = math.atan2(g.diag_dy, g.diag_dx)
        t_web = g.r_web * math.tan(alpha / 2.0)
        x_c_web = g.x_web_end + t_web
        x_tan_web = g.x_web_end - t_web * math.cos(alpha)
        if x_tan_web <= x <= x_c_web:
            dx = x_c_web - x
            y_arc = (g.inner_w / 2.0 - g.r_web) + math.sqrt(max(0.0, g.r_web**2 - dx**2))
            y = min(y, y_arc)

    # 3. Outer cavity corner fillet (r_cav) at (x_lip_back, inner_w / 2).
    if g.r_cav > 0.15:
        if g.has_side_wall:
            d_from_back = g.x_lip_back - x
            if -1e-6 <= d_from_back < g.r_cav:  # a depth at the lip itself may round to just past it
                d_from_back = max(0.0, d_from_back)
                y_arc = (g.inner_w / 2.0 - g.r_cav) + math.sqrt(max(0.0, g.r_cav**2 - (g.r_cav - d_from_back) ** 2))
                y = min(y, y_arc)
        else:
            alpha = math.atan2(g.diag_dy, g.diag_dx)
            beta = math.pi / 2.0 + alpha
            t_cav = g.r_cav * math.tan(beta / 2.0)
            x_c_cav = g.x_lip_back - g.r_cav
            y_c_cav = g.inner_w / 2.0 - t_cav
            x_tan_cav = g.x_lip_back - t_cav * math.cos(alpha)
            if x_tan_cav <= x <= g.x_lip_back:
                dx = x - x_c_cav
                if abs(dx) < g.r_cav:
                    y_arc = y_c_cav + math.sqrt(max(0.0, g.r_cav**2 - dx**2))
                    y = min(y, y_arc)

    return max(0.0, 2.0 * y)


def height_to_clear(
    profile: TSlotProfileParams, width: float, *, floor_clearance: float, cavity_clearance: float
) -> float | None:
    """How far above a slide-in T-nut's bottom face something ``width`` wide must sit to stay inside its walls.

    The nut rests ``floor_clearance`` above the slot floor and keeps ``cavity_clearance`` from each cavity
    wall, which slopes in towards the floor. None where the cavity is nowhere that wide.
    """
    g = compute_slot_geometry(profile)
    bottom = g.depth - floor_clearance

    def clears(z: float) -> bool:
        cavity = cavity_width_at_depth(profile, bottom - z, geom=g)
        return cavity - 2.0 * cavity_clearance >= width - 1e-9

    if clears(0.0):
        return 0.0
    # The cavity only widens from the floor up to the rounded corners behind the lips.
    low, high = 0.0, max(0.0, bottom - (g.half - g.x_lip_back + g.r_cav))
    if not clears(high):
        return None
    for _ in range(20):
        mid = (low + high) / 2.0
        if clears(mid):
            high = mid
        else:
            low = mid
    return high


def _auto_bolt_preset(p: Any) -> str:
    return BOLT_TO_SCREW_PRESET.get(p.profile.default_bolt, "5_16in")


def _tslot_bolt_compatible(screw: MachineScrewParams, p: Any) -> str | None:
    if screw.major_diameter > p.profile.slot_opening:
        return f"Exceeds {p.profile.slot_opening:g} mm slot opening"
    return head_style_compatible(screw, p.fastener.head_style)


def _max_head_depth(p: Any) -> float:
    limit = getattr(p, "max_fastener_head_depth", None)
    if callable(limit):
        return max(0.5, min(20.0, _floor_step(limit(), 0.1)))
    return 20.0


@dataclass
class TSlotFastenerParams:
    """T-slot bolt size (Auto follows the profile), head style, and optional slot elongation."""

    screw: MachineScrewParams | None = group(
        MachineScrewParams,
        label="Bolt",
        description="Auto follows the T-slot profile; pick a size or add your own in Machine Screw",
        preset=_auto_bolt_preset,
        enabled=False,
        compatible=_tslot_bolt_compatible,
    )
    head_style: HeadStyle = param(
        "counterbore",
        label="Head Style",
        description="Plain through hole, recess for a socket or flanged button head, or flat-head countersink",
    )
    head_depth: float | None = param(
        None,
        label="Counterbore Depth",
        description="How deep the bolt head sits; Auto sinks it flush",
        unit="mm",
        min=0.5,
        max=_max_head_depth,
        step=0.1,
        when={"head_style": ["counterbore", "flanged_button"]},
    )
    slot_elongation: float = param(
        0.0,
        label="Slot Elongation",
        description="Extra slot length for adjusting the position; 0 makes round holes",
        unit="mm",
        min=0.0,
        max=20.0,
        step=0.5,
    )


def _tab_width(tabs: AlignmentTabParams, profile: TSlotProfileParams) -> float:
    return max(1.5, profile.slot_opening - 2.0 * tabs.clearance)


def _deepest_tab(profile: TSlotProfileParams) -> float:
    return max(0.8, profile.slot_depth - 0.5)


def _max_tab_depth(p: Any) -> float:
    profile = _find_group(p, TSlotProfileParams, "profile")
    return 6.0 if profile is None else max(0.8, _floor_step(_deepest_tab(profile), 0.1))


def _max_tab_chamfer(p: Any) -> float:
    profile = _find_group(p, TSlotProfileParams, "profile")
    tabs = _find_group(p, AlignmentTabParams, "tabs")
    if profile is None or tabs is None:
        return 2.0
    tab_depth = min(tabs.depth, _deepest_tab(profile))
    return max(0.0, _floor_step(min(tab_depth * 0.4, _tab_width(tabs, profile) * 0.3), 0.1))


@dataclass
class AlignmentTabParams:
    """Tabs that sit in the slot and stop the part twisting."""

    enabled: bool = param(
        False,
        label="Alignment Tabs",
        description="Tabs that sit in the slot and stop the part twisting; they may need supports",
    )
    depth: float = param(
        2.5,
        label="Tab Depth",
        description="How far the tabs reach into the slot",
        unit="mm",
        min=0.8,
        max=_max_tab_depth,
        step=0.1,
        when={"enabled": True},
    )
    clearance: float = param(
        0.2,
        label="Tab Width Clearance",
        description="Gap on each side of the tab",
        unit="mm",
        min=0.05,
        max=0.6,
        step=0.05,
        when={"enabled": True},
    )
    chamfer: float = param(
        0.6,
        label="Lead-In Chamfer",
        description="Bevel on the tabs that helps them seat",
        unit="mm",
        min=0.0,
        max=_max_tab_chamfer,
        step=0.1,
        when={"enabled": True},
    )


def create_alignment_tab(
    params: AlignmentTabParams, profile: TSlotProfileParams, *, length: float, overlap: float = 0.5
) -> Part:
    """Create an anti-rotation tab along X, protruding along -Z with +overlap into host."""
    tab_width = _tab_width(params, profile)
    tab_depth = min(params.depth, _deepest_tab(profile))
    safe_length = max(2.0, length)
    total_h = tab_depth + overlap

    with BuildPart() as tab:
        with Locations((0, 0, -tab_depth)):
            Box(safe_length, tab_width, total_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
        safe_chamfer = min(params.chamfer, tab_depth * 0.4, tab_width * 0.3, safe_length * 0.25)
        if safe_chamfer > 0.05:
            bottom_face = tab.faces().sort_by(Axis.Z)[0]
            chamfer(bottom_face.edges(), length=safe_chamfer)

    return tab.part


def slot_center_offsets(count: int, pitch: float) -> list[float]:
    """Return symmetric slot centerline offsets for ``count`` parallel slots."""
    return [(i - (count - 1) / 2.0) * pitch for i in range(count)]
