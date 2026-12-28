"""Quarter-turn or snap-in cable clip, zip-tie saddle, and flush slot cover for T-slot extrusions."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from build123d import (
    Align,
    Axis,
    Box,
    BuildLine,
    BuildPart,
    BuildSketch,
    CenterArc,
    Edge,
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
    make_face,
)
from slidercad import export_layout, group, param, register_libraries

register_libraries(__file__)
from components.tslot_extrusion import reference_extrusion
from components.tslot_quarter_turn_lug import (
    DovetailSpec,
    TSlotQuarterTurnLugParams,
    compute_dovetail_spec,
    create as create_tslot_quarter_turn_lug,
    create_lug_dovetail_socket,
    lug_min_z,
    lug_profile_compatible,
    orient_lug_for_print,
)
from helpers.tslot import _floor_step, cavity_width_at_depth, compute_slot_geometry, slot_center_offsets
from specs.tslot_profile import TSlotProfileParams

MODEL_NAME: str = "T-Slot Cable Clip"

_FLARE_END_DEG = 310.0  # where the mouth flares end: 40° past the narrowest point at 270°
_MIN_LEDGE = 0.6  # narrowest step between a ring and the plate's edge that can be rounded
_MIN_NOTCHED_LENGTH = 35.0  # shorter slot covers flex enough without relief notches


def _clip_profile_compatible(profile: TSlotProfileParams, p: TSlotCableClipParams) -> str | None:
    if p.clip.style != "slot_cover" and p.mount.mount_type == "quarter_turn":
        return lug_profile_compatible(profile, p.lug)
    if profile.slot_depth - profile.effective_lip_depth < 1.5:
        return f"Slot cavity too shallow ({profile.slot_depth:g} mm) for snap-in legs"
    return None


def _is_quarter_turn(p: TSlotCableClipParams) -> bool:
    return p.clip.style != "slot_cover" and p.mount.mount_type == "quarter_turn"


def _is_snap_in(p: TSlotCableClipParams) -> bool:
    return p.clip.style == "slot_cover" or p.mount.mount_type == "snap_in"


def _max_barb_depth(profile: TSlotProfileParams, mount: ClipMountParams) -> float:
    """The deepest snap barb that fits the cavity and still lets the legs flex through the slot."""
    g = compute_slot_geometry(profile)
    d_lip = profile.effective_lip_depth
    sample_d = d_lip + min(1.5, max(1.2, g.depth - d_lip) * 0.45)
    cavity_room = (cavity_width_at_depth(profile, sample_d, geom=g) - g.slot_open) / 2.0 - 0.3
    return min(max(0.25, cavity_room), max(0.3, _snap_leg_y_out(profile, mount) * 0.35))


def _snap_leg_y_out(profile: TSlotProfileParams, mount: ClipMountParams) -> float:
    """Distance from the slot centerline to the outer face of each snap leg's neck."""
    return max(1.0, compute_slot_geometry(profile).slot_open / 2.0 - mount.snap_clearance)


def _max_cover_overhang(profile: TSlotProfileParams) -> float:
    """The overhang at which a slot cover is almost as wide as the profile."""
    return max(0.0, (profile.profile_width - 1.0 - compute_slot_geometry(profile).slot_open) / 2.0)


def _min_clip_width(p: TSlotCableClipParams) -> float:
    """The shortest clip along the slot that holds the zip-tie passage and the lug's dovetail socket."""
    width = 0.0
    if p.clip.style == "zip_tie":
        width = p.clip.tie_width + 7.2  # 0.8 mm strap clearance and a 3.2 mm pier on each side
    if _is_quarter_turn(p):
        width = max(width, _lug_neck_width(p) + 4.5)
    return width


def _lug_neck_width(p: TSlotCableClipParams) -> float:
    return max(2.5, p.profile.slot_opening - 2.0 * p.lug.width_clearance)


def _max_edge_fillet(clip: ClipBodyParams) -> float:
    return clip.wall_thickness * 0.32


def _flare_radius(clip: ClipBodyParams) -> float:
    return max(1.0, clip.wall_thickness * 0.6)


