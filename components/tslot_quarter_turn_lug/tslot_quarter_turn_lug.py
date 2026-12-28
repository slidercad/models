"""Lug that drops into a T-slot and locks with a quarter turn.

A parent joins it with a sliding dovetail (``slide_axis="Z"`` enters from below and
``slide_axis="Y"`` from the side), or builds it in with ``create_lug_body``.
"""

from __future__ import annotations

__role__ = "component"
MODEL_NAME: str = "T-Slot Quarter-Turn Lug"

import itertools
import math
from dataclasses import dataclass
from typing import Literal

from build123d import (
    Align,
    Axis,
    Box,
    BuildPart,
    BuildSketch,
    Circle,
    FontStyle,
    Location,
    Locations,
    Mode,
    Part,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    Rot,
    Sketch,
    Text,
    extrude,
    fillet,
    insert,
    loft,
)
from slidercad import group, param, register_libraries

register_libraries(__file__)
from components.tslot_extrusion import reference_extrusion
from helpers.tslot import _floor_step, cavity_width_at_depth, compute_slot_geometry
from specs.tslot_profile import TSlotProfileParams

_LAND_FRAC = 0.35  # how much of the half width the flat crest of the locking cam takes


def _ceil_step(value: float, step: float) -> float:
    """``value`` rounded up to a multiple of ``step``, for a slider limit."""
    return round(math.ceil(value / step - 1e-9) * step, 6)


def _neck_width(params: TSlotQuarterTurnLugParams, profile: TSlotProfileParams) -> float:
    return max(2.5, profile.slot_opening - 2.0 * params.width_clearance)


def _neck_length(params: TSlotQuarterTurnLugParams, profile: TSlotProfileParams) -> float:
    return max(1.0, profile.effective_lip_depth + params.neck_clearance)


def _max_head_thickness(params: TSlotQuarterTurnLugParams, profile: TSlotProfileParams | None = None) -> float:
    active = profile if profile is not None else params.profile
    return max(1.5, active.slot_depth - _neck_length(params, active) - params.floor_clearance)


def _head_thickness(params: TSlotQuarterTurnLugParams, profile: TSlotProfileParams) -> float:
    max_head_t = _max_head_thickness(params, profile)
    return min(params.head_thickness, max_head_t) if params.head_thickness is not None else max_head_t


def _max_cam_ramp(params: TSlotQuarterTurnLugParams, profile: TSlotProfileParams | None = None) -> float:
    """The tallest locking cam that fits.

    Its slope is capped at ~8° (tan 8° ≈ 0.14 < plastic/aluminum μ) so that it self-locks. Without a stop
    the lug rests on a flat crest, so the ramp only eases entry and can be steeper.
    """
    active = profile if profile is not None else params.profile
    half_w = _neck_width(params, active) / 2.0
    ramp_limit = half_w * (2.0 - _LAND_FRAC) * 0.14 if params.rotation_stop else half_w * (1.0 - _LAND_FRAC) * 0.25
    return min(
        ramp_limit,
        max(0.0, (_neck_length(params, active) - 0.6) * 2.0),
        active.lip_thickness * 0.7,
        _head_thickness(params, active) * 0.6,
    )


def _max_lead_in_chamfer(params: TSlotQuarterTurnLugParams, profile: TSlotProfileParams | None = None) -> float:
    active = profile if profile is not None else params.profile
    return min(_head_thickness(params, active) * 0.25, _neck_width(params, active) * 0.15)


def min_z_top_for_vertical_dovetail(
    params: TSlotQuarterTurnLugParams, profile: TSlotProfileParams, *, depth: float = 2.2
) -> float:
    """Minimum ceiling height ``z_top`` needed above the slot center for a 45°-stopped dovetail."""
    neck_w = _neck_width(params, profile)
    tol_z_45 = params.dovetail_clearance * math.sqrt(2.0)
    neck_overlap = min(1.5, depth * 0.5)
    return neck_w / 2.0 + tol_z_45 + neck_overlap + 1.85


