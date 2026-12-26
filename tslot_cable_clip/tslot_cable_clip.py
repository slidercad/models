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
    make_face,
)
from slidercad import group, param, register_libraries

register_libraries(__file__)
from components.tslot_extrusion import reference_extrusion
from components.tslot_quarter_turn_lug import (
    DovetailSpec,
    TSlotQuarterTurnLugParams,
    compute_dovetail_spec,
    create_lug_dovetail_socket,
    create_tslot_quarter_turn_lug,
    lug_profile_compatible,
    orient_lug_for_print,
)
from helpers.tslot import cavity_width_at_depth, compute_slot_geometry, slot_center_offsets
from specs.tslot_profile import TSlotProfileParams

MODEL_NAME: str = "T-Slot Cable Clip"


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


@dataclass
class ClipMountParams:
    """How the clip attaches to the extrusion, and which parts to export."""

    mount_type: Literal["quarter_turn", "snap_in"] = param(
        "quarter_turn",
        label="Mount Type",
        description="Quarter-turn locks positively with a 2-piece lug; snap-in presses straight into the slot",
        when={"clip.style": ["c_clip", "zip_tie"]},
    )
    part_mode: Literal["print_plate", "assembled", "clip", "lug"] = param(
        "print_plate",
        label="Part Output",
        description="Both parts ready to print, an assembled view, or one part",
        when=_is_quarter_turn,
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
        max=1.5,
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
        max=32.0,
        step=0.5,
        when={"style": "c_clip"},
    )
    channel_count: int = param(
        1,
        label="Cable Channels",
        description="Number of side-by-side cable channels",
        min=1,
        max=3,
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
        max=0.9,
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
        min=8.0,
        max=40.0,
        step=1.0,
        when={"style": ["c_clip", "zip_tie"]},
    )
    edge_fillet: float = param(
        0.8,
        label="Edge Smoothing",
        description="Rounds the outer top edges so cables slide in smoothly",
        unit="mm",
        min=0.0,
        max=2.5,
        step=0.1,
        when={"style": ["c_clip", "zip_tie"]},
    )
    # --- Slot cover parameters ---
    cover_length: float = param(
        80.0,
        label="Cover Length",
        description="Length of the snap-in channel cover along the extrusion",
        unit="mm",
        min=15.0,
        max=250.0,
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
        max=5.0,
        step=0.2,
        when={"style": "slot_cover"},
    )
    flex_notches: bool = param(
        True,
        label="Snap Relief Notches",
        description="Periodic gaps in the snap legs so long covers press in smoothly",
        when={"style": "slot_cover"},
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
    y_mouth = g.slot_open / 2.0
    y_out = max(1.0, y_mouth - mount.snap_clearance)

    sample_d = d_lip + min(1.5, d_avail * 0.45)
    w_cav = cavity_width_at_depth(profile, sample_d, geom=g)
    max_barb = max(0.25, (w_cav - g.slot_open) / 2.0 - 0.3)
    barb = min(mount.barb_depth, max_barb, max(0.3, y_out * 0.35))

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


def _layout(params: TSlotCableClipParams) -> _Layout:
    profile = params.profile
    clip = params.clip
    mount = params.mount

    if clip.style == "slot_cover":
        g = compute_slot_geometry(profile)
        cover_w = min(profile.profile_width - 1.0, g.slot_open + 2.0 * clip.cover_overhang)
        return _Layout(dovetail=None, clip_w=clip.cover_length, base_t=clip.cover_thickness, base_h=cover_w)

    is_qt = mount.mount_type == "quarter_turn"
    if clip.style == "c_clip":
        r_out = clip.cable_diameter / 2.0 + clip.wall_thickness
        pitch = _channel_pitch(clip)
        span_y = (clip.channel_count - 1) * pitch + 2.0 * r_out
        min_base_h = max(span_y, profile.slot_opening + 4.0)
        min_clip_w = clip.clip_width
    else:  # zip_tie
        tie_w_clear = clip.tie_width + 0.8
        min_base_h = max(tie_w_clear + 7.0, profile.slot_opening + 6.0)
        min_clip_w = max(clip.clip_width, tie_w_clear + 6.4)

    if is_qt:
        neck_w = max(2.5, profile.slot_opening - 2.0 * params.lug.width_clearance)
        clip_w = max(min_clip_w, neck_w + 4.5)
        base_t = 6.5
        base_h = max(min_base_h, neck_w + 8.0)
        dt_max_depth = max(2.2, min(3.8, base_t - 2.2))
        dt_max_flare = max(1.2, min(2.8, (base_h - neck_w) / 2.0 - 2.2))
        dt = compute_dovetail_spec(
            params.lug,
            profile,
            slide_axis="Y",
            max_depth=dt_max_depth,
            max_flare=dt_max_flare,
            open_y_extent=clip_w,
            open_side="-Y",
        )
        return _Layout(dovetail=dt, clip_w=clip_w, base_t=base_t, base_h=base_h)

    base_t = 3.0 if clip.style == "c_clip" else 3.2
    base_h = max(min_base_h, profile.slot_opening + 3.5)
    return _Layout(dovetail=None, clip_w=min_clip_w, base_t=base_t, base_h=base_h)


def _print_transform(clip_w: float) -> Location:
    """Map canonical (X, Y, Z) -> print-plate (X, Z, clip_w/2 - Y) lying flat on Z=0."""
    return Pos(0, 0, clip_w / 2.0) * Rot(-90, 0, 0)


def _build_single_c_ring_face(*, x_c: float, y_c: float, r_in: float, wall: float, opening_ratio: float) -> BuildSketch:
    """Build one smooth C1-tangent flared C-ring face centered at (x_c, y_c) in Plane.XY."""
    r_out = r_in + wall
    r_f = max(1.0, wall * 0.6)
    mouth_half = min(r_in * 0.92, r_in * opening_ratio)
    sin_a = max(0.35, min(0.95, (mouth_half + r_f + wall) / (r_out + r_f)))
    ang_rad = math.asin(sin_a)
    ang_deg = math.degrees(ang_rad)
    flare_end_deg = 310.0  # 40° smooth outward funnel past the 270° throat waist

    # Upper flare center and lower flare center (mirror across y = y_c).
    cx_f = x_c + (r_out + r_f) * math.cos(ang_rad)
    dy_f = (r_out + r_f) * math.sin(ang_rad)
    cy_top = y_c + dy_f
    cy_bot = y_c - dy_f

    # Rounded tip centers at flare_end_deg (upper) and 360 - flare_end_deg (lower).
    r_f_mid = r_f + wall / 2.0
    tip_rad = math.radians(flare_end_deg)
    tip_top = (cx_f + r_f_mid * math.cos(tip_rad), cy_top + r_f_mid * math.sin(tip_rad))
    tip_bot = (cx_f + r_f_mid * math.cos(-tip_rad), cy_bot + r_f_mid * math.sin(-tip_rad))

    upper_start = 180.0 + ang_deg
    upper_sweep = flare_end_deg - upper_start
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
            CenterArc(tip_top, wall / 2.0, flare_end_deg, 180.0)
            # Lower tangent reverse-curve funnel + semicircular tip.
            CenterArc((cx_f, cy_bot), r_f + wall, lower_start, lower_sweep)
            CenterArc((cx_f, cy_bot), r_f, lower_start, lower_sweep)
            CenterArc(tip_bot, wall / 2.0, 180.0 - flare_end_deg, 180.0)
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
                ring = _build_single_c_ring_face(
                    x_c=x_c, y_c=yc, r_in=r_in, wall=wall, opening_ratio=clip.opening_ratio
                )
                insert(ring.sketch)
            with Locations((-(r_out + 5.0) / 2.0, 0.0)):
                Rectangle(r_out + 5.0, lay.base_h + 4.0 * r_out, mode=Mode.SUBTRACT)
        insert(rings_sk.sketch)

        # Round every concave root corner where the rings meet X = base_t
        # so 3D edge smoothing succeeds cleanly and stress does not concentrate at the root.
        root_verts = [v for v in sk.vertices() if abs(v.X - lay.base_t) < 0.05 and abs(v.Y) < lay.base_h / 2.0 - 0.1]
        if root_verts:
            ys = sorted(v.Y for v in root_verts)
            min_seg = min([lay.base_h / 2.0 - abs(y) for y in ys] + [ys[i + 1] - ys[i] for i in range(len(ys) - 1)])
            r_root = min(1.2, min_seg * 0.35, wall * 0.5)
            if r_root > 0.15:
                fillet(root_verts, radius=r_root)

        # Snap-in barbed legs on -X (added after root filleting so leg roots stay crisp).
        if params.mount.mount_type == "snap_in":
            for pts in _snap_leg_polygons(params.profile, params.mount):
                Polygon(*pts, align=Align.NONE)

    return sk


def _build_clip_body(params: TSlotCableClipParams, lay: _Layout) -> Part:
    """Build a C-clip or 4-way zip-tie saddle lying flat on Z=0."""
    clip = params.clip
    xform = _print_transform(lay.clip_w)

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
            safe_f = min(clip.edge_fillet, clip.wall_thickness * 0.32, lay.clip_w * 0.25)
            if safe_f > 0.08:
                if params.mount.mount_type == "quarter_turn":
                    fillet(body.faces().sort_by(Axis.Z)[-1].outer_wire().edges(), radius=safe_f)
                    bot_c = min(safe_f * 0.5, 0.5)
                    if bot_c > 0.08:
                        chamfer(body.faces().sort_by(Axis.Z)[0].outer_wire().edges(), length=bot_c)
                else:
                    top_edges = [
                        e for e in body.faces().sort_by(Axis.Z)[-1].outer_wire().edges() if e.center().X > 0.05
                    ]
                    if top_edges:
                        fillet(top_edges, radius=safe_f)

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
        if clip.flex_notches and cover_len >= 35.0:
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


def create_tslot_cable_clip(params: TSlotCableClipParams) -> Part | Compound:
    """Build a quarter-turn or snap-in T-slot cable clip, zip-tie saddle, or slot cover."""
    lay = _layout(params)

    if params.clip.style == "slot_cover":
        return _build_slot_cover(params, lay)

    if params.mount.mount_type == "snap_in":
        return _build_clip_body(params, lay)

    assert lay.dovetail is not None
    mode = params.mount.part_mode

    if mode == "clip":
        return _build_clip_body(params, lay)

    lug_assembled = create_tslot_quarter_turn_lug(params.lug, dovetail=lay.dovetail)

    if mode == "lug":
        return orient_lug_for_print(lug_assembled, lay.dovetail)

    clip_body = _build_clip_body(params, lay)
    xform = _print_transform(lay.clip_w)

    if mode == "assembled":
        lug_in_place = xform * lug_assembled
        lug_in_place.label = "Quarter-Turn Lug Insert"
        return Compound(children=[clip_body, lug_in_place])

    # Default: "print_plate" — clip body and flat lug insert side-by-side on Z=0.
    flat_lug = orient_lug_for_print(lug_assembled, lay.dovetail)
    lug_bb = flat_lug.bounding_box()
    clip_bb = clip_body.bounding_box()
    placed_lug = Pos(-lug_bb.min.X, clip_bb.max.Y + 8.0 - lug_bb.min.Y, 0) * flat_lug
    placed_lug.label = "Quarter-Turn Lug Insert"
    return Compound(children=[clip_body, placed_lug])


def preview_tslot_cable_clip(params: TSlotCableClipParams) -> Part:
    """Context T-slot extrusion bar aligned to the cable clip or slot cover."""
    profile = params.profile
    lay = _layout(params)

    if params.clip.style == "slot_cover":
        bar_len = lay.clip_w + 20.0
        # Extrusion sits above the cap at Z = cover_thickness, extending along X.
        ref_bar = (
            Pos(0, 0, lay.base_t + profile.profile_width / 2.0) * Rot(0, 90, 0) * reference_extrusion(profile, bar_len)
        )
        ref_bar.label = "Reference Extrusion"
        return ref_bar

    if params.mount.mount_type == "quarter_turn" and params.mount.part_mode == "lug":
        assert lay.dovetail is not None
        canonical_bar = Pos(-profile.profile_width / 2.0, 0, 0) * Rot(90, 0, 0) * reference_extrusion(profile, 60.0)
        ref_bar = orient_lug_for_print(canonical_bar, lay.dovetail)
        ref_bar.label = "Reference Extrusion"
        return ref_bar

    canonical_bar = (
        Pos(-profile.profile_width / 2.0, 0, 0)
        * Rot(90, 0, 0)
        * reference_extrusion(profile, max(60.0, lay.clip_w + 24.0))
    )
    ref_bar = _print_transform(lay.clip_w) * canonical_bar
    ref_bar.label = "Reference Extrusion"
    return ref_bar


def export_filename(params: TSlotCableClipParams) -> str:
    style = params.clip.style
    pw = params.profile.profile_width
    if style == "slot_cover":
        return f"tslot_slot_cover_{pw:g}mm_{params.clip.cover_length:g}mm"
    suffix = f"_{params.mount.part_mode}" if params.mount.mount_type == "quarter_turn" else ""
    if style == "c_clip":
        return f"tslot_cable_clip_{pw:g}mm_{params.mount.mount_type}_d{params.clip.cable_diameter:g}mm{suffix}"
    return f"tslot_zip_tie_saddle_{pw:g}mm_{params.mount.mount_type}{suffix}"


if __name__ == "__main__":
    from slidercad import main

    main()
