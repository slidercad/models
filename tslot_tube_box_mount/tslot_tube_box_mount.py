"""Mount for holding a round tube or rectangular box on T-slot extrusions, snapped in or bolted."""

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
    Circle,
    Color,
    Cylinder,
    Location,
    Locations,
    Mode,
    Part,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    RegularPolygon,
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
    min_z_top_for_vertical_dovetail,
    orient_lug_for_print,
)
from components.tslot_quarter_turn_lug.tslot_quarter_turn_lug import _ceil_step
from helpers.fasteners import ResolvedFastener, countersink_depth, create_fastener_cutout, listed_nut, resolve_fastener
from helpers.tslot import AlignmentTabParams, TSlotFastenerParams, _floor_step, create_alignment_tab
from specs.machine_screw import MachineScrewParams
from specs.nut import NutParams
from specs.tslot_profile import TSlotProfileParams

MODEL_NAME: str = "T-Slot Tube & Box Mount"

_MAX_BASE_THICKNESS = 16.0
_BASE_UNDER_HEAD = 2.2  # plastic left between the mounting bolt's head and the extrusion
_MAX_MOUTH_SIN = 0.95  # sine of the widest half angle a snap ring can open to


def _clamp_profile_compatible(profile: TSlotProfileParams, p: TSlotTubeBoxMountParams) -> str | None:
    if p.mount.mount_type == "quarter_turn":
        return lug_profile_compatible(profile, p.lug)
    return None


def _pinch_screw_compatible(screw: MachineScrewParams, p: TSlotTubeBoxMountParams) -> str | None:
    if screw.major_diameter < 2.5:
        return "Too small for a structural clamp screw"
    if screw.major_diameter > 8.0:
        return "Too large for clamp ears"
    nut = listed_nut(screw, "hex")
    if nut is None:
        return "No hex nut listed for this bolt"
    if nut.width + 4.0 > p.clamp.clamp_width:
        return f"Hex nut ({nut.width:g} mm) too wide for {p.clamp.clamp_width:g} mm clamp width"
    return None


def _pinch_nut(screw: MachineScrewParams) -> NutParams:
    nut = listed_nut(screw, "hex")
    if nut is None:
        raise ValueError("No hex nut listed for this bolt. Pick another Clamp Screw.")
    return nut


def _min_tube_diameter(p: TSlotTubeBoxMountParams) -> float:
    room = 2.0 * (_layout(p).min_ring_r - p.clamp.wall_thickness) - p.clamp.fit_clearance
    return min(150.0, max(8.0, _ceil_step(room, 0.5)))


def _min_wall_thickness(p: TSlotTubeBoxMountParams) -> float:
    lay = _layout(p)
    return min(10.0, max(2.0, _ceil_step(lay.min_ring_r - lay.inner_r, 0.2)))


def _max_corner_radius(p: TSlotTubeBoxMountParams) -> float:
    lay = _layout(p)
    return max(0.0, _floor_step(min(30.0, lay.inner_w * 0.4, lay.inner_d * 0.4), 0.5))


def _max_opening_ratio(p: TSlotTubeBoxMountParams) -> float:
    if p.clamp.shape != "round":
        return 0.92
    lay = _layout(p)
    r_f = _flare_radius(lay.wall)
    mouth_half = _MAX_MOUTH_SIN * (lay.inner_r + lay.wall + r_f) - r_f - lay.wall
    return max(0.56, min(0.92, _floor_step(mouth_half / lay.inner_r, 0.02)))


def _round_snap_when(p: TSlotTubeBoxMountParams) -> bool:
    return p.clamp.shape == "round" and p.clamp.retention == "snap_in"


def _round_bolted_when(p: TSlotTubeBoxMountParams) -> bool:
    return p.clamp.shape == "round" and p.clamp.retention == "bolted"


def _rect_snap_when(p: TSlotTubeBoxMountParams) -> bool:
    return p.clamp.shape == "rectangular" and p.clamp.retention == "snap_in"


@dataclass
class ClampMountParams:
    """How the clamp attaches to the extrusion and its orientation."""

    mount_type: Literal["quarter_turn", "bolted"] = param(
        "quarter_turn",
        label="Mount Type",
        description="Quarter-turn locks with a 2-piece lug; bolted attaches with a flush center bolt and T-nut",
    )
    orientation: Literal["parallel", "perpendicular"] = param(
        "parallel",
        label="Axis Orientation",
        description="Hold the tube or brick parallel to the extrusion or perpendicular across it",
    )
    base_thickness: float = param(
        7.5,
        label="Backing Wall Thickness",
        description="Wall behind the tube or brick; needs room for the dovetail socket or bolt head",
        unit="mm",
        min=lambda p: min(_MAX_BASE_THICKNESS, max(5.0, _ceil_step(_layout(p).min_base_t, 0.5))),
        max=_MAX_BASE_THICKNESS,
        step=0.5,
    )