def lug_profile_compatible(profile: TSlotProfileParams, lug: TSlotQuarterTurnLugParams) -> str | None:
    """Return a reason if ``profile`` cannot physically take a quarter-turn lug, else ``None``."""
    if profile.slot_opening - 2.0 * lug.width_clearance < 2.5:
        return f"Slot opening ({profile.slot_opening:g} mm) too narrow for lug neck"
    if profile.slot_depth - _neck_length(lug, profile) - lug.floor_clearance < 1.5:
        return f"Slot depth ({profile.slot_depth:g} mm) too shallow for lug head"
    if (profile.slot_inner_width - 2.0 * lug.cavity_clearance) - profile.slot_opening < 2.0:
        return f"Slot cavity ({profile.slot_inner_width:g} mm) too narrow to lock"
    return None


def _standalone_profile_compatible(profile: TSlotProfileParams, p: TSlotQuarterTurnLugParams) -> str | None:
    reason = lug_profile_compatible(profile, p)
    if reason is not None:
        return reason
    if not p.test_plug and p.dovetail_entry == "bottom":
        max_z_top = profile.profile_width / 2.0 - 3.0
        min_z_top = min_z_top_for_vertical_dovetail(p, profile, depth=2.2)
        if max_z_top <= min_z_top:
            return f"Too narrow ({profile.profile_width:g} mm) for vertical dovetail"
    return None


@dataclass
class TSlotQuarterTurnLugParams:
    """How the lug fits the slot and its dovetail."""

    profile: TSlotProfileParams = group(
        TSlotProfileParams, preset="15_series", compatible=_standalone_profile_compatible
    )
    test_plug: bool = param(
        False, label="Test Plug", description="Swap the dovetail for a thumb grip, to check the fit in your extrusion"
    )
    test_label: str | None = param(
        None,
        label="Test Plug Marking",
        description="Text on the grip, with / between lines; Auto marks the fit settings and blank leaves it off",
        when={"test_plug": True},
    )
    dovetail_entry: Literal["side", "bottom"] = param(
        "side",
        label="Dovetail Entry",
        description="Where the lug slides into the part it holds: from the side or from below",
        when={"test_plug": False},
    )
    width_clearance: float = param(
        0.25,
        label="Slot Width Clearance",
        description="Gap on each side of the neck; raise it if the lug will not drop in",
        unit="mm",
        min=0.05,
        max=lambda p: max(0.05, min(0.8, _floor_step((p.profile.slot_opening - 2.5) / 2.0, 0.05))),
        step=0.05,
    )
    cavity_clearance: float = param(
        0.2,
        label="Sweep Clearance",
        description="Gap at the rounded corners; raise it if they rub during the turn",
        unit="mm",
        min=0.05,
        max=1.0,
        step=0.05,
    )
    neck_clearance: float = param(
        0.05,
        label="Neck Length Offset",
        description="Raise it if the lug is too tight to turn; lower it if it is loose once locked",
        unit="mm",
        min=lambda p: max(-0.2, _ceil_step(1.0 - p.profile.effective_lip_depth, 0.05)),
        max=0.8,
        step=0.05,
    )
    cam_ramp: float = param(
        0.6,
        label="Locking Cam Ramp",
        description="Raise it if the lug turns back too easily once locked; 0 makes a flat face",
        unit="mm",
        min=0.0,
        max=lambda p: max(0.0, _floor_step(_max_cam_ramp(p), 0.05)),
        step=0.05,
    )
    head_thickness: float | None = param(
        None,
        label="T-Head Depth Override",
        description="Auto fills the slot down to its floor",
        unit="mm",
        min=1.5,
        max=lambda p: max(1.5, _floor_step(_max_head_thickness(p), 0.1)),
        step=0.1,
    )
    floor_clearance: float = param(
        0.25,
        label="Slot Floor Clearance",
        description="Smallest gap between the lug and the slot floor",
        unit="mm",
        min=0.05,
        max=lambda p: max(0.05, min(2.0, _floor_step(p.profile.slot_depth - _neck_length(p, p.profile) - 1.5, 0.05))),
        step=0.05,
        when=lambda p: p.head_thickness is None,
    )
    rotation_stop: bool = param(True, label="90° Rotation Stop", description="Square corners that stop the turn at 90°")
    turn_direction: Literal["clockwise", "counterclockwise"] = param(
        "clockwise",
        label="Lock Turn Direction",
        description="Direction to lock, seen from outside the extrusion",
        when={"rotation_stop": True},
    )
    stop_clearance: float = param(
        0.05,
        label="Stop Clearance",
        description="Raise it if the lug stops before 90°; lower it if it turns too far",
        unit="mm",
        min=-0.2,
        max=lambda p: p.cavity_clearance,
        step=0.05,
        when={"rotation_stop": True},
    )
    lead_in_chamfer: float = param(
        0.5,
        label="Back Lead-In Chamfer",
        description="Chamfer on the back face of the T-head for smooth drop-in insertion",
        unit="mm",
        min=0.0,
        max=lambda p: max(0.0, _floor_step(_max_lead_in_chamfer(p), 0.1)),
        step=0.1,
    )
    dovetail_clearance: float = param(
        0.15,
        label="Dovetail Fit Clearance",
        description="Gap on each side of the host's dovetail socket; raise it if the lug will not slide in",
        unit="mm",
        min=0.05,
        max=0.5,
        step=0.05,
        when={"test_plug": False},
    )


