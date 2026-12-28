"""Snap-on lid for drink and food cans, in flexible or rigid plastic."""

from __future__ import annotations

from dataclasses import dataclass, replace

from build123d import *
from slidercad import group, param, register_libraries

register_libraries(__file__)

from components.pull_tab import PullTabParams, TabRim, create as create_pull_tab, floor_step, pull_tab_angular_clearance

_GROOVE_ROOF = 0.8  # plastic left above the stacking groove
_MIN_GROOVE_DEPTH = 0.4
_RIM_GAP = 0.3  # kept between the can's rim and what sits inside it
_SLOT_START = 1.5  # from the inside of the lid's top to the middle of the round end of a flex slot
_SLOT_END_RATIO = 0.8  # radius of that round end, as a share of the slot's width


@dataclass
class CoreParams:
    """The can's rim and how tightly the lid fits it."""

    rim_diameter: float = param(
        54.0,
        description="Measure across the outside of the rolled rim at the top of the can",
        unit="mm",
        min=35.0,
        max=180.0,
        step=0.2,
    )
    rim_height: float = param(
        3.0,
        description="Measure the rolled rim from its top edge down to where it tucks in underneath",
        unit="mm",
        min=1.5,
        max=8.0,
        step=0.1,
    )
    rim_thickness: float = param(
        1.8,
        description="Measure the rolled rim from its outside edge to its inside edge; the seal and stacking groove fit inside it",
        unit="mm",
        min=1.0,
        max=5.0,
        step=0.1,
        when=lambda p: p.inner_seal.enabled or p.stacking_rim.enabled,
    )
    fit_tolerance: float = param(
        -0.5,
        description="Added to the rim diameter: negative for a tight stretch fit in TPU, positive for clearance in rigid plastic",
        unit="mm",
        min=-1.5,
        max=1.5,
        step=0.05,
    )
    test_ring: bool = param(False, description="Leave out the middle of the lid for a quick print that checks the fit")


@dataclass
class LidStructureParams:
    """The lid's top and side wall."""

    top_thickness: float = param(
        1.8,
        description="How thick the flat top is; thicker is stiffer",
        unit="mm",
        min=lambda p: _min_top_thickness(p),
        max=5.0,
        step=0.2,
    )
    skirt_height: float = param(
        6.0,
        description="How far the side wall reaches down the can",
        unit="mm",
        min=lambda p: _min_skirt_height(p),
        max=20.0,
        step=0.5,
    )
    skirt_wall_thickness: float = param(
        1.8, description="A thinner wall flexes more as the lid snaps on", unit="mm", min=1.0, max=5.0, step=0.2
    )
    outer_bevel: float = param(
        1.0,
        description="Bevel around the outside edge of the top",
        unit="mm",
        min=0.0,
        max=lambda p: floor_step(_max_outer_bevel(p), 0.2),
        step=0.2,
    )
    lead_in_chamfer: float = param(
        0.8,
        description="Bevel inside the open end that guides the lid onto the can",
        unit="mm",
        min=0.0,
        max=lambda p: floor_step(_max_lead_in(p), 0.1),
        step=0.1,
    )


@dataclass
class SnapBeadParams:
    """Ridge that hooks under the can's rim."""

    enabled: bool = param(True, description="Add the ridge that holds the lid on")
    depth: float = param(
        0.8,
        description="How far the ridge reaches in; deeper holds tighter and is harder to snap on",
        unit="mm",
        min=0.1,
        max=lambda p: floor_step(_max_bead_depth(p), 0.05),
        step=0.05,
    )
    height: float = param(1.6, description="How tall the ridge is", unit="mm", min=0.6, max=4.0, step=0.1)
    offset: float | None = param(
        None,
        description="Distance from the inside of the lid's top to the ridge (Auto = just past the rim)",
        unit="mm",
        min=1.0,
        max=12.0,
        step=0.1,
    )