def _max_opening_ratio(clip: ClipBodyParams) -> float:
    """The widest mouth whose flares still meet the ring at a workable angle (sine 0.95)."""
    r_in = clip.cable_diameter / 2.0
    neck = _flare_radius(clip) + clip.wall_thickness
    return (0.95 * (r_in + neck) - neck) / r_in


@dataclass
class ClipMountParams:
    """How the clip attaches to the extrusion."""

    mount_type: Literal["quarter_turn", "snap_in"] = param(
        "quarter_turn",
        label="Mount Type",
        description="Quarter-turn locks positively with a 2-piece lug; snap-in presses straight into the slot",
        when={"clip.style": ["c_clip", "zip_tie"]},
    )
    snap_clearance: float = param(
        0.1,
        label="Snap-In Slot Clearance",
        description="Gap per side between the snap legs and the slot opening; lower for a tighter fit",
        unit="mm",
        min=-0.1,
        max=0.5,
        step=0.05,
        when=_is_snap_in,
    )
    barb_depth: float = param(
        0.65,
        label="Snap Barb Engagement",
        description="How far each barbed leg hooks behind the slot lips",
        unit="mm",
        min=0.25,
        max=lambda p: min(1.5, _floor_step(_max_barb_depth(p.profile, p.mount), 0.05)),
        step=0.05,
        when=_is_snap_in,
    )
    neck_clearance: float = param(
        0.15,
        label="Snap Neck Clearance",
        description="Extra depth before the barb ramps out; raise if the clip will not click home",
        unit="mm",
        min=-0.1,
        max=0.8,
        step=0.05,
        when=_is_snap_in,
    )


@dataclass
class ClipBodyParams:
    """Cable clip, zip-tie saddle, or slot cover geometry."""

    style: Literal["c_clip", "zip_tie", "slot_cover"] = param(
        "c_clip",
        label="Clip Style",
        description="Open C-clip for snapping cables in, 4-way zip-tie saddle, or snap-in slot cover",
    )
    # --- C-clip parameters ---
    cable_diameter: float = param(
        8.0,
        label="Cable / Bundle Diameter",
        description="Inner diameter of each cable channel",
        unit="mm",
        min=3.0,
        max=60.0,
        step=0.5,
        when={"style": "c_clip"},
    )
    channel_count: int = param(
        1,
        label="Cable Channels",
        description="Number of side-by-side cable channels",
        min=1,
        max=6,
        step=1,
        when={"style": "c_clip"},
    )
    wall_thickness: float = param(
        2.4,
        label="Clip Wall Thickness",
        description="Thickness of the flexing C-clip arms",
        unit="mm",
        min=1.4,
        max=5.0,
        step=0.2,
        when={"style": "c_clip"},
    )
    opening_ratio: float = param(
        0.72,
        label="Mouth Opening Ratio",
        description="Entry gap as a fraction of cable diameter; lower holds tighter",
        min=0.5,
        max=lambda p: min(0.9, _floor_step(_max_opening_ratio(p.clip), 0.02)),
        step=0.02,
        when={"style": "c_clip"},
    )
    # --- Zip-tie saddle parameters ---
    tie_width: float = param(
        5.0,
        label="Zip-Tie Width",
        description="Width of the cable tie strap passing through the saddle",
        unit="mm",
        min=2.5,
        max=12.0,
        step=0.5,
        when={"style": "zip_tie"},
    )
    tie_thickness: float = param(
        1.8,
        label="Zip-Tie Thickness",
        description="Thickness clearance for the cable tie strap",
        unit="mm",
        min=1.0,
        max=4.0,
        step=0.2,
        when={"style": "zip_tie"},
    )
    # --- Shared clip width ---
    clip_width: float = param(
        14.0,
        label="Clip Width Along Slot",
        description="Width of the clip along the extrusion slot",
        unit="mm",
        min=lambda p: max(8.0, float(math.ceil(_min_clip_width(p) - 1e-9))),
        max=80.0,
        step=1.0,
        when={"style": ["c_clip", "zip_tie"]},
    )
    edge_fillet: float = param(
        0.7,
        label="Edge Smoothing",
        description="Rounds the outer top edges so cables slide in smoothly",
        unit="mm",
        min=0.0,
        max=lambda p: _floor_step(_max_edge_fillet(p.clip), 0.1),
        step=0.1,
        when={"style": "c_clip"},
    )
    # --- Slot cover parameters ---
    cover_length: float = param(
        80.0,
        label="Cover Length",
        description="Length of the snap-in channel cover along the extrusion",
        unit="mm",
        min=15.0,
        max=350.0,
        step=5.0,
        when={"style": "slot_cover"},
    )
    cover_thickness: float = param(
        1.6,
        label="Cover Face Thickness",
        description="Thickness of the flat cap sitting over the slot opening",
        unit="mm",
        min=1.0,
        max=4.0,
        step=0.2,
        when={"style": "slot_cover"},
    )
    cover_overhang: float = param(
        1.5,
        label="Lip Overlap Per Side",
        description="How far the cover face overlaps the extrusion lips beyond the slot opening",
        unit="mm",
        min=0.0,
        max=lambda p: _floor_step(_max_cover_overhang(p.profile), 0.1),
        step=0.1,
        when={"style": "slot_cover"},
    )
    flex_notches: bool = param(
        True,
        label="Snap Relief Notches",
        description="Periodic gaps in the snap legs so long covers press in smoothly",
        when=lambda p: p.clip.style == "slot_cover" and p.clip.cover_length >= _MIN_NOTCHED_LENGTH,
    )