@dataclass(frozen=True)
class DovetailSpec:
    """Computed sliding-dovetail geometry shared by a lug tenon and its parent socket."""

    slide_axis: Literal["Z", "Y"]
    neck_w: float
    depth: float
    flare: float
    clearance: float
    # Used when slide_axis == "Z" (45°-stopped bottom-entry half-dovetail):
    z_bottom: float = 0.0
    z_back: float = 0.0
    # Used when slide_axis == "Y" (side-entry symmetric dovetail):
    open_y_extent: float = 0.0
    open_side: Literal["-Y", "+Y"] = "-Y"


def compute_dovetail_spec(
    params: TSlotQuarterTurnLugParams,
    profile: TSlotProfileParams,
    *,
    slide_axis: Literal["Z", "Y"],
    max_depth: float = 4.2,
    max_flare: float = 3.2,
    z_bottom: float = -10.0,
    max_z_top: float = 12.0,
    open_y_extent: float = 14.0,
    open_side: Literal["-Y", "+Y"] = "-Y",
) -> DovetailSpec:
    """Compute validated dovetail dimensions for either upright (``Z``) or side-printed (``Y``) hosts."""
    neck_w = _neck_width(params, profile)
    tol = params.dovetail_clearance
    depth = max(2.2, min(4.2, max_depth))

    if slide_axis == "Z":
        tol_z_45 = tol * math.sqrt(2.0)
        # Keep the 45° roof clear above the neck even on narrow extrusions by trimming depth if needed.
        max_overlap = max_z_top - tol_z_45 - 1.5 - (neck_w / 2.0 + 0.35)
        if max_overlap < 1.5 and max_overlap >= 1.1:
            depth = min(depth, max(2.2, max_overlap * 2.0))
        flare = max(1.0, min(3.2, depth * 0.75, max_flare))
        max_z_back = max_z_top - depth - tol_z_45 - 1.5
        z_back = min(max_z_back, max(neck_w / 2.0 + 1.0, 5.2))
        neck_overlap = min(1.5, depth * 0.5)
        if z_back + (depth - neck_overlap) <= neck_w / 2.0 + 0.3:
            raise ValueError("Insufficient ceiling height above the lug neck for a 45°-stopped dovetail.")
        return DovetailSpec(
            slide_axis="Z", neck_w=neck_w, depth=depth, flare=flare, clearance=tol, z_bottom=z_bottom, z_back=z_back
        )

    flare = max(1.0, min(3.2, depth * 0.75, max_flare))
    return DovetailSpec(
        slide_axis="Y",
        neck_w=neck_w,
        depth=depth,
        flare=flare,
        clearance=tol,
        open_y_extent=open_y_extent,
        open_side=open_side,
    )