@dataclass
class InnerSealParams:
    """Ring that sits inside the can's rim to hold back splashes."""

    enabled: bool = param(False, description="Add the ring inside the rim")
    height: float = param(
        2.5, description="How far the ring reaches down into the can", unit="mm", min=0.8, max=8.0, step=0.1
    )
    thickness: float = param(1.2, description="Wall thickness of the ring", unit="mm", min=0.6, max=3.0, step=0.1)
    clearance: float = param(
        0.4,
        description="Gap between the ring and the inside of the rim; lower it for a tighter seal",
        unit="mm",
        min=0.0,
        max=2.5,
        step=0.1,
    )


@dataclass
class FlexSlotsParams:
    """Slots in the side wall that let a rigid lid flex over the rim."""

    enabled: bool = param(False, description="Turn on for PLA, PETG or PCTG; leave off for TPU")
    slot_width: float = param(
        1.4,
        description="How wide each slot is",
        unit="mm",
        min=0.6,
        max=lambda p: floor_step(_max_slot_width(p), 0.1),
        step=0.1,
    )
    slot_count: int = param(
        6,
        description="Slots spaced around the lid; any that would cut into the pull tab are skipped",
        min=3,
        max=16,
        step=1,
    )


@dataclass
class StackingRimParams:
    """Groove in the top that the bottom of another can sits in."""

    enabled: bool = param(False, description="Cut the groove for stacking cans; it prints without supports")
    height: float = param(
        1.2,
        label="Groove Depth",
        description="How deep the groove is; the inside of the lid is raised behind a deep one",
        unit="mm",
        min=_MIN_GROOVE_DEPTH,
        max=lambda p: floor_step(_max_groove_depth(p), 0.1),
        step=0.1,
    )
    thickness: float = param(
        2.4,
        label="Groove Width",
        description="Make it wider than the ring that the can stands on",
        unit="mm",
        min=0.8,
        max=5.0,
        step=0.2,
    )
    inset: float = param(
        3.5,
        label="Groove Inset",
        description="How far in from the lid's edge the groove starts",
        unit="mm",
        min=lambda p: _min_groove_inset(p),
        max=lambda p: floor_step(_max_groove_inset(p), 0.1),
        step=0.1,
    )


@dataclass
class CanLidParams:
    """Parameters for the can lid."""

    core: CoreParams = group(CoreParams)
    structure: LidStructureParams = group(LidStructureParams, label="Lid Structure")
    snap_bead: SnapBeadParams = group(SnapBeadParams)
    inner_seal: InnerSealParams = group(InnerSealParams)
    pull_tab: PullTabParams | None = group(PullTabParams)
    flex_slots: FlexSlotsParams = group(FlexSlotsParams)
    stacking_rim: StackingRimParams = group(StackingRimParams, label="Stacking Groove")

    def __post_init__(self) -> None:
        if self.pull_tab is not None:
            self.pull_tab = replace(self.pull_tab)
            self.pull_tab.rim = TabRim(radius=_radii(self)[1], gusset_room=_gusset_room(self))


def _ceil_step(value: float, step: float) -> float:
    return -floor_step(-value, step)


def _radii(p: CanLidParams) -> tuple[float, float]:
    """The inside and outside radius of the side wall."""
    r_inner = (p.core.rim_diameter + p.core.fit_tolerance) / 2.0
    return r_inner, r_inner + p.structure.skirt_wall_thickness


def _min_top_thickness(p: CanLidParams) -> float:
    return _MIN_GROOVE_DEPTH + _GROOVE_ROOF if p.stacking_rim.enabled else 0.8


def _top_thickness(p: CanLidParams) -> float:
    return max(p.structure.top_thickness, _min_top_thickness(p))


def _max_outer_bevel(p: CanLidParams) -> float:
    return min(3.0, _top_thickness(p) * 0.75, p.structure.skirt_wall_thickness * 0.8)