@dataclass
class TSlotCableClipParams:
    """Parameters for a T-slot cable clip or slot cover."""

    profile: TSlotProfileParams = group(TSlotProfileParams, preset="15_series", compatible=_clip_profile_compatible)
    clip: ClipBodyParams = group(ClipBodyParams)
    mount: ClipMountParams = group(ClipMountParams)
    lug: TSlotQuarterTurnLugParams = group(
        TSlotQuarterTurnLugParams,
        bind={"profile": "profile"},
        hide=("test_plug", "test_label", "dovetail_entry"),
        when=_is_quarter_turn,
    )


@dataclass(frozen=True)
class _Layout:
    dovetail: DovetailSpec | None
    clip_w: float
    base_t: float
    base_h: float
    z_lift: float  # raises the assembled parts so their lowest point is at Z=0


def _snap_leg_polygons(
    profile: TSlotProfileParams, mount: ClipMountParams, *, compact_depth: bool = False
) -> list[list[tuple[float, float]]]:
    """Return 2D polygons for the two barbed snap-in legs in (x_into_neg, y_across_slot).

    Mounting face is at X=0, legs extend along -X into the slot cavity. Every slope
    is <= 45° so the legs print support-free in both side-lying and flat-face orientations.
    """
    g = compute_slot_geometry(profile)
    d_lip = profile.effective_lip_depth
    d_avail = max(1.2, g.depth - d_lip)
    y_out = _snap_leg_y_out(profile, mount)
    barb = min(mount.barb_depth, _max_barb_depth(profile, mount))

    # Leave a central flex gap wide enough for both legs to deflect inward by `barb`.
    leg_w = max(0.85, min(2.2, y_out - (barb + 0.18)))
    y_in = max(0.35, y_out - leg_w)

    d_neck = max(0.8, d_lip + mount.neck_clearance)
    d_peak_start = d_neck + barb
    d_peak_end = d_peak_start + 0.3
    y_tip = max(y_in + 0.45, y_out - barb * 0.55)
    lead_run = max(0.6, (y_out + barb - y_tip) * 1.05)

    max_depth = d_lip + max(2.0, min(4.2, d_avail * 0.6)) if compact_depth else g.depth - 0.5
    d_tip = min(max_depth, d_peak_end + lead_run)
    # Clamp peak if the slot is very shallow (e.g. 15 mm metric).
    if d_peak_end >= d_tip - 0.35:
        d_peak_end = max(d_neck + 0.3, d_tip - 0.45)
        d_peak_start = max(d_neck + 0.15, d_peak_end - 0.2)

    polys: list[list[tuple[float, float]]] = []
    for sign in (-1.0, 1.0):
        pts = [
            (0.5, sign * y_in),
            (-d_tip, sign * y_in),
            (-d_tip, sign * y_tip),
            (-d_peak_end, sign * (y_out + barb)),
            (-d_peak_start, sign * (y_out + barb)),
            (-d_neck, sign * y_out),
            (0.5, sign * y_out),
        ]
        if sign < 0:
            pts.reverse()
        polys.append(pts)
    return polys