def create_lug_dovetail_socket(spec: DovetailSpec, *, sweep_width: float = 60.0) -> Part:
    """Build the matching dovetail socket cutter (subtract from host via ``Mode.SUBTRACT``)."""
    tol = spec.clearance
    slope = spec.flare / spec.depth
    tol_slope = tol * math.hypot(spec.depth, spec.flare) / spec.depth
    x_open = -0.5
    x_back = spec.depth + tol

    if spec.slide_axis == "Z":
        tol_z_45 = tol * math.sqrt(2.0)
        y0 = -spec.neck_w / 2.0 - tol
        y1_nom = spec.neck_w / 2.0
        y_open_top = y1_nom + tol_slope + slope * x_open
        y_back_top = y1_nom + tol_slope + slope * x_back
        z_roof_open = spec.z_back + tol_z_45 + (spec.depth - x_open)
        z_roof_back = spec.z_back + tol_z_45 + (spec.depth - x_back)
        z_sock_min = spec.z_bottom - 0.5

        with BuildPart() as cutter:
            with BuildSketch(Plane.XY.offset(z_sock_min)):
                Polygon((x_open, y0), (x_back, y0), (x_back, y_back_top), (x_open, y_open_top), align=Align.NONE)
            extrude(amount=(z_roof_open - z_sock_min) + 1.0)
            with BuildSketch(Plane.XZ):
                Polygon(
                    (x_open - 0.5, z_sock_min - 0.5),
                    (x_back + 0.5, z_sock_min - 0.5),
                    (x_back + 0.5, z_roof_back - 0.5),
                    (x_open - 0.5, z_roof_open + 0.5),
                    align=Align.NONE,
                )
            extrude(amount=sweep_width, both=True, mode=Mode.INTERSECT)
        return cutter.part

    # slide_axis == "Y": symmetric 60° dovetail in Plane.XZ extruded along Y from open side to stop wall.
    z_nom = spec.neck_w / 2.0
    z_open = z_nom + tol_slope + slope * x_open
    z_back = z_nom + tol_slope + slope * x_back
    if spec.open_side == "-Y":
        y_start = -(spec.open_y_extent / 2.0 + 0.5)
        y_end = spec.neck_w / 2.0 + tol
    else:
        y_start = -(spec.neck_w / 2.0 + tol)
        y_end = spec.open_y_extent / 2.0 + 0.5

    # Note: Plane.XZ has normal (0, -1, 0), so Plane.XZ.offset(-y) sits at world Y = y,
    # and extrude(amount=-length) sweeps toward +Y.
    with BuildPart() as cutter:
        with BuildSketch(Plane.XZ.offset(-y_start)):
            Polygon((x_open, -z_open), (x_back, -z_back), (x_back, z_back), (x_open, z_open), align=Align.NONE)
        extrude(amount=-(y_end - y_start))
    return cutter.part


def _build_dovetail_tenon(spec: DovetailSpec) -> Part:
    """Build the integral dovetail tenon on +X matching ``spec``."""
    if spec.slide_axis == "Z":
        y0 = -spec.neck_w / 2.0
        y1 = spec.neck_w / 2.0
        y2 = spec.neck_w / 2.0 + spec.flare
        z_front = spec.z_back + spec.depth
        z_back = spec.z_back

        with BuildPart() as tenon:
            with BuildSketch(Plane.XY.offset(spec.z_bottom)):
                Polygon((0.0, y0), (spec.depth, y0), (spec.depth, y2), (0.0, y1), align=Align.NONE)
            extrude(amount=(z_front - spec.z_bottom) + 1.0)
            with BuildSketch(Plane.XZ):
                Polygon(
                    (-0.5, spec.z_bottom - 0.5),
                    (spec.depth + 0.5, spec.z_bottom - 0.5),
                    (spec.depth + 0.5, z_back - 0.5),
                    (-0.5, z_front + 0.5),
                    align=Align.NONE,
                )
            extrude(amount=spec.neck_w + spec.flare + 2.0, both=True, mode=Mode.INTERSECT)
        return tenon.part

    # slide_axis == "Y": full symmetric dovetail in Plane.XZ with uniform thickness neck_w along Y.
    z_mouth = spec.neck_w / 2.0
    z_back = z_mouth + spec.flare
    with BuildPart() as tenon:
        with BuildSketch(Plane.XZ):
            Polygon((0.0, -z_mouth), (spec.depth, -z_back), (spec.depth, z_back), (0.0, z_mouth), align=Align.NONE)
        extrude(amount=spec.neck_w / 2.0, both=True)
    return tenon.part


