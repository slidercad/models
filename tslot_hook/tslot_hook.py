"""Hook for hanging cables, hoses and tools from T-slot extrusion."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from build123d import (
    Align,
    Axis,
    BuildPart,
    BuildSketch,
    Location,
    Locations,
    Mode,
    Part,
    Plane,
    Polygon,
    Pos,
    Rot,
    chamfer,
    extrude,
    fillet,
    insert,
    split,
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
from helpers.fasteners import ResolvedFastener, create_fastener_cutout, resolve_fastener
from helpers.tslot import AlignmentTabParams, TSlotFastenerParams, _floor_step, _tab_width, create_alignment_tab
from specs.tslot_profile import TSlotProfileParams

MODEL_NAME: str = "T-Slot Utility Hook"

_MIN_HEAD_WALL = 2.0  # plate left under the bolt head
_MIN_OPENING = 2.0  # between the backing plate and the lip


def _hook_profile_compatible(profile: TSlotProfileParams, p: TSlotHookParams) -> str | None:
    if p.mount.mount_type == "quarter_turn":
        return lug_profile_compatible(profile, p.lug)
    return None


def _ceil_mm(value: float) -> float:
    return float(math.ceil(value - 1e-9))


@dataclass
class HookMountParams:
    """How the hook attaches to the extrusion, and its backing plate."""

    mount_type: Literal["quarter_turn", "bolted"] = param(
        "quarter_turn", label="Mount Type", description="Quarter turn needs no hardware; bolted suits heavier loads"
    )
    base_height: float = param(
        34.0,
        label="Backing Plate Height",
        description="Vertical height of the backing plate against the extrusion",
        unit="mm",
        min=lambda p: max(22.0, _ceil_mm(_min_plate_height(p))),
        max=150.0,
        step=1.0,
    )
    base_thickness: float = param(
        8.0,
        label="Backing Plate Thickness",
        description="Needs room for the dovetail socket or the bolt head",
        unit="mm",
        min=5.5,
        max=16.0,
        step=0.5,
    )


@dataclass
class HookBodyParams:
    """Hook shape and size."""

    style: Literal["J", "L", "double_prong"] = param(
        "J", label="Hook Style", description="Curved J, square L, or two prongs"
    )
    reach: float = param(
        32.0,
        label="Hook Reach",
        description="Horizontal projection from the front of the backing plate",
        unit="mm",
        min=lambda p: max(12.0, _ceil_mm(p.hook.arm_thickness + _MIN_OPENING)),
        max=200.0,
        step=1.0,
    )
    lip_height: float = param(
        16.0,
        label="Upward Lip Height",
        description="Height of the upward retention tip above the hook arm",
        unit="mm",
        min=6.0,
        max=100.0,
        step=1.0,
    )
    hook_width: float = param(
        14.0,
        label="Hook Prong Width",
        description="Width of each prong along the slot; J and L hooks are as wide as their backing plate",
        unit="mm",
        min=lambda p: _min_hook_width(p),
        max=80.0,
        step=1.0,
    )
    arm_thickness: float = param(
        7.0,
        label="Arm Thickness",
        description="Thickness of the hook arm and upward lip",
        unit="mm",
        min=4.0,
        max=16.0,
        step=0.5,
    )
    prong_gap: float = param(
        16.0,
        label="Prong Gap",
        description="Clear gap between the two prongs",
        unit="mm",
        min=lambda p: min(120.0, max(6.0, _ceil_mm(_min_plate_width(p) - 2.0 * p.hook.hook_width))),
        max=120.0,
        step=1.0,
        when={"style": "double_prong"},
    )
    gusset_size: float = param(
        10.0,
        label="Root Gusset Size",
        description="Diagonal brace where the arm meets the plate; 0 removes it",
        unit="mm",
        min=0.0,
        max=lambda p: min(80.0, _floor_step(_hook_shape(p).max_gusset, 0.5)),
        step=0.5,
        when=lambda p: _hook_shape(p).max_gusset > 0.0,
    )
    bend_radius: float | None = param(
        None,
        label="Inner Bend Radius",
        description="Auto uses a wide curve for J hooks and a tight one for L hooks",
        unit="mm",
        min=1.0,
        max=lambda p: max(1.0, min(80.0, _floor_step(_hook_shape(p).max_bend, 0.5))),
        step=0.5,
        when=lambda p: _hook_shape(p).max_bend >= 1.0,
    )
    root_fillet: float = param(
        5.0,
        label="Root Transition Fillet",
        description="Smooths where the arm and gusset meet the backing plate",
        unit="mm",
        min=0.0,
        max=lambda p: min(25.0, _floor_step(_hook_shape(p).max_root_fillet, 0.5)),
        step=0.5,
        when=lambda p: _hook_shape(p).max_root_fillet >= 0.5,
    )
    corner_radius: float = param(
        3.0,
        label="Backing Corner Radius",
        description="Rounding radius on the top front corner of the backing plate",
        unit="mm",
        min=0.0,
        max=lambda p: min(10.0, _floor_step(_hook_shape(p).max_corner, 0.5)),
        step=0.5,
    )
    edge_fillet: float = param(
        1.5,
        label="Edge Smoothing",
        description="Rounds the edges; those on the print bed get a small chamfer",
        unit="mm",
        min=0.0,
        max=lambda p: min(4.0, _floor_step(_hook_shape(p).max_edge_fillet, 0.1)),
        step=0.1,
    )


@dataclass
class TSlotHookParams:
    """Parameters for a T-slot utility hook."""

    profile: TSlotProfileParams = group(TSlotProfileParams, preset="15_series", compatible=_hook_profile_compatible)
    mount: HookMountParams = group(HookMountParams)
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
    hook: HookBodyParams = group(HookBodyParams)

    def max_fastener_head_depth(self) -> float:
        """The deepest bolt head recess, which limits its slider."""
        return self.mount.base_thickness - _MIN_HEAD_WALL


def _prints_upright(p: TSlotHookParams) -> bool:
    """Whether the hook prints standing on its bottom edge, since a second prong cannot lie on the bed."""
    return p.hook.style == "double_prong"


def _resolve_bolt(params: TSlotHookParams) -> ResolvedFastener:
    return resolve_fastener(params.fastener, auto_bolt=params.profile.default_bolt)


def _min_plate_width(p: TSlotHookParams) -> float:
    """The narrowest backing plate that holds the bolt head and tabs, or the dovetail socket."""
    if p.mount.mount_type == "quarter_turn":
        return p.profile.slot_opening + 4.5
    resolved = _resolve_bolt(p)
    # The head recess is slotted too, so the walls beside it need the elongation added.
    min_w = resolved.head_diameter + resolved.slot_elongation + 6.0
    if p.tabs.enabled:
        hole_clear = resolved.hole_diameter + resolved.slot_elongation
        min_w = max(min_w, hole_clear + 13.0)
    return min_w


def _min_hook_width(p: TSlotHookParams) -> float:
    if p.hook.style == "double_prong":
        return 10.0
    return min(80.0, max(10.0, _ceil_mm(_min_plate_width(p))))


def _bolted_z_top(p: TSlotHookParams, resolved: ResolvedFastener) -> float:
    return max(resolved.head_diameter / 2.0 + 3.5, p.profile.slot_opening / 2.0 + 3.0)


def _min_plate_height(p: TSlotHookParams) -> float:
    """The shortest backing plate with room for the arm below the bolt head or dovetail socket."""
    if p.mount.mount_type == "quarter_turn":
        min_h = p.hook.arm_thickness + 14.0
        if _prints_upright(p):
            min_h = max(min_h, 2.0 * (min_z_top_for_vertical_dovetail(p.lug, p.profile) + 0.8))
        return min_h
    resolved = _resolve_bolt(p)
    return _bolted_z_top(p, resolved) + resolved.head_diameter / 2.0 + p.hook.arm_thickness + 4.0


@dataclass(frozen=True)
class _Layout:
    """Sizes in canonical coordinates, with the slot center at Z=0."""

    resolved: ResolvedFastener | None
    dovetail: DovetailSpec | None
    plate_w: float
    plate_h: float
    z0: float
    z_top: float
    max_gusset_z: float
    z_lift: float  # raises the lowest point of the hook and lug to Z=0


def _layout(params: TSlotHookParams) -> _Layout:
    profile = params.profile
    mount = params.mount
    hook = params.hook

    arm_span_y = 2.0 * hook.hook_width + hook.prong_gap if hook.style == "double_prong" else hook.hook_width
    plate_w = max(arm_span_y, _min_plate_width(params))
    plate_h = max(mount.base_height, _min_plate_height(params))

    if mount.mount_type == "bolted":
        resolved = _resolve_bolt(params)
        dovetail = None
        z_top = _bolted_z_top(params, resolved)
        z0 = z_top - plate_h
        max_gusset_z = -resolved.head_diameter / 2.0 - 2.0 - (z0 + hook.arm_thickness)
        z_min = z0
    else:
        resolved = None
        z_top = plate_h / 2.0
        z0 = -z_top
        max_gusset_z = plate_h - hook.arm_thickness - 3.0
        dt_max_depth = max(2.2, min(4.0, mount.base_thickness - 2.4))
        upright = _prints_upright(params)
        # The socket opens towards the print bed, so that its roof needs no supports.
        across = plate_w if upright else plate_h
        dovetail = compute_dovetail_spec(
            params.lug,
            profile,
            slide_axis="Z" if upright else "Y",
            max_depth=dt_max_depth,
            max_flare=max(1.2, min(3.0, (across - profile.slot_opening) / 2.0 - 2.5)),
            z_bottom=z0,
            max_z_top=z_top,
            open_y_extent=plate_w,
            open_side="-Y",
        )
        z_min = min(z0, lug_min_z(params.lug, dovetail))

    return _Layout(
        resolved=resolved,
        dovetail=dovetail,
        plate_w=plate_w,
        plate_h=plate_h,
        z0=z0,
        z_top=z_top,
        max_gusset_z=max_gusset_z,
        z_lift=-z_min,
    )


@dataclass(frozen=True)
class _HookShape:
    """The gusset and rounding sizes that fit, and the limits that their sliders share."""

    gx: float  # both 0 without a gusset
    gy: float
    max_gusset: float  # 0 when none fits
    r_tip: float
    r_inner: float
    r_outer: float
    max_bend: float
    r_corner: float
    max_corner: float
    r_arm: float  # where the gusset, or the bare plate, meets the arm
    r_plate: float  # where the gusset meets the plate
    max_root_fillet: float  # 0 when there is no corner to fillet
    max_edge_fillet: float


def _hook_shape(params: TSlotHookParams, lay: _Layout | None = None) -> _HookShape:
    lay = lay or _layout(params)
    hook = params.hook
    t = hook.arm_thickness
    has_plate = hook.style != "double_prong"

    max_gx = hook.reach - t - 3.0
    max_gy = lay.max_gusset_z
    max_gusset = max(max_gx, max_gy) if min(max_gx, max_gy) > 1.0 else 0.0
    has_gusset = max_gusset > 0.0 and hook.gusset_size >= 0.5
    gx = min(hook.gusset_size, max_gx) if has_gusset else 0.0
    gy = min(hook.gusset_size, max_gy) if has_gusset else 0.0

    r_tip = min(t / 2.0 - 0.05, hook.lip_height * 0.45)
    clear_x = max(0.5, hook.reach - t - gx)
    clear_y = max(0.5, hook.lip_height - r_tip)

    # The widest inner bend that the arm and lip leave room for; a wider fillet fails.
    max_bend = min(clear_x * 0.85, clear_y * 0.88)

    if hook.bend_radius is not None:
        r_inner = min(hook.bend_radius, max_bend)
        r_outer = min(r_inner + t, hook.reach * 0.85, (t + hook.lip_height - r_tip) * 0.9)
    elif hook.style == "L":
        r_inner = min(2.0, clear_x * 0.3, clear_y * 0.3)
        r_outer = min(r_inner + t * 0.55, hook.reach * 0.32, (t + hook.lip_height - r_tip) * 0.45)
    else:
        # Sweeping concentric J-curve maintaining constant arm thickness around the bend.
        r_inner = min(max(4.0, clear_x * 0.72), max(4.0, clear_y * 0.78), max_bend)
        r_outer = min(r_inner + t, hook.reach * 0.78, (t + hook.lip_height - r_tip) * 0.88)

    rem_top = lay.plate_h - t - gy
    max_corner = min(params.mount.base_thickness * 0.45, rem_top * 0.45 if has_plate else lay.plate_h * 0.25)
    r_corner = min(hook.corner_radius, max_corner)

    max_arm = max(0.0, clear_x - r_inner) * 0.75
    max_plate = max(0.0, rem_top - r_corner) * 0.75 if has_plate else 0.0
    if has_gusset:
        max_diag = math.hypot(gx, gy) * 0.4
        max_arm = min(max_arm, max_diag)
        max_plate = min(max_plate, max_diag)
    else:
        # One corner, between the arm and the plate.
        max_arm = min(max_arm, max_plate)
        max_plate = 0.0

    # An edge fillet fails if it is as wide as the tip's own rounding, or meets its opposite across the plate.
    if has_plate:
        max_edge = min(t * 0.3, lay.plate_w * 0.3, r_tip * 0.8, params.mount.base_thickness * 0.45)
    else:
        max_edge = min(t * 0.28, hook.hook_width * 0.28, r_tip * 0.8)

    return _HookShape(
        gx=gx,
        gy=gy,
        max_gusset=max_gusset,
        r_tip=r_tip,
        r_inner=r_inner,
        r_outer=r_outer,
        max_bend=max_bend,
        r_corner=r_corner,
        max_corner=max_corner,
        r_arm=min(hook.root_fillet, max_arm),
        r_plate=min(hook.root_fillet, max_plate),
        max_root_fillet=max(max_arm, max_plate),
        max_edge_fillet=max_edge,
    )


def _side_transform(plate_w: float) -> Location:
    """Map canonical (X, Y, Z) -> (X, Z, plate_w/2 - Y), lying on its side on Z=0."""
    return Pos(0, 0, plate_w / 2.0) * Rot(-90, 0, 0)


def _draw_hook_2d_profile(params: TSlotHookParams, lay: _Layout, shape: _HookShape) -> BuildSketch:
    """Draw the hook's outline in Plane.XY (X = reach, Y = height), with the backing plate unless double-prong."""
    hook = params.hook
    base_t = params.mount.base_thickness
    has_plate = hook.style != "double_prong"
    has_gusset = shape.gx > 0.0
    t = hook.arm_thickness
    y0 = lay.z0
    x_tip = base_t + hook.reach
    y_arm_top = y0 + t
    y_lip_top = y_arm_top + hook.lip_height
    x_start = 0.0 if has_plate else base_t - 1.5

    # Standing on the bed, the outer bend may only curve down to 45°, then runs straight to the bed along the tangent.
    bevel = shape.r_outer * (2.0 - math.sqrt(2.0)) if _prints_upright(params) else 0.0

    # Build one unified CCW outer contour so every bend and root transition can be smoothly filleted.
    pts: list[tuple[float, float]] = [(x_start, y0)]
    if bevel > 0.0:
        pts.append((x_tip - bevel, y0))
    pts += [
        (x_tip, y0 + bevel),
        (x_tip, y_lip_top),
        (x_tip - t, y_lip_top),
        (x_tip - t, y_arm_top),
        (base_t + shape.gx, y_arm_top),
    ]
    if has_gusset:
        pts.append((base_t, y_arm_top + shape.gy))
    if has_plate:
        pts += [(base_t, lay.z_top), (0.0, lay.z_top)]
    else:
        pts.append((x_start, y_arm_top + shape.gy))

    with BuildSketch(Plane.XY) as sk:
        Polygon(*pts, align=Align.NONE)

        def round_corner(x: float, y: float, radius: float) -> None:
            if radius > 0.1:
                fillet([v for v in sk.vertices() if abs(v.X - x) < 0.05 and abs(v.Y - y) < 0.05], radius=radius)

        # Semicircular rounded tip.
        # By X too: the gusset's top corner is as high as the tip when the lip is as tall as the gusset.
        fillet([v for v in sk.vertices() if abs(v.Y - y_lip_top) < 0.05 and v.X > x_tip - t - 0.05], radius=shape.r_tip)
        # Outer and inner bend curves (distinct J vs L silhouettes).
        round_corner(x_tip, y0 + bevel, shape.r_outer)
        round_corner(x_tip - t, y_arm_top, shape.r_inner)
        if has_plate:
            round_corner(base_t, lay.z_top, shape.r_corner)
        # Smooth concave root / gusset transitions.
        round_corner(base_t + shape.gx, y_arm_top, shape.r_arm)
        round_corner(base_t, y_arm_top + shape.gy, shape.r_plate)

    return sk