def _channel_pitch(clip: ClipBodyParams) -> float:
    """Center-to-center Y spacing between adjacent C-clip channels with jaw flex clearance."""
    r_out = clip.cable_diameter / 2.0 + clip.wall_thickness
    return 2.0 * r_out + max(2.2, clip.wall_thickness * 1.0)


def _flare_angle(clip: ClipBodyParams) -> float:
    """Angle in radians, from the mouth's axis, at which each flare leaves the ring."""
    r_in = clip.cable_diameter / 2.0
    neck = _flare_radius(clip) + clip.wall_thickness
    return math.asin((r_in * min(clip.opening_ratio, _max_opening_ratio(clip)) + neck) / (r_in + neck))


def _ring_half_height(clip: ClipBodyParams) -> float:
    """How far one C-ring reaches from its center across the slot, flare tips included."""
    wall = clip.wall_thickness
    r_out = clip.cable_diameter / 2.0 + wall
    r_f = _flare_radius(clip)
    tip_center = (r_out + r_f) * math.sin(_flare_angle(clip)) + (r_f + wall / 2.0) * math.sin(
        math.radians(_FLARE_END_DEG)
    )
    return max(r_out, tip_center + wall / 2.0)


def _layout(params: TSlotCableClipParams) -> _Layout:
    profile = params.profile
    clip = params.clip
    dovetail = None
    half_heights: list[float] = []  # how far each piece reaches below the slot centerline

    if clip.style == "slot_cover":
        overhang = min(clip.cover_overhang, _max_cover_overhang(profile))
        clip_w = clip.cover_length
        base_t = clip.cover_thickness
        base_h = compute_slot_geometry(profile).slot_open + 2.0 * overhang
    else:
        clip_w = max(clip.clip_width, _min_clip_width(params))
        if clip.style == "c_clip":
            channels_half = (clip.channel_count - 1) * _channel_pitch(clip) / 2.0
            half_heights.append(channels_half + _ring_half_height(clip))
            span_y = 2.0 * channels_half + clip.cable_diameter + 2.0 * clip.wall_thickness
            base_h = max(span_y, profile.slot_opening + 4.0)
            base_t = 3.0
        else:  # zip_tie
            base_h = max(clip.tie_width + 7.8, profile.slot_opening + 6.0)
            base_t = 3.2

        if _is_quarter_turn(params):
            neck_w = _lug_neck_width(params)
            base_t = 6.5
            base_h = max(base_h, neck_w + 8.0)
            dovetail = compute_dovetail_spec(
                params.lug,
                profile,
                slide_axis="Y",
                max_depth=3.8,
                max_flare=min(2.8, (base_h - neck_w) / 2.0 - 2.2),
                open_y_extent=clip_w,
                open_side="-Y",
            )
            half_heights.append(-lug_min_z(params.lug, dovetail))

    if _is_snap_in(params):
        half_heights.append(max(y for pts in _snap_leg_polygons(profile, params.mount) for _, y in pts))
    z_lift = max(base_h / 2.0, *half_heights)
    return _Layout(dovetail=dovetail, clip_w=clip_w, base_t=base_t, base_h=base_h, z_lift=z_lift)


def _print_transform(params: TSlotCableClipParams, lay: _Layout) -> Location:
    """Map canonical extrusion coordinates (X=0 face, Y=bar axis) into print coordinates."""
    if params.clip.style == "slot_cover":
        # The cap's outer face, at X = base_t, goes down on Z=0 with the bar axis along X.
        return Plane(origin=(lay.base_t, 0, 0), x_dir=(0, 1, 0), z_dir=(-1, 0, 0)).location.inverse()
    return Pos(0, 0, lay.clip_w / 2.0) * Rot(-90, 0, 0)