def orient_lug_for_print(lug_part: Part, spec: DovetailSpec) -> Part:
    """Lay any dovetail lug insert flat on its -Y face at Z=0 for zero-support printing."""
    flat = Pos(0, 0, spec.neck_w / 2.0) * Rot(90, 0, 0) * lug_part
    flat.label = "Quarter-Turn Lug Insert"
    return flat


def _draw_head_profile(
    plane: Plane,
    *,
    width: float,
    cavity_width: float,
    sweep_clearance: float,
    stop_clearance: float,
    rotation_stop: bool,
    turn_direction: Literal["clockwise", "counterclockwise"] = "clockwise",
) -> BuildSketch:
    """Draw one T-head cross-section in local 2D sketch coordinates.

    Local X is the head width (it passes through the slot opening) and local Y is
    its length (it spans the cavity once locked). The sweep quadrants follow an arc
    centred on the turn axis, so they clear the cavity walls by ``sweep_clearance``
    through the whole turn. The stop quadrants are square out to ``stop_clearance``
    from the walls: every point in them is farthest across the cavity exactly at
    90°, so they bear on the walls at 90° instead of after rotating through the
    clearance gap.
    """
    half_w = width / 2.0
    r_sweep = max(half_w + 0.05, cavity_width / 2.0 - sweep_clearance)
    v_stop = max(r_sweep, cavity_width / 2.0 - stop_clearance)
    step = v_stop - r_sweep

    # Inside BuildSketch(Plane.YZ), local +X = world +Y (right) and local +Y = world +Z (up)
    # when viewed from +X toward -X. Clockwise-to-lock sweeps the top-right/bottom-left
    # quadrants and stops on the top-left/bottom-right quadrants.
    stop_sign = -1.0 if turn_direction == "clockwise" else 1.0

    with BuildSketch(plane) as sk:
        Circle(r_sweep)
        Rectangle(width, 2.0 * r_sweep, mode=Mode.INTERSECT)
        if rotation_stop:
            ramp = min(max(step, 0.0), half_w * 0.5)
            for end in (1.0, -1.0):
                u = stop_sign * end
                if step > 0.01:
                    # 45° ramp up from the sweep arc keeps the end face free of slivers.
                    pts = [
                        (0.0, 0.0),
                        (0.0, end * r_sweep),
                        (u * ramp, end * (r_sweep + ramp)),
                        (u * half_w, end * v_stop),
                        (u * half_w, 0.0),
                    ]
                else:
                    pts = [(0.0, 0.0), (0.0, end * v_stop), (u * half_w, end * v_stop), (u * half_w, 0.0)]
                Polygon(*pts, align=Align.NONE)
    return sk


def _standalone_transform(params: TSlotQuarterTurnLugParams) -> Location:
    """Lay the standalone lug flat on Z=0 for support-free, maximum-strength printing."""
    neck_w = _neck_width(params, params.profile)
    return Pos(0, 0, neck_w / 2.0) * Rot(90, 0, 0)


def _head_section_depths(
    params: TSlotQuarterTurnLugParams,
) -> tuple[float, float, float, float, float, float, list[float]]:
    """Compute head-section sampling depths shared by ``create_lug_body`` and ``lug_min_z``."""
    profile = params.profile
    neck_len = _neck_length(params, profile)
    back_depth = neck_len + _head_thickness(params, profile)

    max_cam = min(params.cam_ramp, _max_cam_ramp(params, profile))
    cam_rise = max_cam * 0.5 if max_cam > 0.04 else 0.0
    cam_entry = max_cam * 0.5 if max_cam > 0.04 else 0.0
    d_front = neck_len - cam_rise
    d_entry = neck_len + cam_entry

    g = compute_slot_geometry(profile)
    d_back = g.half - g.x_lip_back
    d_web = g.half - g.x_web_end
    t_floor = g.r_floor * math.tan(g.turn_floor / 2.0) if g.r_floor > 0.15 else 0.0
    d_tan_floor = g.depth - t_floor * math.sin(g.turn_floor)

    cand: list[float] = []
    if cam_rise > 0.0:
        cand.append(neck_len)
    if g.r_cav > 0.15:
        cand.extend([d_back + 0.4 * g.r_cav, d_back + g.r_cav])
    if g.has_side_wall:
        if g.r_web > 0.15:
            alpha = math.atan2(g.diag_dy, g.diag_dx)
            t_web = g.r_web * math.tan(alpha / 2.0)
            d_ws = d_web - t_web
            d_we = d_web + t_web * math.cos(alpha)
            cand.extend([d_ws, (d_ws + d_we) / 2.0, d_we])
        else:
            cand.append(d_web)
    if g.r_floor > 0.15:
        cand.append(d_tan_floor)
        arc_span = back_depth - d_tan_floor
        if arc_span > 0.6:
            steps = max(2, min(4, math.ceil(arc_span / 0.8)))
            for i in range(1, steps):
                cand.append(d_tan_floor + arc_span * (i / steps))
    cand.sort()

    lead_in = min(params.lead_in_chamfer, _max_lead_in_chamfer(params, profile))
    body_end = back_depth - lead_in if lead_in > 0.05 else back_depth

    depths = [d_front]
    for d in cand:
        if depths[-1] + 0.25 < d < body_end - 0.25:
            depths.append(d)
    depths.append(body_end)
    return neck_len, back_depth, cam_rise, d_front, d_entry, lead_in, depths