@dataclass
class ClampBodyParams:
    """Tube or brick dimensions, wall thickness, and retention style."""

    shape: Literal["round", "rectangular"] = param(
        "round", label="Object Shape", description="Round tube, pipe or hose, or a rectangular power brick or enclosure"
    )
    retention: Literal["snap_in", "bolted"] = param(
        "snap_in",
        label="Retention Style",
        description="Snap-in flexes over the object; bolted cinches with a pinch screw or front keeper strap",
    )
    tube_diameter: float = param(
        25.0,
        label="Tube Diameter",
        description="Outer diameter of the tube, rod or hose",
        unit="mm",
        min=_min_tube_diameter,
        max=150.0,
        step=0.5,
        when={"shape": "round"},
    )
    brick_width: float = param(
        50.0,
        label="Brick Width",
        description="Width of the rectangular brick parallel to the extrusion face",
        unit="mm",
        min=15.0,
        max=220.0,
        step=1.0,
        when={"shape": "rectangular"},
    )
    brick_depth: float = param(
        30.0,
        label="Brick Depth",
        description="Thickness of the brick extending away from the extrusion",
        unit="mm",
        min=10.0,
        max=150.0,
        step=1.0,
        when={"shape": "rectangular"},
    )
    brick_corner_radius: float = param(
        3.0,
        label="Brick Corner Radius",
        description="Inner corner radius matching rounded power-brick edges",
        unit="mm",
        min=0.0,
        max=_max_corner_radius,
        step=0.5,
        when={"shape": "rectangular"},
    )
    fit_clearance: float = param(
        0.3,
        label="Object Fit Clearance",
        description="Total clearance added to the tube diameter or brick size",
        unit="mm",
        min=-0.4,
        max=2.0,
        step=0.1,
    )
    clamp_width: float = param(
        20.0,
        label="Clamp Width",
        description="Width of the clamp along the tube or brick; the clamp grows if its screws need more room",
        unit="mm",
        min=lambda p: min(100.0, max(12.0, _ceil_step(_layout(p).min_clamp_w, 1.0))),
        max=100.0,
        step=1.0,
    )
    wall_thickness: float = param(
        4.0,
        label="Wall Thickness",
        description="Thickness of the curved clamp arms or rectangular cradle walls",
        unit="mm",
        min=_min_wall_thickness,
        max=10.0,
        step=0.2,
    )
    opening_ratio: float = param(
        0.76,
        label="Snap Mouth Ratio",
        description="Snap-in opening as a fraction of tube diameter; lower holds tighter",
        min=0.56,
        max=_max_opening_ratio,
        step=0.02,
        when=_round_snap_when,
    )
    lip_depth: float = param(
        3.0,
        label="Snap Lip Overhang",
        description="How far the front snap lips hook over the brick corners",
        unit="mm",
        min=1.0,
        max=lambda p: max(1.0, min(10.0, _floor_step(_max_lip_depth(_layout(p).inner_w), 0.5))),
        step=0.5,
        when=_rect_snap_when,
    )
    pinch_gap: float = param(
        3.0,
        label="Pinch Split Gap",
        description="Gap between clamping ears so the pinch bolt can cinch down",
        unit="mm",
        min=1.0,
        max=8.0,
        step=0.5,
        when=_round_bolted_when,
    )
    clamp_screw: MachineScrewParams = group(
        MachineScrewParams,
        preset="m4",
        label="Clamp Screw",
        description="Screw and captive hex nut for the pinch ears or front keeper strap",
        when={"retention": "bolted"},
        compatible=_pinch_screw_compatible,
    )
    edge_chamfer: float = param(
        0.8,
        label="Edge Chamfer",
        description="Light bevel on outer edges for comfortable handling",
        unit="mm",
        min=0.0,
        max=lambda p: max(0.0, min(2.5, _floor_step(_max_edge_chamfer(_layout(p)), 0.1))),
        step=0.1,
        when={"shape": "rectangular"},
    )


@dataclass
class TSlotTubeBoxMountParams:
    """Parameters for the T-slot tube and box mount."""

    profile: TSlotProfileParams = group(TSlotProfileParams, preset="15_series", compatible=_clamp_profile_compatible)
    mount: ClampMountParams = group(ClampMountParams)
    lug: TSlotQuarterTurnLugParams = group(
        TSlotQuarterTurnLugParams,
        bind={"profile": "profile"},
        hide=("test_plug", "test_label", "dovetail_entry"),
        when={"mount.mount_type": "quarter_turn"},
    )
    fastener: TSlotFastenerParams = group(
        TSlotFastenerParams, params={"head_style": "flanged_button"}, when={"mount.mount_type": "bolted"}
    )
    tabs: AlignmentTabParams = group(AlignmentTabParams, when={"mount.mount_type": "bolted"})
    clamp: ClampBodyParams = group(ClampBodyParams)

    def max_fastener_head_depth(self) -> float:
        """The deepest head recess that the thickest backing wall holds."""
        return _MAX_BASE_THICKNESS - _BASE_UNDER_HEAD