def _counterbore_roof(params: TSlotHookParams, resolved: ResolvedFastener) -> Part:
    """Cut a 45° roof over the sideways head recess, flat level with its top so the wall above keeps its thickness."""
    base_t = params.mount.base_thickness
    depth = min(resolved.head_depth, base_t - _MIN_HEAD_WALL)
    r = resolved.head_diameter / 2.0
    half_slot = resolved.slot_elongation / 2.0
    # The slot runs along the bed when the hook stands upright, and away from it when the hook lies on its side.
    spread, lift = (half_slot, 0.0) if _prints_upright(params) else (0.0, half_slot)
    w_tangent = spread + r / math.sqrt(2.0)
    w_flat = spread + r * (math.sqrt(2.0) - 1.0)
    with BuildPart() as roof:
        with BuildSketch(Plane.YZ.offset(base_t - depth)):
            Polygon(
                (-w_tangent, lift + r / math.sqrt(2.0)),
                (w_tangent, lift + r / math.sqrt(2.0)),
                (w_flat, lift + r),
                (-w_flat, lift + r),
                align=Align.NONE,
            )
        extrude(amount=depth + 0.5)
    # Lying on its side, the hook prints towards -Y.
    return roof.part if _prints_upright(params) else Rot(90, 0, 0) * roof.part