def lug_min_z(params: TSlotQuarterTurnLugParams, dovetail: DovetailSpec | None = None) -> float:
    """Lowest Z coordinate of the canonical lug (and optional dovetail tenon) around Z = 0."""
    profile = params.profile
    neck_w = _neck_width(params, profile)
    neck_len, _, _, _, _, _, depths = _head_section_depths(params)
    g = compute_slot_geometry(profile)
    max_z = neck_w / 2.0
    for d in depths:
        cav_w = cavity_width_at_depth(profile, max(d, neck_len), geom=g)
        sec_w = min(neck_w, max(1.5, cav_w - 2.0 * max(0.0, params.stop_clearance) - 0.15))
        r_sweep = max(sec_w / 2.0 + 0.05, cav_w / 2.0 - params.cavity_clearance)
        v_stop = max(r_sweep, cav_w / 2.0 - params.stop_clearance) if params.rotation_stop else r_sweep
        max_z = max(max_z, v_stop)
    min_z = -max_z
    if dovetail is not None:
        if dovetail.slide_axis == "Z":
            min_z = min(min_z, dovetail.z_bottom)
        else:
            min_z = min(min_z, -(dovetail.neck_w / 2.0 + dovetail.flare))
    return min_z


def create_lug_body(params: TSlotQuarterTurnLugParams, *, overlap: float = 1.5) -> Part:
    """Build the lug without a dovetail, for a host that has it built in.

    The host's mounting face is at X=0 with the head along -X, and the neck reaches ``overlap``
    into the host so that they join as one solid. The wings run along Z, so to print without
    supports the host must lie on its -Y side, flush with the lug's.
    """
    profile = params.profile
    neck_w = _neck_width(params, profile)
    half_w = neck_w / 2.0
    neck_len, back_depth, cam_rise, d_front, d_entry, lead_in, depths = _head_section_depths(params)
    body_end = depths[-1]
    g = compute_slot_geometry(profile)

    def section(depth: float, *, inset: float = 0.0, cavity_width_override: float | None = None):
        cav_w = (
            cavity_width_override
            if cavity_width_override is not None
            else cavity_width_at_depth(profile, max(depth, neck_len), geom=g) - 2.0 * inset
        )
        sec_w = min(neck_w - 2.0 * inset, max(1.5, cav_w - 2.0 * max(0.0, params.stop_clearance) - 0.15))
        return _draw_head_profile(
            Plane.YZ.offset(-depth),
            width=sec_w,
            cavity_width=cav_w,
            sweep_clearance=params.cavity_clearance,
            stop_clearance=params.stop_clearance,
            rotation_stop=params.rotation_stop,
            turn_direction=params.turn_direction,
        ).sketch

    with BuildPart() as lug:
        for d0, d1 in itertools.pairwise(depths):
            loft([section(d0), section(d1)], ruled=True)
        if lead_in > 0.05:
            w_prev = cavity_width_at_depth(profile, body_end, geom=g) - 2.0 * lead_in
            w_back = cavity_width_at_depth(profile, back_depth, geom=g) - 2.0 * min(lead_in, 0.2)
            loft(
                [section(body_end), section(back_depth, inset=lead_in, cavity_width_override=min(w_prev, w_back))],
                ruled=True,
            )

        # Carve the axial locking wedge onto the front bearing face before fusing the round neck.
        # The wings also fall away toward their tips by the cam's rise. The tips reach the lips
        # first, so without this the pinch peaks near 45° and the rest of the turn adds nothing.
        # With it, the highest area slides under the lips last and the lug tightens up to 90°.
        if cam_rise > 0.0:
            z_seat = profile.slot_opening / 2.0 + g.r_tip
            z_tip = max(z_seat + 1.0, profile.slot_inner_width / 2.0 - params.cavity_clearance)
            z_end = z_tip + 3.0
            tip_drop = cam_rise * (z_end - z_seat) / (z_tip - z_seat)
            y_out = half_w + 1.0

            def cam_cutter(plane: Plane, stop_side: float, drop: float) -> Sketch:
                if params.rotation_stop:
                    face = [(-y_out, d_entry), (-half_w, d_entry), (half_w * (1.0 - _LAND_FRAC), d_front)]
                    face.append((y_out, d_front))
                else:
                    y_land = half_w * _LAND_FRAC
                    face = [(-y_out, d_entry), (-half_w, d_entry), (-y_land, d_front)]
                    face += [(y_land, d_front), (half_w, d_entry), (y_out, d_entry)]
                pts = [(-(depth + drop), stop_side * y) for y, depth in face]
                pts += [(-d_front + 1.0, stop_side * y_out), (-d_front + 1.0, -stop_side * y_out)]
                with BuildSketch(plane) as sk:
                    Polygon(*pts, align=Align.NONE)
                return sk.sketch

            stop_sign = -1.0 if params.turn_direction == "clockwise" else 1.0
            for end in (1.0, -1.0):
                side = stop_sign * end
                seat = Plane.XY.offset(end * z_seat)
                extrude(cam_cutter(Plane.XY, side, 0.0), amount=end * z_seat, mode=Mode.SUBTRACT)
                loft(
                    [cam_cutter(seat, side, 0.0), cam_cutter(Plane.XY.offset(end * z_end), side, tip_drop)],
                    ruled=True,
                    mode=Mode.SUBTRACT,
                )

        with BuildSketch(Plane.YZ.offset(overlap)):
            Circle(neck_w / 2.0)
        extrude(amount=-(d_entry + 0.8 + overlap))

    return lug.part