@dataclass(frozen=True)
class _Layout:
    resolved_mount: ResolvedFastener | None
    dovetail: DovetailSpec | None
    clamp_w: float
    min_clamp_w: float
    base_t: float
    min_base_t: float
    base_h: float
    wall: float
    fill_root: bool  # square off the ring where it meets the backing wall, so the head bore stays inside it
    min_ring_r: float  # smallest outer radius of a round ring that the mounting bolt's head can pass through
    inner_r: float
    inner_w: float
    inner_d: float
    # Rectangular bolted keeper strap geometry:
    strap_ear_w: float
    strap_t: float
    strap_bolt_y: float
    # Round pinch ears:
    pinch_ear_len: float
    pinch_y: float
    # Alignment tabs, mirrored either side of the mounting bolt; no length means no tabs.
    tab_start: float
    tab_len: float
    z_lift: float  # raises the lowest point of the clamp, strap and lug to Z=0


def _max_lip_depth(inner_w: float) -> float:
    return inner_w * 0.3


def _max_edge_chamfer(lay: _Layout) -> float:
    return min(lay.wall * 0.25, lay.clamp_w * 0.15)


def _flare_radius(wall: float) -> float:
    return max(1.2, wall * 0.65)


@dataclass(frozen=True)
class _SnapFlare:
    """Flared upper lip of a snap ring, relative to the ring's center; the lower one mirrors it."""

    half_angle: float  # radians from +X to where the ring ends
    radius: float
    center: tuple[float, float]
    tip: tuple[float, float]


_FLARE_END_DEG = 310.0


def _snap_flare(r_in: float, wall: float, opening_ratio: float) -> _SnapFlare:
    r_f = _flare_radius(wall)
    r_mid = r_in + wall + r_f
    half_angle = math.asin(min(_MAX_MOUTH_SIN, (r_in * opening_ratio + r_f + wall) / r_mid))
    cx, cy = r_mid * math.cos(half_angle), r_mid * math.sin(half_angle)
    tip_rad = math.radians(_FLARE_END_DEG)
    tip = (cx + (r_f + wall / 2.0) * math.cos(tip_rad), cy + (r_f + wall / 2.0) * math.sin(tip_rad))
    return _SnapFlare(half_angle=half_angle, radius=r_f, center=(cx, cy), tip=tip)