def _build_tab(params: TSlotHookParams, length: float) -> Part:
    """Build an alignment tab in canonical coordinates, with a 45° underside when the hook prints upright."""
    with BuildPart() as tab:
        insert(Rot(0, 90, 0) * Rot(0, 0, 90) * create_alignment_tab(params.tabs, params.profile, length=length))
        if _prints_upright(params):
            z_under = -_tab_width(params.tabs, params.profile) / 2.0
            split(bisect_by=Plane((0, 0, z_under), z_dir=(1, 0, 1)))
    return tab.part


def _build_hook_body(params: TSlotHookParams, lay: _Layout) -> Part:
    """Build the hook body lying on its side (flat on Z=0, extending to Z=plate_w)."""
    mount = params.mount
    hook = params.hook
    xform = _side_transform(lay.plate_w)
    shape = _hook_shape(params, lay)
    hook_sk = _draw_hook_2d_profile(params, lay, shape)
    safe_fillet = min(hook.edge_fillet, shape.max_edge_fillet)
    bot_chamfer = min(safe_fillet * 0.5, 0.8)

    with BuildPart() as body:
        if hook.style != "double_prong":
            # As wide as the backing plate, so the hook is centered on it and prints flat on its side.
            with BuildSketch(Plane.XY):
                insert(hook_sk.sketch)
            extrude(amount=lay.plate_w)

            # Smooth the continuous top perimeter (fillet) and build-plate edge (45° chamfer).
            if safe_fillet > 0.08:
                top_face = body.faces().sort_by(Axis.Z)[-1]
                fillet(top_face.outer_wire().edges(), radius=safe_fillet)
                if hook.corner_radius > 0.1:
                    # The chamfer cannot run around a corner rounded tighter than itself.
                    bot_chamfer = min(bot_chamfer, hook.corner_radius - 0.05)
                if bot_chamfer > 0.08:
                    bot_face = body.faces().sort_by(Axis.Z)[0]
                    chamfer(bot_face.outer_wire().edges(), length=bot_chamfer)
        else:
            # Backing plate spanning full Z = [0, plate_w] with rounded top-front corner.
            with BuildSketch(Plane.XY) as plate_sk:
                Polygon(
                    (0.0, lay.z0),
                    (mount.base_thickness, lay.z0),
                    (mount.base_thickness, lay.z_top),
                    (0.0, lay.z_top),
                    align=Align.NONE,
                )
                if shape.r_corner > 0.1:
                    fillet(plate_sk.vertices().group_by(Axis.Y)[-1].sort_by(Axis.X)[-1], radius=shape.r_corner)
            extrude(amount=lay.plate_w)

            with BuildPart() as single_prong:
                with BuildSketch(Plane.XY):
                    insert(hook_sk.sketch)
                extrude(amount=hook.hook_width)
                # Both sides match, as the prongs print standing on their lowest edges (Y = z0 here).
                if bot_chamfer > 0.08:
                    chamfer(single_prong.edges().filter_by(Axis.X).group_by(Axis.Y)[0], length=bot_chamfer)
                if safe_fillet > 0.08:
                    side_faces = single_prong.faces().filter_by(Axis.Z).sort_by(Axis.Z)
                    fillet(
                        [
                            e
                            for face in (side_faces[0], side_faces[-1])
                            for e in face.outer_wire().edges()
                            if e.center().X > mount.base_thickness - 0.5 and e.center().Y > lay.z0 + bot_chamfer + 0.05
                        ],
                        radius=safe_fillet,
                    )

            with Locations((0, 0, 0), (0, 0, lay.plate_w - hook.hook_width)):
                insert(single_prong.part)

        # Mounting interface (transformed from canonical extrusion coordinates into print frame).
        if mount.mount_type == "quarter_turn":
            assert lay.dovetail is not None
            socket = xform * create_lug_dovetail_socket(lay.dovetail)
            insert(socket, mode=Mode.SUBTRACT)
        else:
            assert lay.resolved is not None
            cutter = create_fastener_cutout(
                lay.resolved,
                depth=mount.base_thickness,
                head_face_z=mount.base_thickness,
                min_remaining_wall=_MIN_HEAD_WALL,
                slot_axis="Y",
            )
            insert(xform * Rot(0, 90, 0) * cutter, mode=Mode.SUBTRACT)
            if lay.resolved.recessed:
                insert(xform * _counterbore_roof(params, lay.resolved), mode=Mode.SUBTRACT)

            if params.tabs.enabled:
                hole_clear = lay.resolved.hole_diameter + lay.resolved.slot_elongation
                y_start = hole_clear / 2.0 + 1.5
                y_end = lay.plate_w / 2.0 - 0.5
                tab_len = min(12.0, y_end - y_start)
                if tab_len >= 3.5:
                    y_tab = y_start + tab_len / 2.0
                    tab_part = _build_tab(params, tab_len)
                    for sign in (-1.0, 1.0):
                        insert(xform * Pos(0, sign * y_tab, 0) * tab_part)

    part = body.part
    part.label = "Utility Hook"
    return part