def _format_clearance_short(val: float, *, signed: bool = False) -> str:
    """Format a small mm clearance compactly for debossed text (e.g. .25, +.05, -.05, 0)."""
    if abs(val) < 1e-4:
        return "0"
    sign = "-" if val < 0 else ("+" if signed else "")
    mag = abs(val)
    text = f"{mag:.2f}".rstrip("0") if mag >= 1.0 else f"{mag:.2f}".lstrip("0")
    if text.endswith("."):
        text += "0"
    return f"{sign}{text}"


def _resolve_test_label_lines(params: TSlotQuarterTurnLugParams) -> list[str]:
    """Return 0–3 compact lines to deboss onto the standalone test plug handle.

    Auto marks the three settings that change the fit, each with a letter: ``W``
    width clearance (drop-in and neck wobble), ``S`` stop clearance (lock angle),
    and ``N`` neck offset (axial clamp). Sweep clearance only sets the gap during
    the turn, so it is left off. ``S`` is dropped when there is no rotation stop.
    """
    if params.test_label is not None:
        raw = params.test_label.strip()
        if not raw:
            return []
        return [line.strip() for line in raw.replace("/", "\n").splitlines() if line.strip()][:3]

    lines = [f"W{_format_clearance_short(params.width_clearance)}"]
    if params.rotation_stop:
        lines.append(f"S{_format_clearance_short(params.stop_clearance, signed=True)}")
    lines.append(f"N{_format_clearance_short(params.neck_clearance, signed=True)}")
    return lines