def _layout(params: TSlotTubeBoxMountParams) -> _Layout:
    profile = params.profile
    mount = params.mount
    clamp = params.clamp
    wall = clamp.wall_thickness
    is_round = clamp.shape == "round"
    round_pinch = clamp.shape == "round" and clamp.retention == "bolted"

    resolved = None
    access_half_y = 0.0  # how far the mounting bolt's head bore reaches sideways through the front
    min_ring_r = 0.0
    fill_root = False
    if mount.mount_type == "bolted":
        resolved = resolve_fastener(params.fastener, auto_bolt=profile.default_bolt)
        slot = resolved.slot_elongation if mount.orientation == "perpendicular" else 0.0
        access_half_y = (resolved.head_diameter + slot) / 2.0
        if is_round:
            min_ring_r = access_half_y + 2.0

    if is_round:
        inner_r = (clamp.tube_diameter + clamp.fit_clearance) / 2.0
        # Thicken a ring too small for the bolt head, whose bore would cut through its sides.
        wall = max(wall, min_ring_r - inner_r)
        if resolved is not None:
            fill_root = math.sqrt(wall * (wall + 2.0 * inner_r)) < access_half_y + 1.0
        inner_w = 2.0 * inner_r
        inner_d = 2.0 * inner_r
        obj_span_y = 2.0 * (inner_r + wall)
    else:
        inner_r = 0.0
        inner_w = clamp.brick_width + clamp.fit_clearance
        inner_d = clamp.brick_depth + clamp.fit_clearance
        obj_span_y = inner_w + 2.0 * wall

    strap_ear_w = strap_t = strap_bolt_y = 0.0
    pinch_ear_len = pinch_y = 0.0
    min_w_for_pinch = 12.0
    min_base_for_nut = 0.0
    if clamp.retention == "bolted":
        pinch_nut = _pinch_nut(clamp.clamp_screw)
        pinch_af, pinch_nut_h = pinch_nut.width, pinch_nut.height
        pinch_head_d = (
            clamp.clamp_screw.socket.diameter + 0.8
            if clamp.clamp_screw.socket is not None
            else clamp.clamp_screw.major_diameter * 1.75 + 0.8
        )
        min_w_for_pinch = max(pinch_af + 5.0, pinch_head_d + 4.5)
        if round_pinch:
            pinch_ear_len = max(pinch_af + 4.0, pinch_head_d + 3.5, 11.0)
            # The nut pocket must be deep enough that the nut does not stick out against the extrusion.
            min_base_for_nut = pinch_nut_h + clamp.pinch_gap / 2.0 + 2.2 - inner_r
        else:
            strap_ear_w = max(pinch_af + 4.5, pinch_head_d + 4.0)
            strap_t = max(4.0, wall)

    dt = None
    tab_start = 0.0
    if resolved is not None:
        if resolved.recessed:
            seat_depth = resolved.head_depth
        elif resolved.head_style == "countersunk":
            seat_depth = countersink_depth(resolved)
        else:
            seat_depth = 0.0
        min_base_t = max(seat_depth + _BASE_UNDER_HEAD, min_base_for_nut)
        base_t = max(mount.base_thickness, min_base_t)
        hole_clear = resolved.hole_diameter + resolved.slot_elongation
        head_clear = resolved.head_diameter + resolved.slot_elongation
        min_along_slot = max(head_clear + 6.0, hole_clear + (13.0 if params.tabs.enabled else 5.0))
        min_across_slot = max(resolved.head_diameter + 5.0, profile.slot_opening + 4.0)
        if mount.orientation == "parallel":
            min_clamp_w = max(min_w_for_pinch, min_along_slot)
            base_h = max(obj_span_y, min_across_slot)
        else:
            min_clamp_w = max(min_w_for_pinch, min_across_slot)
            base_h = max(obj_span_y, min_along_slot)
        if is_round:
            # The head bore also passes through the front of the ring; leave a 4 mm band on each side of it.
            along = resolved.slot_elongation if mount.orientation == "parallel" else 0.0
            min_clamp_w = max(min_clamp_w, resolved.head_diameter + along + 8.0)
        clamp_w = max(clamp.clamp_width, min_clamp_w)
        if params.tabs.enabled:
            tab_start = hole_clear / 2.0 + 1.5
    else:
        neck_w = max(2.5, profile.slot_opening - 2.0 * params.lug.width_clearance)
        min_base_t = max(6.2, min_base_for_nut)
        base_t = max(mount.base_thickness, min_base_t)
        dt_max_depth = max(2.2, min(4.0, base_t - 2.2))

        if mount.orientation == "parallel":
            min_clamp_w = max(min_w_for_pinch, neck_w + 5.0)
            clamp_w = max(clamp.clamp_width, min_clamp_w)
            base_h = max(obj_span_y, neck_w + 8.5)
            dt_max_flare = max(1.2, min(3.0, (base_h - neck_w) / 2.0 - 2.2))
            dt = compute_dovetail_spec(
                params.lug,
                profile,
                slide_axis="Y",
                max_depth=dt_max_depth,
                max_flare=dt_max_flare,
                open_y_extent=clamp_w,
                open_side="-Y",
            )
        else:
            min_half_z = min_z_top_for_vertical_dovetail(params.lug, profile, depth=2.2) + 0.8
            min_clamp_w = max(min_w_for_pinch, 2.0 * min_half_z)
            clamp_w = max(clamp.clamp_width, min_clamp_w)
            base_h = max(obj_span_y, neck_w + 9.0)
            dt_max_flare = max(1.2, min(3.0, (base_h - neck_w) / 2.0 - 2.2))
            dt = compute_dovetail_spec(
                params.lug,
                profile,
                slide_axis="Z",
                max_depth=dt_max_depth,
                max_flare=dt_max_flare,
                z_bottom=-clamp_w / 2.0,
                max_z_top=clamp_w / 2.0,
            )

    if strap_ear_w:
        # The ears stand clear of the backing block, so the nuts can go in from behind.
        strap_bolt_y = max(inner_w / 2.0 + wall, base_h / 2.0) + strap_ear_w / 2.0

    # In the perpendicular orientation the tabs run towards the pinch nut and must not cover its pocket.
    tabs_meet_pinch = round_pinch and tab_start > 0.0 and mount.orientation == "perpendicular"
    if round_pinch:
        pocket_r = (pinch_af + 0.3) / math.sqrt(3.0)
        # The ears sit on the +Y side, so the front wall is free for the mounting bolt to pass through.
        keep_out_y = access_half_y
        if dt is not None:
            # The back corner of the dovetail socket, which reaches equally far in both slide directions.
            tol_slope = dt.clearance * math.hypot(dt.depth, dt.flare) / dt.depth
            keep_out_y = dt.neck_w / 2.0 + tol_slope + dt.flare * (1.0 + dt.clearance / dt.depth)
        pinch_y = max(inner_r + pinch_ear_len * 0.52, keep_out_y + max(pinch_head_d / 2.0, pocket_r) + 1.5)
        if tabs_meet_pinch:
            pinch_y = max(pinch_y, tab_start + 4.5 + pocket_r)

    tab_len = 0.0
    if tab_start > 0.0:
        tab_end = (clamp_w if mount.orientation == "parallel" else base_h) / 2.0 - 0.5
        if tabs_meet_pinch:
            tab_end = min(tab_end, pinch_y - pocket_r - 0.5)
        if tab_end - tab_start >= 3.5:
            tab_len = min(12.0, tab_end - tab_start)

    if mount.orientation == "perpendicular":
        lowest = -clamp_w / 2.0
    else:
        # The clamp prints on its side, so its print Y is Z on the extrusion.
        half_h = base_h / 2.0
        if strap_ear_w:
            half_h = strap_bolt_y + strap_ear_w / 2.0
        elif is_round and not round_pinch:
            # The lips flare out past the ring where the wall is thick for the tube.
            half_h = max(half_h, _snap_flare(inner_r, wall, clamp.opening_ratio).tip[1] + wall / 2.0)
        lowest = -half_h
    if dt is not None:
        lowest = min(lowest, lug_min_z(params.lug, dt))

    return _Layout(
        resolved_mount=resolved,
        dovetail=dt,
        clamp_w=clamp_w,
        min_clamp_w=min_clamp_w,
        base_t=base_t,
        min_base_t=min_base_t,
        base_h=base_h,
        wall=wall,
        fill_root=fill_root,
        min_ring_r=min_ring_r,
        inner_r=inner_r,
        inner_w=inner_w,
        inner_d=inner_d,
        strap_ear_w=strap_ear_w,
        strap_t=strap_t,
        strap_bolt_y=strap_bolt_y,
        pinch_ear_len=pinch_ear_len,
        pinch_y=pinch_y,
        tab_start=tab_start,
        tab_len=tab_len,
        z_lift=-lowest,
    )