def _root_half_width(clip: ClipBodyParams) -> float:
    """Half the width of one C-ring where it meets the front of the backing plate."""
    r_in = clip.cable_diameter / 2.0
    return math.sqrt((r_in + clip.wall_thickness) ** 2 - r_in**2)


def _ledge(clip: ClipBodyParams, lay: _Layout) -> float:
    """Width of the step between the outermost ring and the edge of the backing plate."""
    return (lay.base_h - (clip.channel_count - 1) * _channel_pitch(clip)) / 2.0 - _root_half_width(clip)


def _root_radius(clip: ClipBodyParams, lay: _Layout) -> float:
    """Radius of the rounded corners where the C-rings meet the backing plate."""
    half_width = _root_half_width(clip)
    segments = [2.0 * half_width]
    if clip.channel_count > 1:
        segments.append(_channel_pitch(clip) - 2.0 * half_width)
    if (ledge := _ledge(clip, lay)) >= _MIN_LEDGE:
        segments.append(ledge)
    return min(1.2, min(segments) * 0.35, clip.wall_thickness * 0.5)


def _build_single_c_ring_face(clip: ClipBodyParams, *, x_c: float, y_c: float) -> BuildSketch:
    """Build one smooth C1-tangent flared C-ring face centered at (x_c, y_c) in Plane.XY."""
    r_in = clip.cable_diameter / 2.0
    wall = clip.wall_thickness
    r_out = r_in + wall
    r_f = _flare_radius(clip)
    ang_rad = _flare_angle(clip)
    ang_deg = math.degrees(ang_rad)

    # Upper flare center and lower flare center (mirror across y = y_c).
    cx_f = x_c + (r_out + r_f) * math.cos(ang_rad)
    dy_f = (r_out + r_f) * math.sin(ang_rad)
    cy_top = y_c + dy_f
    cy_bot = y_c - dy_f

    # Rounded tip centers at _FLARE_END_DEG (upper) and 360 - _FLARE_END_DEG (lower).
    r_f_mid = r_f + wall / 2.0
    tip_rad = math.radians(_FLARE_END_DEG)
    tip_top = (cx_f + r_f_mid * math.cos(tip_rad), cy_top + r_f_mid * math.sin(tip_rad))
    tip_bot = (cx_f + r_f_mid * math.cos(-tip_rad), cy_bot + r_f_mid * math.sin(-tip_rad))

    upper_start = 180.0 + ang_deg
    upper_sweep = _FLARE_END_DEG - upper_start
    lower_start = 180.0 - ang_deg
    lower_sweep = -(upper_sweep)

    with BuildSketch(Plane.XY) as sk:
        with BuildLine(Plane.XY):
            # Main inner and outer C-arcs.
            CenterArc((x_c, y_c), r_in, ang_deg, 360.0 - 2.0 * ang_deg)
            CenterArc((x_c, y_c), r_out, ang_deg, 360.0 - 2.0 * ang_deg)
            # Upper tangent reverse-curve funnel + semicircular tip.
            CenterArc((cx_f, cy_top), r_f + wall, upper_start, upper_sweep)
            CenterArc((cx_f, cy_top), r_f, upper_start, upper_sweep)
            CenterArc(tip_top, wall / 2.0, _FLARE_END_DEG, 180.0)
            # Lower tangent reverse-curve funnel + semicircular tip.
            CenterArc((cx_f, cy_bot), r_f + wall, lower_start, lower_sweep)
            CenterArc((cx_f, cy_bot), r_f, lower_start, lower_sweep)
            CenterArc(tip_bot, wall / 2.0, 180.0 - _FLARE_END_DEG, 180.0)
        make_face()
    return sk