def create(params: TSlotQuarterTurnLugParams, *, dovetail: DovetailSpec | None = None) -> Part:
    """Build a quarter-turn T-lug for ``params.profile``: standalone, or a host part's insert.

    - Without ``dovetail`` (standalone): builds the ``test_plug``, or a lug with the ``dovetail_entry``
      dovetail, laid flat on ``Z = 0`` for support-free printing.
    - With ``dovetail`` (embedded in a host such as a hook or panel block): returns the
      canonical lug fused with its integral dovetail tenon along ``+X`` (call
      ``orient_lug_for_print`` to lay flat). A host binds the lug's profile to its own
      (``group(TSlotQuarterTurnLugParams, bind={"profile": "profile"})``), so both match.
    """
    active_profile = params.profile

    if dovetail is not None:
        tenon = _build_dovetail_tenon(dovetail)
        lug_part = create_lug_body(params, overlap=min(1.5, dovetail.depth * 0.5))
        with BuildPart() as insert_part:
            insert(tenon)
            insert(lug_part)
        out = insert_part.part
        out.label = "Quarter-Turn Lug Insert"
        return out

    if not params.test_plug and params.dovetail_entry == "bottom":
        neck_w = _neck_width(params, active_profile)
        lug_half_z = max(neck_w + 1.2, active_profile.slot_inner_width - 2.0 * params.cavity_clearance) / 2.0
        dt = compute_dovetail_spec(
            params,
            active_profile,
            slide_axis="Z",
            z_bottom=-lug_half_z,
            max_z_top=active_profile.profile_width / 2.0 - 3.0,
        )
        return orient_lug_for_print(create(params, dovetail=dt), dt)

    if not params.test_plug:
        dt = compute_dovetail_spec(params, active_profile, slide_axis="Y")
        return orient_lug_for_print(create(params, dovetail=dt), dt)

    neck_w = _neck_width(params, active_profile)
    paddle_len = 18.0
    paddle_w = 20.0
    lug_part = create_lug_body(params, overlap=1.0)
    with BuildPart() as plug:
        with Locations((0, 0, 0)):
            Box(paddle_len, neck_w, paddle_w, align=(Align.MIN, Align.CENTER, Align.CENTER))
        outer_corners = [e for e in plug.edges().filter_by(Axis.Y) if e.center().X > 1.0]
        if outer_corners:
            fillet(outer_corners, radius=2.0)
        insert(lug_part)

    plug_part = _standalone_transform(params) * plug.part

    # Deboss clearance text on the top face (Z = neck_w) of the thumb-turn paddle.
    label_lines = _resolve_test_label_lines(params)
    if label_lines:
        deboss_depth = min(0.6, neck_w * 0.15)
        n = len(label_lines)
        max_chars = max(len(line) for line in label_lines)
        pitch = (paddle_w - 4.0) / n
        font_sz = min(8.0 if n == 1 else pitch * 0.85, (paddle_len - 4.0) / max(1.0, max_chars * 0.6))
        y_positions = [pitch * ((n - 1) / 2.0 - i) for i in range(n)]

        with BuildPart() as marked:
            insert(plug_part)
            with BuildSketch(Plane.XY.offset(neck_w)):
                for line, y_pos in zip(label_lines, y_positions):
                    with Locations((paddle_len / 2.0, y_pos)):
                        Text(
                            line,
                            font_size=max(3.5, font_sz),
                            font_style=FontStyle.BOLD,
                            align=(Align.CENTER, Align.CENTER),
                        )
            extrude(amount=-deboss_depth, mode=Mode.SUBTRACT)
        plug_part = marked.part

    plug_part.label = "Quarter-Turn Lug (Test Plug)"
    return plug_part


def reference(params: TSlotQuarterTurnLugParams) -> Part:
    """Context T-slot extrusion bar for standalone preview."""
    canonical_bar = (
        Pos(-params.profile.profile_width / 2.0, 0, 0) * Rot(90, 0, 0) * reference_extrusion(params.profile, 50.0)
    )
    ref_bar = _standalone_transform(params) * canonical_bar
    ref_bar.label = "Reference Extrusion"
    return ref_bar


def export_filename(params: TSlotQuarterTurnLugParams) -> str:
    style = "test_plug" if params.test_plug else f"{params.dovetail_entry}_dovetail"
    mode = f"stop{params.stop_clearance:g}mm" if params.rotation_stop else "bi"
    return f"tslot_quarter_turn_lug_{params.profile.profile_width:g}mm_{style}_c{params.width_clearance:g}mm_{mode}"


if __name__ == "__main__":
    from slidercad import main

    main()