def _outer_bevel(p: CanLidParams) -> float:
    return min(p.structure.outer_bevel, _max_outer_bevel(p))


def _bead_offset(p: CanLidParams) -> float:
    return p.snap_bead.offset if p.snap_bead.offset is not None else p.core.rim_height + 0.2


def _bead_reach(p: CanLidParams) -> float:
    """The least height of the side wall that holds the snap bead, without the lead-in chamfer after it."""
    return _bead_offset(p) + p.snap_bead.height + 0.2 if p.snap_bead.enabled else 0.0


def _skirt_height(p: CanLidParams, height: float) -> float:
    """``height``, or more when the snap bead needs it: a lid without its bead does not snap on."""
    st = p.structure
    return max(height, _bead_reach(p) + min(st.lead_in_chamfer, st.skirt_wall_thickness * 0.75))


def _min_skirt_height(p: CanLidParams) -> float:
    return _ceil_step(_skirt_height(p, 4.5), 0.5)


def _max_lead_in(p: CanLidParams) -> float:
    """The largest chamfer within 40% of the side wall, which itself grows by the chamfer to hold the bead."""
    st = p.structure
    return min(2.5, st.skirt_wall_thickness * 0.75, max(st.skirt_height * 0.4, _bead_reach(p) * 0.4 / 0.6))


def _lead_in(p: CanLidParams) -> float:
    return min(p.structure.lead_in_chamfer, _max_lead_in(p))


def _gusset_room(p: CanLidParams) -> float:
    """How far down the side wall the pull tab's gusset can reach."""
    return _skirt_height(p, p.structure.skirt_height) - _lead_in(p) - 0.5


def _max_bead_depth(p: CanLidParams) -> float:
    """The deepest snap bead, which stays clear of the inner seal."""
    if not p.inner_seal.enabled:
        return 2.0
    return min(2.0, p.core.rim_thickness + p.inner_seal.clearance - _RIM_GAP)


def _bead_depth(p: CanLidParams) -> float:
    return min(p.snap_bead.depth, _max_bead_depth(p))


def _max_slot_width(p: CanLidParams) -> float:
    """The widest flex slot whose round end does not cut through the top, or into the shallowest groove."""
    below = _MIN_GROOVE_DEPTH + _GROOVE_ROOF if p.stacking_rim.enabled else 0.6
    return min(3.5, (_top_thickness(p) + _SLOT_START - below) / _SLOT_END_RATIO)


def _slot_width(p: CanLidParams) -> float:
    return min(p.flex_slots.slot_width, _max_slot_width(p))


def _slot_reach(p: CanLidParams) -> float:
    """How far inside the side wall the flex slots cut, to go through the snap bead."""
    return (_bead_depth(p) if p.snap_bead.enabled else 0.0) + _RIM_GAP


def _min_groove_inset(p: CanLidParams) -> float:
    return _ceil_step(max(1.0, _outer_bevel(p) + 0.5), 0.1)


def _max_groove_inset(p: CanLidParams) -> float:
    return min(12.0, _radii(p)[1] - p.stacking_rim.thickness - 7.0)


def _groove_radii(p: CanLidParams) -> tuple[float, float]:
    """The inside and outside radius of the stacking groove."""
    inset = min(max(p.stacking_rim.inset, _min_groove_inset(p)), _max_groove_inset(p))
    r_groove = _radii(p)[1] - inset
    return r_groove - p.stacking_rim.thickness, r_groove


def _groove_bevel(p: CanLidParams, depth: float) -> float:
    """The 45-degree bevel beside the groove's roof, which leaves only a short bridge to print."""
    return max(0.0, min(depth, p.stacking_rim.thickness / 2.0 - 0.4))