def _mount_transform(params: TSlotTubeBoxMountParams, lay: _Layout) -> Location:
    """Map canonical extrusion coordinates (X=0 face, Y=bar axis) into print coordinates."""
    if params.mount.orientation == "parallel":
        return Pos(0, 0, lay.clamp_w / 2.0) * Rot(-90, 0, 0)
    return Pos(0, 0, lay.clamp_w / 2.0)


def _build_round_snap_ring_face(*, x_c: float, r_in: float, wall: float, opening_ratio: float) -> BuildSketch:
    """Build a C1-tangent flared snap-in open ring centered at (x_c, 0) in Plane.XY."""
    r_out = r_in + wall
    flare = _snap_flare(r_in, wall, opening_ratio)
    ang_deg = math.degrees(flare.half_angle)
    r_f = flare.radius
    cx_f, dy_f = x_c + flare.center[0], flare.center[1]
    tip_x, tip_y = x_c + flare.tip[0], flare.tip[1]

    upper_start = 180.0 + ang_deg
    upper_sweep = _FLARE_END_DEG - upper_start
    lower_start = 180.0 - ang_deg
    lower_sweep = -upper_sweep

    with BuildSketch(Plane.XY, mode=Mode.PRIVATE) as sk:
        with BuildLine(Plane.XY):
            CenterArc((x_c, 0.0), r_in, ang_deg, 360.0 - 2.0 * ang_deg)
            CenterArc((x_c, 0.0), r_out, ang_deg, 360.0 - 2.0 * ang_deg)
            CenterArc((cx_f, dy_f), r_f + wall, upper_start, upper_sweep)
            CenterArc((cx_f, dy_f), r_f, upper_start, upper_sweep)
            CenterArc((tip_x, tip_y), wall / 2.0, _FLARE_END_DEG, 180.0)
            CenterArc((cx_f, -dy_f), r_f + wall, lower_start, lower_sweep)
            CenterArc((cx_f, -dy_f), r_f, lower_start, lower_sweep)
            CenterArc((tip_x, -tip_y), wall / 2.0, 180.0 - _FLARE_END_DEG, 180.0)
        make_face()
    return sk


