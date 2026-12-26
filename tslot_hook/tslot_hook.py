"""Hook for hanging cables, hoses and tools from T-slot extrusion."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from build123d import (
    Align,
    Axis,
    BuildPart,
    BuildSketch,
    Compound,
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
from helpers.fasteners import ResolvedFastener, create_fastener_cutout, resolve_fastener
from helpers.tslot import AlignmentTabParams, TSlotFastenerParams, create_alignment_tab
from specs.tslot_profile import TSlotProfileParams

MODEL_NAME: str = "T-Slot Utility Hook"


def _hook_profile_compatible(profile: TSlotProfileParams, p: TSlotHookParams) -> str | None:
    if p.mount.mount_type == "quarter_turn":
        return lug_profile_compatible(profile, p.lug)
    return None


@dataclass
class HookMountParams:
    """How the hook attaches, and which parts to export."""

    mount_type: Literal["quarter_turn", "bolted"] = param(
        "quarter_turn", label="Mount Type", description="Quarter turn needs no hardware; bolted suits heavier loads"
    )
    part_mode: Literal["print_plate", "assembled", "hook", "lug"] = param(
        "print_plate",
        label="Part Output",
        description="Both parts ready to print, an assembled view, or one part",
        when={"mount_type": "quarter_turn"},
    )
    base_height: float = param(
        34.0,
        label="Backing Plate Height",
        description="Vertical height of the backing plate against the extrusion",
        unit="mm",
        min=22.0,
        max=80.0,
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
        min=12.0,
        max=120.0,
        step=1.0,
    )
    lip_height: float = param(
        16.0,
        label="Upward Lip Height",
        description="Height of the upward retention tip above the hook arm",
        unit="mm",
        min=6.0,
        max=50.0,
        step=1.0,
    )
    hook_width: float = param(
        14.0,
        label="Hook Prong Width",
        description="Width of each hook prong along the extrusion slot",
        unit="mm",
        min=10.0,
        max=40.0,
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
        min=6.0,
        max=60.0,
        step=1.0,
        when={"style": "double_prong"},
    )
    gusset_size: float = param(
        10.0,
        label="Root Gusset Size",
        description="Diagonal brace where the arm meets the plate; 0 removes it",
        unit="mm",
        min=0.0,
        max=30.0,
        step=0.5,
    )
    bend_radius: float | None = param(
        None,
        label="Inner Bend Radius",
        description="Auto uses a wide curve for J hooks and a tight one for L hooks",
        unit="mm",
        min=1.0,
        max=40.0,
        step=0.5,
    )
    root_fillet: float = param(
        5.0,
        label="Root Transition Fillet",
        description="Smooths where the arm and gusset meet the backing plate",
        unit="mm",
        min=0.0,
        max=15.0,
        step=0.5,
    )
    corner_radius: float = param(
        3.0,
        label="Backing Corner Radius",
        description="Rounding radius on the top front corner of the backing plate",
        unit="mm",
        min=0.0,
        max=10.0,
        step=0.5,
    )
    edge_fillet: float = param(
        1.5,
        label="Edge Smoothing",
        description="Rounds the top edges; the bed side gets a matching chamfer",
        unit="mm",
        min=0.0,
        max=4.0,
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


@dataclass(frozen=True)
class _Layout:
    resolved: ResolvedFastener | None
    dovetail: DovetailSpec | None
    plate_w: float
    plate_h: float
    z0: float
    z_top: float
    z_bolt: float
    max_gusset_z: float


def _layout(params: TSlotHookParams) -> _Layout:
    profile = params.profile
    mount = params.mount
    hook = params.hook

    arm_span_y = 2.0 * hook.hook_width + hook.prong_gap if hook.style == "double_prong" else hook.hook_width

    if mount.mount_type == "bolted":
        resolved = resolve_fastener(params.fastener, auto_bolt=profile.default_bolt)
        hole_clear = resolved.hole_diameter + resolved.slot_elongation
        # The head recess is slotted too, so the walls beside it need the elongation added.
        min_w = resolved.head_diameter + resolved.slot_elongation + 6.0
        if params.tabs.enabled:
            min_w = max(min_w, hole_clear + 2.0 * 4.5 + 4.0)
        plate_w = max(arm_span_y, min_w)
        # Keep the bolt centerline at Z=0 so bolt and alignment tabs mate with the horizontal slot.
        z_bolt = 0.0
        z_top = max(resolved.head_diameter / 2.0 + 3.5, profile.slot_opening / 2.0 + 3.0)
        min_h = z_top + resolved.head_diameter / 2.0 + hook.arm_thickness + 4.0
        plate_h = max(mount.base_height, min_h)
        z0 = z_top - plate_h
        max_gusset_z = (z_bolt - resolved.head_diameter / 2.0 - 2.0) - (z0 + hook.arm_thickness)
        dovetail = None
    else:
        resolved = None
        min_w = profile.slot_opening + 4.5
        plate_w = max(arm_span_y, min_w)
        plate_h = max(mount.base_height, hook.arm_thickness + 14.0)
        z0 = -plate_h / 2.0
        z_top = plate_h / 2.0
        z_bolt = 0.0
        max_gusset_z = plate_h - hook.arm_thickness - 3.0
        dt_max_depth = max(2.2, min(4.0, mount.base_thickness - 2.4))
        dt_max_flare = max(1.2, min(3.0, (plate_h / 2.0 - profile.slot_opening / 2.0) - 2.5))
        dovetail = compute_dovetail_spec(
            params.lug,
            profile,
            slide_axis="Y",
            max_depth=dt_max_depth,
            max_flare=dt_max_flare,
            open_y_extent=plate_w,
            open_side="-Y",
        )

    return _Layout(
        resolved=resolved,
        dovetail=dovetail,
        plate_w=plate_w,
        plate_h=plate_h,
        z0=z0,
        z_top=z_top,
        z_bolt=z_bolt,
        max_gusset_z=max_gusset_z,
    )


def _print_transform(plate_w: float) -> Location:
    """Map canonical (X, Y, Z) -> print-plate (X, Z, plate_w/2 - Y) lying flat on Z=0."""
    return Pos(0, 0, plate_w / 2.0) * Rot(-90, 0, 0)


def _draw_hook_2d_profile(
    hook: HookBodyParams, *, base_t: float, y0: float, y_top: float, max_gusset_y: float, include_backing_plate: bool
) -> BuildSketch:
    """Draw a smooth unified 2D hook profile in Plane.XY (X = reach, Y = vertical height)."""
    t = hook.arm_thickness
    x_start = 0.0 if include_backing_plate else base_t - 1.5
    x_tip = base_t + hook.reach
    y_arm_top = y0 + t
    y_lip_top = y_arm_top + hook.lip_height

    gx = min(hook.gusset_size, max(0.0, hook.reach - t - 3.0))
    gy = min(hook.gusset_size, max(0.0, max_gusset_y))
    has_gusset = hook.gusset_size > 0.5 and gx > 1.0 and gy > 1.0

    # Build one unified CCW outer contour so every bend and root transition can be smoothly filleted.
    pts: list[tuple[float, float]] = [
        (x_start, y0),
        (x_tip, y0),
        (x_tip, y_lip_top),
        (x_tip - t, y_lip_top),
        (x_tip - t, y_arm_top),
    ]
    if has_gusset:
        pts.append((base_t + gx, y_arm_top))
        pts.append((base_t, y_arm_top + gy))
    else:
        pts.append((base_t, y_arm_top))

    if include_backing_plate:
        pts.append((base_t, y_top))
        pts.append((0.0, y_top))
    else:
        pts.append((x_start, y_arm_top + (gy if has_gusset else 0.0)))

    r_tip = min(t / 2.0 - 0.05, hook.lip_height * 0.45)
    clear_x = max(0.5, (x_tip - t) - (base_t + (gx if has_gusset else 0.0)))
    clear_y = max(0.5, hook.lip_height - r_tip)

    # The widest inner bend that the arm and lip leave room for; a wider fillet fails.
    r_fit = min(clear_x * 0.85, clear_y * 0.88)

    if hook.bend_radius is not None:
        r_inner = min(hook.bend_radius, r_fit)
        r_outer = min(r_inner + t, hook.reach * 0.85, (t + hook.lip_height - r_tip) * 0.9)
    elif hook.style == "L":
        r_inner = min(2.0, clear_x * 0.3, clear_y * 0.3)
        r_outer = min(r_inner + t * 0.55, hook.reach * 0.32, (t + hook.lip_height - r_tip) * 0.45)
    else:
        # Sweeping concentric J-curve maintaining constant arm thickness around the bend.
        r_inner = min(max(4.0, clear_x * 0.72), max(4.0, clear_y * 0.78), r_fit)
        r_outer = min(r_inner + t, hook.reach * 0.78, (t + hook.lip_height - r_tip) * 0.88)

    with BuildSketch(Plane.XY) as sk:
        Polygon(*pts, align=Align.NONE)

        # 1. Semicircular rounded tip.
        # By X too: the gusset's top corner is as high as the tip when the lip is as tall as the gusset.
        v_tip = [v for v in sk.vertices() if abs(v.Y - y_lip_top) < 0.05 and v.X > x_tip - t - 0.05]
        if v_tip and r_tip > 0.1:
            fillet(v_tip, radius=r_tip)

        # 2. Outer and inner bend curves (distinct J vs L silhouettes).
        v_outer = [v for v in sk.vertices() if abs(v.X - x_tip) < 0.05 and abs(v.Y - y0) < 0.05]
        if v_outer and r_outer > 0.1:
            fillet(v_outer, radius=r_outer)

        v_inner = [v for v in sk.vertices() if abs(v.X - (x_tip - t)) < 0.05 and abs(v.Y - y_arm_top) < 0.05]
        if v_inner and r_inner > 0.1:
            fillet(v_inner, radius=r_inner)

        # 3. Backing plate top-front corner rounding.
        r_corner = 0.0
        if include_backing_plate and hook.corner_radius > 0.1:
            rem_top = y_top - (y_arm_top + (gy if has_gusset else 0.0))
            r_corner = min(hook.corner_radius, base_t * 0.45, max(0.0, rem_top * 0.45))
            v_top_front = [v for v in sk.vertices() if abs(v.X - base_t) < 0.05 and abs(v.Y - y_top) < 0.05]
            if v_top_front and r_corner > 0.1:
                fillet(v_top_front, radius=r_corner)

        # 4. Smooth concave root / gusset transition fillets.
        if hook.root_fillet > 0.1:
            if has_gusset:
                diag_len = (gx**2 + gy**2) ** 0.5
                rem_arm = max(0.0, clear_x - r_inner)
                r_g_arm = min(hook.root_fillet, rem_arm * 0.75, diag_len * 0.4)
                v_g_arm = [v for v in sk.vertices() if abs(v.X - (base_t + gx)) < 0.05 and abs(v.Y - y_arm_top) < 0.05]
                if v_g_arm and r_g_arm > 0.15:
                    fillet(v_g_arm, radius=r_g_arm)

                if include_backing_plate:
                    rem_plate = max(0.0, (y_top - r_corner) - (y_arm_top + gy))
                    r_g_plate = min(hook.root_fillet, rem_plate * 0.75, diag_len * 0.4)
                    v_g_plate = [
                        v for v in sk.vertices() if abs(v.X - base_t) < 0.05 and abs(v.Y - (y_arm_top + gy)) < 0.05
                    ]
                    if v_g_plate and r_g_plate > 0.15:
                        fillet(v_g_plate, radius=r_g_plate)
            elif include_backing_plate:
                rem_arm = max(0.0, clear_x - r_inner)
                rem_plate = max(0.0, (y_top - r_corner) - y_arm_top)
                r_root = min(hook.root_fillet, rem_arm * 0.75, rem_plate * 0.75)
                v_root = [v for v in sk.vertices() if abs(v.X - base_t) < 0.05 and abs(v.Y - y_arm_top) < 0.05]
                if v_root and r_root > 0.15:
                    fillet(v_root, radius=r_root)

    return sk


def _build_hook_body(params: TSlotHookParams, lay: _Layout) -> Part:
    """Build the hook body directly in print orientation (flat on Z=0, extending to Z=plate_w)."""
    profile = params.profile
    mount = params.mount
    hook = params.hook
    xform = _print_transform(lay.plate_w)

    unified_single = hook.style != "double_prong" and abs(lay.plate_w - hook.hook_width) < 1e-3

    with BuildPart() as body:
        if unified_single:
            sk = _draw_hook_2d_profile(
                hook,
                base_t=mount.base_thickness,
                y0=lay.z0,
                y_top=lay.z_top,
                max_gusset_y=lay.max_gusset_z,
                include_backing_plate=True,
            )
            with BuildSketch(Plane.XY):
                insert(sk.sketch)
            extrude(amount=lay.plate_w)

            # Smooth the continuous top perimeter (fillet) and build-plate edge (45° chamfer).
            safe_fillet = min(hook.edge_fillet, hook.arm_thickness * 0.3, lay.plate_w * 0.3)
            if safe_fillet > 0.08:
                top_face = body.faces().sort_by(Axis.Z)[-1]
                fillet(top_face.outer_wire().edges(), radius=safe_fillet)
                bot_chamfer = min(safe_fillet * 0.5, 0.8)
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
                r_c = min(hook.corner_radius, mount.base_thickness * 0.45, lay.plate_h * 0.25)
                if r_c > 0.1:
                    v_c = [
                        v
                        for v in plate_sk.vertices()
                        if abs(v.X - mount.base_thickness) < 0.05 and abs(v.Y - lay.z_top) < 0.05
                    ]
                    if v_c:
                        fillet(v_c, radius=r_c)
            extrude(amount=lay.plate_w)

            prong_sk = _draw_hook_2d_profile(
                hook,
                base_t=mount.base_thickness,
                y0=lay.z0,
                y_top=lay.z_top,
                max_gusset_y=lay.max_gusset_z,
                include_backing_plate=False,
            )
            with BuildPart() as single_prong:
                with BuildSketch(Plane.XY):
                    insert(prong_sk.sketch)
                extrude(amount=hook.hook_width)
                safe_f = min(hook.edge_fillet, hook.arm_thickness * 0.28, hook.hook_width * 0.28)
                if safe_f > 0.08:
                    p_top = single_prong.faces().sort_by(Axis.Z)[-1]
                    top_edges = [e for e in p_top.outer_wire().edges() if e.center().X > mount.base_thickness - 0.5]
                    if top_edges:
                        fillet(top_edges, radius=safe_f)
                    p_bot = single_prong.faces().sort_by(Axis.Z)[0]
                    bot_edges = [e for e in p_bot.outer_wire().edges() if e.center().X > mount.base_thickness - 0.5]
                    bot_c = min(safe_f * 0.5, 0.8)
                    if bot_edges and bot_c > 0.08:
                        chamfer(bot_edges, length=bot_c)

            if hook.style == "double_prong":
                z_positions = [0.0, lay.plate_w - hook.hook_width]
            else:
                # Place narrow single prong flush with Z=0 so it sits flat on the build plate.
                z_positions = [0.0]

            for zp in z_positions:
                with Locations((0, 0, zp)):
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
                min_remaining_wall=2.0,
                slot_axis="Y",
            )
            insert(xform * Pos(0, 0, lay.z_bolt) * Rot(0, 90, 0) * cutter, mode=Mode.SUBTRACT)

            if params.tabs.enabled:
                hole_clear = lay.resolved.hole_diameter + lay.resolved.slot_elongation
                y_start = hole_clear / 2.0 + 1.5
                y_end = lay.plate_w / 2.0 - 0.5
                tab_len = min(12.0, y_end - y_start)
                if tab_len >= 3.5:
                    y_tab = y_start + tab_len / 2.0
                    tab_part = create_alignment_tab(params.tabs, profile, length=tab_len)
                    for sign in (-1.0, 1.0):
                        insert(xform * Pos(0, sign * y_tab, 0) * Rot(0, 90, 0) * Rot(0, 0, 90) * tab_part)

    part = body.part
    part.label = "Utility Hook"
    return part


def create_tslot_hook(params: TSlotHookParams) -> Part | Compound:
    """Build a support-free 2-piece quarter-turn or bolted T-slot utility hook."""
    lay = _layout(params)
    mount = params.mount

    if mount.mount_type == "bolted":
        return _build_hook_body(params, lay)

    assert lay.dovetail is not None
    mode = mount.part_mode

    if mode == "hook":
        return _build_hook_body(params, lay)

    lug_assembled = create_tslot_quarter_turn_lug(params.lug, dovetail=lay.dovetail)

    if mode == "lug":
        return orient_lug_for_print(lug_assembled, lay.dovetail)

    hook_body = _build_hook_body(params, lay)
    xform = _print_transform(lay.plate_w)

    if mode == "assembled":
        lug_in_place = xform * lug_assembled
        lug_in_place.label = "Quarter-Turn Lug Insert"
        return Compound(children=[hook_body, lug_in_place])

    # Default: "print_plate" — hook body and flat lug insert side-by-side on Z=0.
    flat_lug = orient_lug_for_print(lug_assembled, lay.dovetail)
    lug_bb = flat_lug.bounding_box()
    hook_bb = hook_body.bounding_box()
    placed_lug = Pos(-lug_bb.min.X, hook_bb.max.Y + 8.0 - lug_bb.min.Y, 0) * flat_lug
    placed_lug.label = "Quarter-Turn Lug Insert"
    return Compound(children=[hook_body, placed_lug])


def preview_tslot_hook(params: TSlotHookParams) -> Part:
    """Context T-slot extrusion bar behind the utility hook."""
    profile = params.profile
    lay = _layout(params)

    if params.mount.mount_type == "quarter_turn" and params.mount.part_mode == "lug":
        assert lay.dovetail is not None
        canonical_bar = Pos(-profile.profile_width / 2.0, 0, 0) * Rot(90, 0, 0) * reference_extrusion(profile, 60.0)
        ref_bar = orient_lug_for_print(canonical_bar, lay.dovetail)
        ref_bar.label = "Reference Extrusion"
        return ref_bar

    canonical_bar = (
        Pos(-profile.profile_width / 2.0, 0, 0)
        * Rot(90, 0, 0)
        * reference_extrusion(profile, max(60.0, lay.plate_w + 20.0))
    )
    ref_bar = _print_transform(lay.plate_w) * canonical_bar
    ref_bar.label = "Reference Extrusion"
    return ref_bar


def export_filename(params: TSlotHookParams) -> str:
    style = params.hook.style.lower()
    suffix = f"_{params.mount.part_mode}" if params.mount.mount_type == "quarter_turn" else ""
    return (
        f"tslot_hook_{params.profile.profile_width:g}mm_"
        f"{params.mount.mount_type}_{style}_{params.hook.reach:g}mm{suffix}"
    )


if __name__ == "__main__":
    from slidercad import main

    main()