def create(params: TSlotHookParams) -> dict[str, Part]:
    """Build the hook, and its lug for a quarter-turn mount, as mounted with the lowest point at Z=0."""
    if params.hook.reach < params.hook.arm_thickness + _MIN_OPENING:
        raise ValueError("Hook Reach is too short for the Arm Thickness: the lip would run into the backing plate.")
    lay = _layout(params)
    lift = Pos(0, 0, lay.z_lift)
    parts = {"Hook": lift * _side_transform(lay.plate_w).inverse() * _build_hook_body(params, lay)}
    if lay.dovetail is not None:
        parts["Lug"] = lift * create_tslot_quarter_turn_lug(params.lug, dovetail=lay.dovetail)
    return parts


@export_layout("3D print")
def print_flat(parts: dict[str, Part], params: TSlotHookParams) -> dict[str, Part]:
    """The hook on its side, or upright with two prongs, with its lug lying flat."""
    lay = _layout(params)
    drop = Pos(0, 0, -lay.z_lift)
    lay_down = Pos(0, 0, -lay.z0) if _prints_upright(params) else _side_transform(lay.plate_w)
    flat = {"Hook": lay_down * drop * parts["Hook"]}
    if lay.dovetail is not None:
        flat["Lug"] = orient_lug_for_print(drop * parts["Lug"], lay.dovetail)
    return flat


def reference(params: TSlotHookParams) -> Part:
    """Context T-slot extrusion bar behind the utility hook."""
    profile = params.profile
    lay = _layout(params)
    bar_len = max(60.0, lay.plate_w + 20.0)
    ref_bar = Pos(-profile.profile_width / 2.0, 0, lay.z_lift) * Rot(90, 0, 0) * reference_extrusion(profile, bar_len)
    ref_bar.label = "Reference Extrusion"
    return ref_bar


def export_filename(params: TSlotHookParams) -> str:
    style = params.hook.style.lower()
    return f"tslot_hook_{params.profile.profile_width:g}mm_{params.mount.mount_type}_{style}_{params.hook.reach:g}mm"


if __name__ == "__main__":
    from slidercad import main

    main()