def _groove_fits(p: CanLidParams, depth: float) -> bool:
    """Whether a groove leaves a solid roof, with any backing inside the lid clear of the can's rim."""
    r_inner, _ = _radii(p)
    r_in, r_out = _groove_radii(p)
    top = _top_thickness(p)
    if p.flex_slots.enabled and r_out > r_inner - _slot_reach(p):
        slot_start = top + _SLOT_START - _slot_width(p) * _SLOT_END_RATIO
        if depth + _GROOVE_ROOF > slot_start + 1e-6:
            return False
    raised = depth + _GROOVE_ROOF - top
    if raised <= 1e-6:
        return True
    spread = raised - _groove_bevel(p, depth)
    is_inside_rim = r_out + spread <= r_inner - p.core.rim_thickness - _RIM_GAP + 1e-6
    return is_inside_rim or r_in - spread >= r_inner - 1e-6  # the side wall is backing enough


def _max_groove_depth(p: CanLidParams) -> float:
    """The deepest groove that fits, on the slider's 0.1 mm steps."""
    depths = (round(i * 0.1, 6) for i in range(30, 4, -1))
    return next((depth for depth in depths if _groove_fits(p, depth)), _MIN_GROOVE_DEPTH)


def export_filename(params: CanLidParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    dim_str = f"{params.core.rim_diameter:g}mm"
    variant = "rigid" if params.flex_slots.enabled else "tpu"
    if params.core.test_ring:
        variant = f"{variant}_test_ring"
    return f"can_lid_{dim_str}_{variant}"


def create(params: CanLidParams) -> Solid:
    """Build the can lid, top face down as it prints."""
    c = params.core
    st = params.structure
    bead = params.snap_bead
    seal = params.inner_seal
    tab = params.pull_tab
    flex = params.flex_slots
    stack = params.stacking_rim

    r_inner, r_outer = _radii(params)
    if r_inner <= 5.0:
        raise ValueError("Effective inner radius must be greater than 5 mm.")

    top_thickness = _top_thickness(params)
    skirt_height = _skirt_height(params, st.skirt_height)
    eff_lead_in = _lead_in(params)
    eff_outer_bevel = _outer_bevel(params)

    r_seal_outer = r_inner - c.rim_thickness - seal.clearance
    r_seal_inner = r_seal_outer - seal.thickness

    # Build half-cross-section polygon on Plane.XZ to revolve around Axis.Z.
    # Print orientation: Z = 0 is the flat outer face on the build plate,
    # Z = z_deck is the inner lid floor, and the skirt rises to Z = z_rim.
    z_deck = top_thickness
    z_rim = z_deck + skirt_height
    pts: list[tuple[float, float]] = [(0.0, z_deck)]

    if seal.enabled:
        seal_bevel = min(0.4, seal.thickness * 0.4, seal.height * 0.4)
        pts.extend(
            [
                (r_seal_inner, z_deck),
                (r_seal_inner, z_deck + seal.height - seal_bevel),
                (r_seal_inner + seal_bevel, z_deck + seal.height),
                (r_seal_outer - seal_bevel, z_deck + seal.height),
                (r_seal_outer, z_deck + seal.height - seal_bevel),
                (r_seal_outer, z_deck),
            ]
        )

    pts.append((r_inner, z_deck))

    if bead.enabled:
        z_b0 = z_deck + _bead_offset(params)
        z_b3 = z_b0 + bead.height
        eff_bead_depth = _bead_depth(params)
        z_b1 = z_b0 + bead.height * 0.25
        z_b2 = z_b0 + bead.height * 0.55
        pts.extend(
            [(r_inner, z_b0), (r_inner - eff_bead_depth, z_b1), (r_inner - eff_bead_depth, z_b2), (r_inner, z_b3)]
        )

    if eff_lead_in > 0:
        pts.extend([(r_inner, z_rim - eff_lead_in), (r_inner + eff_lead_in, z_rim)])
    else:
        pts.append((r_inner, z_rim))

    pts.append((r_outer, z_rim))

    if eff_outer_bevel > 0:
        pts.extend([(r_outer, eff_outer_bevel), (r_outer - eff_outer_bevel, 0.0)])
    else:
        pts.append((r_outer, 0.0))

    pts.extend([(0.0, 0.0), (0.0, z_deck)])

    with BuildPart() as lid_part:
        with BuildSketch(Plane.XZ):
            Polygon(pts)
        revolve(axis=Axis.Z)

        if stack.enabled:
            r_groove_in, r_groove_out = _groove_radii(params)
            groove_depth = min(stack.height, _max_groove_depth(params))
            groove_bevel = _groove_bevel(params, groove_depth)
            z_backing = groove_depth + _GROOVE_ROOF
            raised = z_backing - z_deck
            if raised > 1e-6 and r_groove_in < r_inner:
                # Follows the groove's roof on the inside of the lid, sloping up at 45 degrees from the top.
                foot_in, foot_out = r_groove_in + groove_bevel - raised, r_groove_out - groove_bevel + raised
                with BuildSketch(Plane.XZ):
                    Polygon(
                        (foot_in, 0.4),
                        (foot_out, 0.4),
                        (foot_out, z_deck),
                        (foot_out - raised, z_backing),
                        (foot_in + raised, z_backing),
                        (foot_in, z_deck),
                        align=None,
                    )
                revolve(axis=Axis.Z)

        if tab is not None:
            insert(
                create_pull_tab(
                    tab,
                    x_attach=r_outer,
                    top_thickness=top_thickness,
                    max_gusset_depth=_gusset_room(params),
                    outer_bevel=eff_outer_bevel,
                    rim_radius=r_outer,
                    trim_radius=r_inner + st.skirt_wall_thickness * 0.5,
                    print_orientation=True,
                ),
                mode=Mode.ADD,
            )

        if flex.enabled:
            slot_width = _slot_width(params)
            slot_root_z = z_deck + _SLOT_START
            slot_h = z_rim - slot_root_z
            slot_x_in = r_inner - _slot_reach(params)
            slot_radial_len = r_outer + 1.0 - slot_x_in
            slot_x = slot_x_in + slot_radial_len / 2.0
            tab_clear_deg = pull_tab_angular_clearance(tab, r_outer)
            for i in range(flex.slot_count):
                ang = i * (360.0 / flex.slot_count)
                if tab is not None and (ang < tab_clear_deg or ang > 360.0 - tab_clear_deg):
                    continue
                with Locations(Rotation(0, 0, ang)):
                    with Locations((slot_x, 0.0, slot_root_z + slot_h / 2.0)):
                        Box(slot_radial_len, slot_width, slot_h, mode=Mode.SUBTRACT)
                    with Locations((slot_x, 0.0, slot_root_z)):
                        Cylinder(
                            radius=slot_width * _SLOT_END_RATIO,
                            height=slot_radial_len,
                            rotation=(0, 90, 0),
                            mode=Mode.SUBTRACT,
                        )

        if stack.enabled:
            # Cut after the pull tab, whose root reaches into the top.
            with BuildSketch(Plane.XZ):
                Polygon(
                    (r_groove_in, -1.0),
                    (r_groove_out, -1.0),
                    (r_groove_out, groove_depth - groove_bevel),
                    (r_groove_out - groove_bevel, groove_depth),
                    (r_groove_in + groove_bevel, groove_depth),
                    (r_groove_in, groove_depth - groove_bevel),
                    align=None,
                )
            revolve(axis=Axis.Z, mode=Mode.SUBTRACT)

        if c.test_ring:
            gauge_inner_r = r_inner - 5.0
            if seal.enabled:
                gauge_inner_r = r_seal_inner - 2.0
            if stack.enabled:
                gauge_inner_r = min(gauge_inner_r, r_groove_in - 2.0)
            Cylinder(radius=max(5.0, gauge_inner_r), height=z_rim * 4.0, mode=Mode.SUBTRACT)

    assert lid_part.part is not None, "Failed to generate can lid"
    return lid_part.part


if __name__ == "__main__":
    from slidercad import main

    main()
