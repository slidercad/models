"""Snap-on lid for drink and food cans, in flexible or rigid plastic."""

from __future__ import annotations

from dataclasses import dataclass

from build123d import *
from slidercad import group, param, register_libraries

register_libraries(__file__)

from components.pull_tab import PullTabParams, create as create_pull_tab, pull_tab_angular_clearance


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
        description="Measure the rolled rim from its outside edge to its inside edge; the seal sits inside it",
        unit="mm",
        min=1.0,
        max=5.0,
        step=0.1,
        when={"inner_seal.enabled": True},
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
        1.8, description="How thick the flat top is; thicker is stiffer", unit="mm", min=0.8, max=5.0, step=0.2
    )
    skirt_height: float = param(
        6.0,
        description="How far the side wall reaches down the can; it grows if the snap bead needs the room",
        unit="mm",
        min=4.5,
        max=20.0,
        step=0.5,
    )
    skirt_wall_thickness: float = param(
        1.8, description="A thinner wall flexes more as the lid snaps on", unit="mm", min=1.0, max=4.5, step=0.2
    )
    outer_bevel: float = param(
        1.0, description="Bevel around the outside edge of the top", unit="mm", min=0.0, max=3.0, step=0.2
    )
    lead_in_chamfer: float = param(
        0.8,
        description="Bevel inside the open end that guides the lid onto the can",
        unit="mm",
        min=0.0,
        max=2.5,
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
        max=2.0,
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
        2.5, description="How far the ring reaches down into the can", unit="mm", min=0.8, max=8.0, step=0.2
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
    slot_width: float = param(1.4, description="How wide each slot is", unit="mm", min=0.6, max=3.5, step=0.1)
    slot_count: int = param(
        6,
        description="Slots spaced around the lid; any that would cut into the pull tab are skipped",
        min=3,
        max=16,
        step=1,
    )


@dataclass
class StackingRimParams:
    """Raised ring on top for stacking cans."""

    enabled: bool = param(False, description="Add the raised ring; the lid then needs supports under its top")
    height: float = param(
        1.5, description="How far the ring stands above the lid", unit="mm", min=0.5, max=4.0, step=0.2
    )
    thickness: float = param(1.4, description="Wall thickness of the ring", unit="mm", min=0.8, max=3.5, step=0.2)
    inset: float = param(
        3.5, description="How far in from the lid's edge the ring sits", unit="mm", min=1.5, max=12.0, step=0.5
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
    stacking_rim: StackingRimParams = group(StackingRimParams)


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

    r_inner = (c.rim_diameter + c.fit_tolerance) / 2.0
    if r_inner <= 5.0:
        raise ValueError("Effective inner radius must be greater than 5 mm.")
    r_outer = r_inner + st.skirt_wall_thickness

    eff_lead_in = min(st.lead_in_chamfer, st.skirt_wall_thickness * 0.75, st.skirt_height * 0.4)
    eff_outer_bevel = min(st.outer_bevel, st.top_thickness * 0.75, st.skirt_wall_thickness * 0.8)

    r_seal_outer = r_inner - c.rim_thickness - seal.clearance
    r_seal_inner = r_seal_outer - seal.thickness
    has_seal = seal.enabled and (r_seal_inner > 2.0) and (seal.height > 0.2)

    r_stack_outer = r_outer - stack.inset
    r_stack_inner = r_stack_outer - stack.thickness
    has_stack = stack.enabled and (r_stack_inner > 2.0) and (r_stack_outer < (r_outer - eff_outer_bevel - 0.1))

    bead_offset = bead.offset if bead.offset is not None else (c.rim_height + 0.2)
    has_bead = bead.enabled and bead.depth > 0 and bead_offset > 0.2

    # A lid without its bead does not snap on, so the skirt grows to hold one.
    skirt_height = st.skirt_height
    if has_bead:
        skirt_height = max(skirt_height, bead_offset + bead.height + eff_lead_in + 0.2)

    # Build half-cross-section polygon on Plane.XZ to revolve around Axis.Z.
    # Print orientation: Z = 0 is the flat outer face on the build plate,
    # Z = z_deck is the inner lid floor, and the skirt rises to Z = z_rim.
    z_deck = st.top_thickness
    z_rim = z_deck + skirt_height
    pts: list[tuple[float, float]] = [(0.0, z_deck)]

    if has_seal:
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

    if has_bead:
        z_b0 = z_deck + bead_offset
        z_b3 = z_b0 + bead.height
        eff_bead_depth = min(bead.depth, r_inner - 2.0)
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

    if has_stack:
        pts.extend(
            [(r_stack_outer, 0.0), (r_stack_outer, -stack.height), (r_stack_inner, -stack.height), (r_stack_inner, 0.0)]
        )

    pts.extend([(0.0, 0.0), (0.0, z_deck)])

    with BuildPart() as lid_part:
        with BuildSketch(Plane.XZ):
            Polygon(pts)
        revolve(axis=Axis.Z)

        if tab is not None:
            insert(
                create_pull_tab(
                    tab,
                    x_attach=r_outer,
                    top_thickness=st.top_thickness,
                    max_gusset_depth=skirt_height - eff_lead_in - 0.5,
                    outer_bevel=eff_outer_bevel,
                    rim_radius=r_outer,
                    trim_radius=r_inner + st.skirt_wall_thickness * 0.5,
                    print_orientation=True,
                ),
                mode=Mode.ADD,
            )

        if flex.enabled and flex.slot_count > 0:
            slot_h = max(2.0, skirt_height - 1.5)
            slot_root_r = flex.slot_width * 0.8
            slot_radial_len = st.skirt_wall_thickness * 4.0
            slot_root_z = z_rim - slot_h
            tab_clear_deg = pull_tab_angular_clearance(tab, r_outer)
            for i in range(flex.slot_count):
                ang = i * (360.0 / flex.slot_count)
                if tab is not None and (ang < tab_clear_deg or ang > 360.0 - tab_clear_deg):
                    continue
                with Locations(Rotation(0, 0, ang)):
                    with Locations((r_outer, 0.0, slot_root_z + slot_h / 2.0)):
                        Box(slot_radial_len, flex.slot_width, slot_h, mode=Mode.SUBTRACT)
                    with Locations((r_outer, 0.0, slot_root_z)):
                        Cylinder(radius=slot_root_r, height=slot_radial_len, rotation=(0, 90, 0), mode=Mode.SUBTRACT)

        if c.test_ring:
            gauge_inner_r = max(5.0, (r_seal_inner - 2.0) if has_seal else (r_inner - 5.0))
            with BuildSketch(Plane.XY):
                Circle(radius=gauge_inner_r)
            extrude(amount=(z_rim + stack.height) * 2.0, both=True, mode=Mode.SUBTRACT)

    assert lid_part.part is not None, "Failed to generate can lid"
    # The stacking rim stands out from the top, which faces the bed, so rest the lid on the rim.
    return lid_part.part.moved(Location((0.0, 0.0, -lid_part.part.bounding_box().min.Z)))


if __name__ == "__main__":
    from slidercad import main

    main()