def _build_c_clip_sketch(params: TSlotCableClipParams, lay: _Layout) -> BuildSketch:
    """Draw the unified 2D C-clip profile (and snap legs if snap_in) in Plane.XY."""
    clip = params.clip
    r_in = clip.cable_diameter / 2.0
    wall = clip.wall_thickness
    r_out = r_in + wall
    pitch = _channel_pitch(clip)
    centers_y = slot_center_offsets(clip.channel_count, pitch)
    # Place inner bore tangent to X = lay.base_t so the ring's back wall merges into the plate.
    x_c = lay.base_t + r_in

    with BuildSketch(Plane.XY) as sk:
        # Backing plate sitting at X ∈ [0, base_t].
        with Locations((lay.base_t / 2.0, 0.0)):
            Rectangle(lay.base_t, lay.base_h)

        # Smooth C-rings; clip anything extending behind X=0 on thin snap-in backing plates.
        with BuildSketch(Plane.XY, mode=Mode.PRIVATE) as rings_sk:
            for yc in centers_y:
                ring = _build_single_c_ring_face(clip, x_c=x_c, y_c=yc)
                insert(ring.sketch)
            with Locations((-(r_out + 5.0) / 2.0, 0.0)):
                Rectangle(r_out + 5.0, lay.base_h + 4.0 * r_out, mode=Mode.SUBTRACT)
        insert(rings_sk.sketch)

        # A small, thick ring leaves a ledge on the plate too narrow to round or fillet, so run the
        # plate's corner straight up to where it is tangent to the ring instead.
        if _ledge(clip, lay) < _MIN_LEDGE:
            root_dy = _root_half_width(clip)
            corner_dy = lay.base_h / 2.0 - centers_y[-1]
            to_corner = math.atan2(corner_dy, -r_in)
            to_tangent = to_corner - math.acos(min(1.0, r_out / math.hypot(r_in, corner_dy)))
            tangent = (x_c + r_out * math.cos(to_tangent), centers_y[-1] + r_out * math.sin(to_tangent))
            blend = [(lay.base_t, centers_y[-1] + root_dy), (lay.base_t, lay.base_h / 2.0), tangent]
            for side in (1.0, -1.0):
                Polygon(*[(x, side * y) for x, y in blend], align=Align.NONE)

        # Round every concave root corner where the rings meet X = base_t
        # so 3D edge smoothing succeeds cleanly and stress does not concentrate at the root.
        root_verts = [v for v in sk.vertices() if abs(v.X - lay.base_t) < 0.05 and abs(v.Y) < lay.base_h / 2.0 - 0.1]
        fillet(root_verts, radius=_root_radius(clip, lay))

        # Snap-in barbed legs on -X (added after root filleting so leg roots stay crisp).
        if params.mount.mount_type == "snap_in":
            for pts in _snap_leg_polygons(params.profile, params.mount):
                Polygon(*pts, align=Align.NONE)

    return sk


def _fillet_or_shrink(edges: list[Edge], radius: float) -> None:
    """Fillet ``edges``, a little smaller where an outline segment of almost ``radius`` defeats the CAD kernel."""
    for scale in (1.0, 0.9):
        try:
            fillet(edges, radius=radius * scale)
            return
        except ValueError:
            continue
    fillet(edges, radius=radius * 0.8)