def _build_clamp_body(params: TSlotTubeBoxMountParams, lay: _Layout) -> Part:
    """Build the main clamp body lying flat on Z=0 (tube/brick axis along Z)."""
    profile = params.profile
    mount = params.mount
    clamp = params.clamp
    wall = lay.wall
    xform = _mount_transform(params, lay)

    with BuildPart() as body:
        if clamp.shape == "round" and clamp.retention == "snap_in":
            r_in = lay.inner_r
            x_c = lay.base_t + r_in
            with BuildSketch(Plane.XY) as sk:
                with Locations((lay.base_t / 2.0, 0.0)):
                    Rectangle(lay.base_t, lay.base_h)
                if lay.fill_root:
                    with Locations((lay.base_t + r_in / 2.0, 0.0)):
                        Rectangle(r_in, 2.0 * (r_in + wall))
                    with Locations((x_c, 0.0)):
                        Circle(r_in, mode=Mode.SUBTRACT)
                ring = _build_round_snap_ring_face(x_c=x_c, r_in=r_in, wall=wall, opening_ratio=clamp.opening_ratio)
                insert(ring.sketch)
                # Trim anything protruding past X=0 if wall > base_t.
                with Locations((-(r_in + wall + 5.0) / 2.0, 0.0)):
                    Rectangle(r_in + wall + 5.0, lay.base_h + 2.0 * (r_in + wall), mode=Mode.SUBTRACT)
                root_verts = [
                    v for v in sk.vertices() if abs(v.X - lay.base_t) < 0.05 and abs(v.Y) < lay.base_h / 2.0 - 0.1
                ]
                if root_verts:
                    min_gap = min(lay.base_h / 2.0 - abs(v.Y) for v in root_verts)
                    r_root = min(2.0, min_gap * 0.45, wall * 0.5)
                    if r_root > 0.15:
                        fillet(root_verts, radius=r_root)
            extrude(amount=lay.clamp_w)

        elif clamp.shape == "round" and clamp.retention == "bolted":
            r_in = lay.inner_r
            r_out = r_in + wall
            x_c = lay.base_t + r_in
            gap = clamp.pinch_gap
            screw = clamp.clamp_screw
            nut = _pinch_nut(screw)
            head_d = screw.socket.diameter + 0.8 if screw.socket is not None else screw.major_diameter * 1.75 + 0.8
            head_h = screw.socket.height + 0.5 if screw.socket is not None else screw.major_diameter + 0.5
            bolt_clear = (
                screw.clearance_diameter if screw.clearance_diameter is not None else screw.major_diameter + 0.4
            )

            ear_t = max(wall + 1.0, nut.height + 2.5, head_h + 2.2)
            y_pinch = lay.pinch_y
            y_ear_end = y_pinch + lay.pinch_ear_len * 0.48
            x_ear_front = x_c + gap / 2.0 + ear_t
            x_ear_back = max(0.0, x_c - gap / 2.0 - ear_t)

            with BuildSketch(Plane.XY) as sk:
                with Locations((lay.base_t / 2.0, 0.0)):
                    Rectangle(lay.base_t, lay.base_h)
                with Locations((x_c, 0.0)):
                    Circle(r_out)
                if lay.fill_root:
                    with Locations((lay.base_t + r_in / 2.0, -r_out / 2.0)):
                        Rectangle(r_in, r_out)
                with Locations(((x_ear_back + x_ear_front) / 2.0, y_ear_end / 2.0)):
                    Rectangle(x_ear_front - x_ear_back, y_ear_end)
                # Cut inner bore and side split slot.
                with Locations((x_c, 0.0)):
                    Circle(r_in, mode=Mode.SUBTRACT)
                with Locations((x_c, (y_ear_end + 2.0) / 2.0)):
                    Rectangle(gap, y_ear_end + 2.0, mode=Mode.SUBTRACT)
                # Trim anything past X=0.
                with Locations((-(r_out + 5.0) / 2.0, 0.0)):
                    Rectangle(r_out + 5.0, lay.base_h + 2.0 * r_out, mode=Mode.SUBTRACT)
                # Round the outer tips of the clamping ears.
                ear_tip_verts = [v for v in sk.vertices() if abs(v.Y - y_ear_end) < 0.05]
                tip_r = min(2.0, ear_t * 0.35)
                # A back ear that only just clears the backing wall has a short side to round.
                proud = y_ear_end - lay.base_h / 2.0
                if x_ear_back < lay.base_t and proud > 0.0:
                    tip_r = min(tip_r, proud * 0.9)
                if ear_tip_verts and tip_r > 0.15:
                    fillet(ear_tip_verts, radius=tip_r)
            extrude(amount=lay.clamp_w)

            # Pinch bolt along X: socket-head counterbore in the front ear, captive hex nut pocket in the back ear.
            z_mid = lay.clamp_w / 2.0
            with Locations(Pos(x_ear_front + 0.5, y_pinch, z_mid) * Rot(0, -90, 0)):
                Cylinder(
                    radius=bolt_clear / 2.0,
                    height=x_ear_front + 1.0,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
            # Carry the head recess out past the ring, which a thick wall brings in front of the screw.
            x_recess_start = max(x_ear_front, x_c + r_out) + 0.5
            x_seat = x_ear_front - min(head_h, ear_t - 2.2)
            with Locations(Pos(x_recess_start, y_pinch, z_mid) * Rot(0, -90, 0)):
                Cylinder(
                    radius=head_d / 2.0,
                    height=x_recess_start - x_seat,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
            pocket_af = nut.width + 0.3
            pocket_depth = min(nut.height + 0.4, x_c - gap / 2.0 - x_ear_back - 2.2)
            # Open the pocket all the way to X=0 so the nut still goes in where a small tube puts the ear beside the base.
            with BuildSketch(Plane.YZ.offset(-0.5)):
                with Locations((y_pinch, z_mid)):
                    RegularPolygon(radius=pocket_af / math.sqrt(3.0), side_count=6, rotation=0)
            extrude(amount=x_ear_back + pocket_depth + 0.5, mode=Mode.SUBTRACT)

        else:  # rectangular (snap_in or bolted)
            in_w = lay.inner_w
            in_d = lay.inner_d
            x_front = lay.base_t + in_d
            r_in = min(clamp.brick_corner_radius, in_w * 0.4, in_d * 0.4)
            outer_w = max(lay.base_h, in_w + 2.0 * wall)

            with BuildSketch(Plane.XY) as sk:
                # Base U-cradle block.
                with Locations(((lay.base_t + in_d) / 2.0, 0.0)):
                    Rectangle(lay.base_t + in_d, outer_w)

                if clamp.retention == "bolted":
                    # Flanged front ears for bolting the keeper strap.
                    screw = clamp.clamp_screw
                    ear_x = max(wall + 2.5, _pinch_nut(screw).height + 3.0)
                    ear_span_y = 2.0 * lay.strap_bolt_y + lay.strap_ear_w
                    with Locations((x_front - ear_x / 2.0, 0.0)):
                        Rectangle(ear_x, ear_span_y)

                # Subtract inner brick pocket (flush to x_front so front snap lips stay intact).
                with BuildSketch(Plane.XY, mode=Mode.PRIVATE) as pocket_sk:
                    with Locations((lay.base_t + in_d / 2.0, 0.0)):
                        if r_in > 0.1:
                            RectangleRounded(in_d, in_w, r_in)
                        else:
                            Rectangle(in_d, in_w)
                    with Locations((lay.base_t + in_d * 0.75 + 0.5, 0.0)):
                        Rectangle(in_d * 0.5 + 1.0, in_w)
                insert(pocket_sk.sketch, mode=Mode.SUBTRACT)

                if clamp.retention == "snap_in":
                    # Front snap-in retention lips hooking inward over the brick corners.
                    lip_w = min(clamp.lip_depth, _max_lip_depth(in_w))
                    lip_t = max(2.4, wall * 0.75)
                    for sign in (-1.0, 1.0):
                        y_out = sign * outer_w / 2.0
                        y_in = sign * (in_w / 2.0)
                        y_tip = sign * (in_w / 2.0 - lip_w)
                        pts = [
                            (x_front - 0.5, y_out),
                            (x_front + lip_t, y_out),
                            (x_front + lip_t, y_tip),
                            (x_front + lip_t * 0.35, y_tip),
                            (x_front, y_in),
                            (x_front - 0.5, y_in),
                        ]
                        if sign < 0:
                            pts.reverse()
                        Polygon(*pts, align=Align.NONE)

            extrude(amount=lay.clamp_w)

            # Bolt holes and rear captive hex nut pockets in the two front ears.
            if clamp.retention == "bolted":
                screw = clamp.clamp_screw
                nut = _pinch_nut(screw)
                bolt_clear = (
                    screw.clearance_diameter if screw.clearance_diameter is not None else screw.major_diameter + 0.4
                )
                ear_x = max(wall + 2.5, nut.height + 3.0)
                x_ear_back = x_front - ear_x
                z_mid = lay.clamp_w / 2.0
                pocket_af = nut.width + 0.3
                pocket_d = min(nut.height + 0.4, ear_x - 2.2)

                for sign in (-1.0, 1.0):
                    by = sign * lay.strap_bolt_y
                    with Locations(Pos(x_ear_back - 0.5, by, z_mid) * Rot(0, 90, 0)):
                        Cylinder(
                            radius=bolt_clear / 2.0,
                            height=ear_x + 1.5,
                            align=(Align.CENTER, Align.CENTER, Align.MIN),
                            mode=Mode.SUBTRACT,
                        )
                    # Captive hex nut pocket opening on the back face of the ear (X = x_ear_back).
                    with BuildSketch(Plane.YZ.offset(x_ear_back - 0.4)):
                        with Locations((by, z_mid)):
                            RegularPolygon(radius=pocket_af / math.sqrt(3.0), side_count=6, rotation=0)
                    extrude(amount=pocket_d + 0.4, mode=Mode.SUBTRACT)

        # Light bevel on the outer edges of a cradle.
        safe_c = min(clamp.edge_chamfer, _max_edge_chamfer(lay))
        if safe_c > 0.08 and clamp.shape == "rectangular":
            outer_x_edges = [
                e
                for e in body.edges().filter_by(Axis.Z)
                if abs(e.center().X - (lay.base_t + lay.inner_d)) < 0.1 or abs(e.center().X) < 0.1
            ]
            if outer_x_edges:
                chamfer(outer_x_edges, length=safe_c)

        # Extrusion mounting interface on X=0.
        if mount.mount_type == "quarter_turn":
            assert lay.dovetail is not None
            socket = xform * create_lug_dovetail_socket(lay.dovetail, sweep_width=lay.base_h + 6.0)
            insert(socket, mode=Mode.SUBTRACT)
        else:
            assert lay.resolved_mount is not None
            # Keep the bore at full head width out through the front, so the bolt and its key can reach the seat.
            # A round bore touches the backing wall's face. A flush head seat has an edge in that same
            # plane, which makes invalid geometry, so seat it a hair deeper.
            seat_x = lay.base_t if lay.resolved_mount.recessed else lay.base_t - 0.05
            cutter = create_fastener_cutout(
                lay.resolved_mount,
                depth=seat_x,
                head_face_z=seat_x,
                head_clearance_above=body.part.bounding_box().max.X - seat_x + 1.0,
                min_remaining_wall=2.0,
                slot_axis="Y",
            )
            insert(xform * Rot(0, 90, 0) * cutter, mode=Mode.SUBTRACT)

            if lay.tab_len > 0.0:
                y_tab = lay.tab_start + lay.tab_len / 2.0
                tab_part = create_alignment_tab(params.tabs, profile, length=lay.tab_len)
                for sign in (-1.0, 1.0):
                    insert(xform * Pos(0, sign * y_tab, 0) * Rot(0, 90, 0) * Rot(0, 0, 90) * tab_part)

    out = body.part
    out.label = "Tube Clamp" if clamp.shape == "round" else "Brick Cradle"
    return out


def _build_keeper_strap(params: TSlotTubeBoxMountParams, lay: _Layout) -> Part:
    """Build the bolted front keeper strap in print orientation, standing in front of the clamp body."""
    clamp = params.clamp
    screw = clamp.clamp_screw
    bolt_clear = screw.clearance_diameter if screw.clearance_diameter is not None else screw.major_diameter + 0.4
    head_d = screw.socket.diameter + 0.8 if screw.socket is not None else screw.major_diameter * 1.75 + 0.8
    head_h = screw.socket.height + 0.4 if screw.socket is not None else screw.major_diameter + 0.4

    strap_w = 2.0 * lay.strap_bolt_y + lay.strap_ear_w
    strap_t = max(lay.strap_t, min(head_h + 2.2, 8.0))
    x0 = lay.base_t + lay.inner_d + 0.2
    z_mid = lay.clamp_w / 2.0

    with BuildPart() as strap:
        with Locations((x0, 0.0, 0.0)):
            Box(strap_t, strap_w, lay.clamp_w, align=(Align.MIN, Align.CENTER, Align.MIN))
        safe_c = min(clamp.edge_chamfer, _max_edge_chamfer(lay))
        if safe_c > 0.08:
            front_edges = [e for e in strap.edges().filter_by(Axis.Z) if e.center().X > x0 + strap_t - 0.1]
            if front_edges:
                chamfer(front_edges, length=safe_c)

        cb_depth = min(head_h, max(0.0, strap_t - 2.0))
        for sign in (-1.0, 1.0):
            by = sign * lay.strap_bolt_y
            with Locations(Pos(x0 - 0.5, by, z_mid) * Rot(0, 90, 0)):
                Cylinder(
                    radius=bolt_clear / 2.0,
                    height=strap_t + 1.0,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
            if cb_depth > 0.4:
                with Locations(Pos(x0 + strap_t + 0.5, by, z_mid) * Rot(0, -90, 0)):
                    Cylinder(
                        radius=head_d / 2.0,
                        height=cb_depth + 0.5,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                        mode=Mode.SUBTRACT,
                    )

    out = strap.part
    out.label = "Front Keeper Strap"
    return out


def create(params: TSlotTubeBoxMountParams) -> dict[str, Part]:
    """Build the clamp or cradle, with any lug and keeper strap, as mounted, with the lowest point at Z=0."""
    lay = _layout(params)
    clamp = params.clamp
    lift = Pos(0, 0, lay.z_lift)
    in_place = lift * _mount_transform(params, lay).inverse()

    parts = {"Clamp" if clamp.shape == "round" else "Cradle": in_place * _build_clamp_body(params, lay)}
    if lay.dovetail is not None:
        parts["Lug"] = lift * create_tslot_quarter_turn_lug(params.lug, dovetail=lay.dovetail)
    if clamp.shape == "rectangular" and clamp.retention == "bolted":
        parts["Strap"] = in_place * _build_keeper_strap(params, lay)
    return parts


@export_layout("3D print")
def print_flat(parts: dict[str, Part], params: TSlotTubeBoxMountParams) -> dict[str, Part]:
    """The clamp or cradle on its side, with any strap on its side and any lug lying flat."""
    lay = _layout(params)
    drop = Pos(0, 0, -lay.z_lift)
    xform = _mount_transform(params, lay) * drop
    return {
        name: orient_lug_for_print(drop * part, lay.dovetail) if name == "Lug" else xform * part
        for name, part in parts.items()
    }


def reference(params: TSlotTubeBoxMountParams) -> list[Part]:
    """Context T-slot extrusion bar and mating tube or brick aligned to the clamp."""
    profile = params.profile
    clamp = params.clamp
    lay = _layout(params)

    bar_len = max(65.0, (lay.clamp_w if params.mount.orientation == "parallel" else lay.base_h) + 28.0)
    ref_bar = Pos(-profile.profile_width / 2.0, 0, lay.z_lift) * Rot(90, 0, 0) * reference_extrusion(profile, bar_len)
    ref_bar.label = "Reference Extrusion"

    obj_len = lay.clamp_w + 30.0
    if clamp.shape == "round":
        x_c = lay.base_t + lay.inner_r
        ref_obj = Pos(x_c, 0.0, lay.clamp_w / 2.0) * Cylinder(
            radius=clamp.tube_diameter / 2.0, height=obj_len, align=(Align.CENTER, Align.CENTER, Align.CENTER)
        )
        label = "Reference Tube"
    else:
        r_b = min(clamp.brick_corner_radius, clamp.brick_width * 0.4, clamp.brick_depth * 0.4)
        with BuildPart() as brick_b:
            with BuildSketch(Plane.XY.offset(-15.0)):
                with Locations((lay.base_t + clamp.brick_depth / 2.0 + clamp.fit_clearance / 2.0, 0.0)):
                    if r_b > 0.1:
                        RectangleRounded(clamp.brick_depth, clamp.brick_width, r_b)
                    else:
                        Rectangle(clamp.brick_depth, clamp.brick_width)
            extrude(amount=obj_len)
        ref_obj = brick_b.part
        label = "Reference Brick"

    ref_obj = Pos(0, 0, lay.z_lift) * _mount_transform(params, lay).inverse() * ref_obj
    ref_obj.label = label
    ref_obj.color = Color(0.35, 0.62, 0.85, 0.28)
    return [ref_bar, ref_obj]


def export_filename(params: TSlotTubeBoxMountParams) -> str:
    clamp = params.clamp
    mount = params.mount
    pw = params.profile.profile_width
    size_tag = (
        f"d{clamp.tube_diameter:g}mm" if clamp.shape == "round" else f"{clamp.brick_width:g}x{clamp.brick_depth:g}mm"
    )
    orient = "perp" if mount.orientation == "perpendicular" else "par"
    return f"tslot_tube_box_mount_{pw:g}mm_{mount.mount_type}_{clamp.shape}_{clamp.retention}_{size_tag}_{orient}"


if __name__ == "__main__":
    from slidercad import main

    main()