def _build_clip_body(params: TSlotCableClipParams, lay: _Layout) -> Part:
    """Build a C-clip or 4-way zip-tie saddle lying flat on Z=0."""
    clip = params.clip
    xform = _print_transform(params, lay)

    with BuildPart() as body:
        if clip.style == "c_clip":
            sk = _build_c_clip_sketch(params, lay)
            with BuildSketch(Plane.XY):
                insert(sk.sketch)
            extrude(amount=lay.clip_w)
        else:  # zip_tie — 4-way saddle with both Y and Z tie passages, 2.4 mm max bridge
            tie_w = clip.tie_width + 0.8
            tie_t = clip.tie_thickness + 0.6
            bridge_t = 3.0
            saddle_h = lay.base_h
            z_lo = max(2.2, (lay.clip_w - tie_w) / 2.0)
            z_hi = lay.clip_w - z_lo

            # Backing plate (plus snap legs if snap_in) spanning full Z.
            with BuildSketch(Plane.XY) as base_sk:
                with Locations((lay.base_t / 2.0, 0.0)):
                    Rectangle(lay.base_t, saddle_h)
                if params.mount.mount_type == "snap_in":
                    for pts in _snap_leg_polygons(params.profile, params.mount):
                        Polygon(*pts, align=Align.NONE)
            extrude(base_sk.sketch, amount=lay.clip_w)

            # Outer bridge wall spanning full Z (rests directly on Z=0).
            x_bridge_0 = lay.base_t + tie_t
            with BuildSketch(Plane.XY) as wall_sk:
                with Locations((x_bridge_0 + bridge_t / 2.0, 0.0)):
                    Rectangle(bridge_t, saddle_h)
            extrude(wall_sk.sketch, amount=lay.clip_w)

            # Four corner piers connecting backing plate to outer bridge wall,
            # leaving a Z-passage (|Y| <= tie_w/2) AND a Y-passage (z_lo <= Z <= z_hi).
            pier_y = max(2.0, (saddle_h - tie_w) / 2.0)
            x_pier_c = lay.base_t + tie_t / 2.0
            for y_sign in (-1.0, 1.0):
                yc = y_sign * (saddle_h / 2.0 - pier_y / 2.0)
                with Locations((x_pier_c, yc, 0.0)):
                    Box(tie_t + 1.0, pier_y, z_lo, align=(Align.CENTER, Align.CENTER, Align.MIN))
                with Locations((x_pier_c, yc, z_hi)):
                    Box(tie_t + 1.0, pier_y, lay.clip_w - z_hi, align=(Align.CENTER, Align.CENTER, Align.MIN))

            # Slight bevel on the outer front corners (+X) of the saddle.
            outer_z_edges = [e for e in body.edges().filter_by(Axis.Z) if e.center().X > x_bridge_0 + bridge_t - 0.2]
            if outer_z_edges:
                chamfer(outer_z_edges, length=min(1.2, bridge_t * 0.45))

        # Edge smoothing on the top face (and light bed chamfer on Z=0 for quarter-turn c_clip).
        if clip.style == "c_clip" and clip.edge_fillet > 0.08:
            safe_f = min(clip.edge_fillet, _max_edge_fillet(clip))
            if params.mount.mount_type == "quarter_turn":
                _fillet_or_shrink(body.faces().sort_by(Axis.Z)[-1].outer_wire().edges(), safe_f)
                bot_c = min(safe_f * 0.5, 0.5, _root_radius(clip, lay) * 0.9)  # any larger fails at the ring roots
                if bot_c > 0.08:
                    chamfer(body.faces().sort_by(Axis.Z)[0].outer_wire().edges(), length=bot_c)
            else:
                top_edges = [e for e in body.faces().sort_by(Axis.Z)[-1].outer_wire().edges() if e.center().X > 0.05]
                if top_edges:
                    _fillet_or_shrink(top_edges, safe_f)

        # Quarter-turn dovetail socket on the mounting face (X=0).
        if params.mount.mount_type == "quarter_turn":
            assert lay.dovetail is not None
            socket = xform * create_lug_dovetail_socket(lay.dovetail)
            insert(socket, mode=Mode.SUBTRACT)

    part = body.part
    part.label = "Cable Clip" if clip.style == "c_clip" else "Zip-Tie Saddle"
    return part


def _build_slot_cover(params: TSlotCableClipParams, lay: _Layout) -> Part:
    """Build a flush snap-in T-slot cover lying flat on its outer cap face at Z=0."""
    clip = params.clip
    cover_len = lay.clip_w
    cover_t = lay.base_t
    cover_w = lay.base_h
    leg_polys = _snap_leg_polygons(params.profile, params.mount, compact_depth=True)

    # Rotate snap legs from (-X into slot, Y across slot) into Plane.YZ where
    # Z goes from cover_t upward into the slot (local X = Y across slot, local Y = Z height).
    with BuildPart() as cover:
        # Outer flat cover cap sitting on Z ∈ [0, cover_t], length along X.
        Box(cover_len, cover_w, cover_t, align=(Align.CENTER, Align.CENTER, Align.MIN))
        cap_chamfer = min(0.5, cover_t * 0.35, max(0.0, clip.cover_overhang * 0.4))
        if cap_chamfer > 0.08:
            bot_edges = [
                e for e in cover.faces().sort_by(Axis.Z)[0].edges() if abs(abs(e.center().Y) - cover_w / 2.0) < 0.05
            ]
            if bot_edges:
                chamfer(bot_edges, length=cap_chamfer)

        # Continuous barbed snap legs extruded along X from -cover_len/2 to +cover_len/2.
        with BuildSketch(Plane.YZ):
            for pts in leg_polys:
                # Map (x_neg, y_slot) -> (y_slot, cover_t - x_neg) in Plane.YZ (local X = Y, local Y = Z).
                yz_pts = [(y, cover_t - x) for x, y in pts]
                Polygon(*yz_pts, align=Align.NONE)
        extrude(amount=cover_len / 2.0, both=True)

        # Periodic relief notches along the legs so long covers flex and snap in effortlessly.
        if clip.flex_notches and cover_len >= _MIN_NOTCHED_LENGTH:
            segment = 22.0
            n_notches = max(1, int(cover_len // segment) - 1)
            notch_w = 2.0
            span = cover_len / (n_notches + 1)
            for i in range(1, n_notches + 1):
                nx = -cover_len / 2.0 + i * span
                with Locations((nx, 0.0, cover_t + 0.15)):
                    Box(notch_w, cover_w + 4.0, 20.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)

    part = cover.part
    part.label = "Slot Cover"
    return part


def create(params: TSlotCableClipParams) -> dict[str, Part]:
    """Build the clip, saddle or slot cover, and any quarter-turn lug, assembled with the lowest point at Z=0."""
    lay = _layout(params)
    lift = Pos(0, 0, lay.z_lift)
    in_place = lift * _print_transform(params, lay).inverse()
    if params.clip.style == "slot_cover":
        return {"Slot Cover": in_place * _build_slot_cover(params, lay)}

    name = "Clip" if params.clip.style == "c_clip" else "Saddle"
    parts = {name: in_place * _build_clip_body(params, lay)}
    if lay.dovetail is not None:
        parts["Lug"] = lift * create_tslot_quarter_turn_lug(params.lug, dovetail=lay.dovetail)
    return parts


@export_layout("3D print")
def print_flat(parts: dict[str, Part], params: TSlotCableClipParams) -> dict[str, Part]:
    """A clip or saddle on its side with any lug lying flat, or a slot cover on its outer face."""
    lay = _layout(params)
    lower = Pos(0, 0, -lay.z_lift)
    xform = _print_transform(params, lay) * lower
    return {
        name: orient_lug_for_print(lower * part, lay.dovetail) if name == "Lug" else xform * part
        for name, part in parts.items()
    }


def reference(params: TSlotCableClipParams) -> Part:
    """Context T-slot extrusion bar behind the cable clip or slot cover."""
    profile = params.profile
    lay = _layout(params)
    bar_len = max(60.0, lay.clip_w + 24.0)
    ref_bar = Pos(-profile.profile_width / 2.0, 0, lay.z_lift) * Rot(90, 0, 0) * reference_extrusion(profile, bar_len)
    ref_bar.label = "Reference Extrusion"
    return ref_bar


def export_filename(params: TSlotCableClipParams) -> str:
    style = params.clip.style
    pw = params.profile.profile_width
    if style == "slot_cover":
        return f"tslot_slot_cover_{pw:g}mm_{params.clip.cover_length:g}mm"
    if style == "c_clip":
        return f"tslot_cable_clip_{pw:g}mm_{params.mount.mount_type}_d{params.clip.cable_diameter:g}mm"
    return f"tslot_zip_tie_saddle_{pw:g}mm_{params.mount.mount_type}"


if __name__ == "__main__":
    from slidercad import main

    main()
