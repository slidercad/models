"""Pull tab for lids, with grip grooves and an optional hanging hole."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import ClassVar

from build123d import *
from slidercad import param

# ==============================================================================
# SliderCAD Discovery
# ==============================================================================
__role__ = "component"


_HOLE_WALL = 1.8  # plastic left around the hanging hole
_MIN_HOLE = 2.0


def floor_step(value: float, step: float) -> float:
    """``value`` rounded down to a multiple of ``step``, for a slider limit."""
    return round(math.floor(value / step + 1e-9) * step, 6)


@dataclass(frozen=True)
class TabRim:
    """The round lid a tab is on, which limits its sliders."""

    radius: float
    gusset_room: float  # how far a gusset can reach down inside the skirt


@dataclass
class PullTabParams:
    """Tab for pulling the lid off."""

    # A model with a tab on a round lid sets this on its own copy. Not a parameter, so it is never shown or saved.
    rim: ClassVar[TabRim | None] = None

    length: float = param(
        6.0, description="How far the tab sticks out from the lid", unit="mm", min=3.0, max=25.0, step=0.5
    )
    width: float = param(
        16.0,
        description="How wide the tab is",
        unit="mm",
        min=8.0,
        max=lambda p: _max_width(p.rim and p.rim.radius),
        step=1.0,
    )
    root_fillet: float = param(
        4.0,
        description="Curve where the tab's sides meet the lid (0 = straight)",
        unit="mm",
        min=0.0,
        max=lambda p: _root_fillet_limit(p),
        step=0.5,
    )
    gusset_depth: float = param(
        2.0,
        description="How far the support under the tab reaches down; deeper is stronger",
        unit="mm",
        min=0.0,
        max=lambda p: _gusset_depth_limit(p),
        step=0.5,
    )
    grip_ribs: bool = param(True, description="Cut grip grooves into the tab")
    hanging_hole: bool = param(
        False, description="Cut a hole for hanging the lid on a peg", when=lambda p: _max_hole_diameter(p) >= _MIN_HOLE
    )
    hole_diameter: float = param(
        3.5,
        description="Make it a little larger than the peg",
        unit="mm",
        min=_MIN_HOLE,
        max=lambda p: max(_MIN_HOLE, _max_hole_diameter(p)),
        step=0.5,
        when=lambda p: p.hanging_hole and _max_hole_diameter(p) >= _MIN_HOLE,
    )


def _max_width(rim_radius: float | None) -> float:
    """The widest tab whose sides still meet a round lid well clear of its widest point."""
    return 50.0 if rim_radius is None else min(50.0, floor_step(rim_radius * 1.7, 1.0))


def _tip_radius(length: float, width: float) -> float:
    return min(3.5, width / 2.0 * 0.85, max(0.5, length * 0.45))


def _max_root_fillet(length: float, width: float, rim_radius: float | None) -> float:
    """The largest root fillet that ends before the rounding of the tip starts."""
    straight = length - _tip_radius(length, width)
    if rim_radius is None:
        return max(0.0, straight - 0.2)
    # The fillet is tangent to the rim, so its center is rim_radius + fillet from the middle of the lid.
    half_w = width / 2.0
    x_max = rim_radius + straight - 0.1
    return max(0.0, (x_max**2 - rim_radius**2 + half_w**2) / (2.0 * (rim_radius - half_w)))


def _root_fillet_limit(params: PullTabParams) -> float:
    if params.rim is None:
        # The straight example rim holds less than a round lid. Offer at least the default that suits a lid.
        fits = max(4.0, _max_root_fillet(params.length, params.width, None))
    else:
        width = min(params.width, _max_width(params.rim.radius))
        fits = _max_root_fillet(params.length, width, params.rim.radius)
    return min(15.0, floor_step(fits, 0.5))


def _gusset_depth_limit(params: PullTabParams) -> float:
    return 8.0 if params.rim is None else max(0.0, min(8.0, floor_step(params.rim.gusset_room, 0.5)))


def _max_hole_diameter(params: PullTabParams) -> float:
    """The largest hanging hole that leaves a wall around it and stays off the lid."""
    return min(10.0, floor_step(min(params.length - _HOLE_WALL - 0.1, params.width - 2.0 * _HOLE_WALL), 0.5))


def _flared_tab_sketch(
    *,
    x_attach: float,
    length: float,
    width: float,
    root_fillet: float,
    rim_radius: float | None,
    inward_offset: float = 0.0,
) -> Face:
    """Build a 2D flared pull-tab face protruding along +X from `x_attach`.

    When `rim_radius` is provided, the concave root fillets are computed to be
    G1-tangent to the circular rim of radius `rim_radius` centered at `(0, 0)`
    (with `x_attach == rim_radius`). When `rim_radius` is `None`, they are
    computed to be G1-tangent to a straight vertical rim at `x = x_attach`.

    `inward_offset` shrinks the outer contour uniformly inward by that distance
    while preserving the exact concave fillet centers `(x_c, y_c)`, so lofting
    from `inward_offset=b` to `inward_offset=0` produces a seamless 45° bevel
    that blends flush into a lid's outer perimeter chamfer.
    """
    b = max(0.0, inward_offset)
    half_w = width / 2.0
    x_tip = x_attach + length
    # Internal boolean overlap inside the lid wall/deck (not user-visible)
    internal_overlap = min(4.0, max(1.5, x_attach * 0.2))
    x_back = max(0.0, x_attach - internal_overlap)
    tip_r = _tip_radius(length, width)

    r_f = min(root_fillet, _max_root_fillet(length, width, rim_radius))
    use_flare = r_f > 0.15
    if use_flare:
        r_f_eff = r_f + b
        half_w_eff = half_w - b
        y_c = half_w + r_f
        if rim_radius is not None:
            r_rim_eff = rim_radius - b
            x_side_start = math.sqrt((rim_radius + r_f) ** 2 - y_c**2)
            tx = x_side_start * r_rim_eff / (r_rim_eff + r_f_eff)
            ty = y_c * r_rim_eff / (r_rim_eff + r_f_eff)
            a_mid = (math.atan2(ty - y_c, tx - x_side_start) - math.pi / 2.0) / 2.0
        else:
            x_side_start = x_attach + r_f
            tx = x_attach - b
            ty = y_c
            a_mid = -math.pi * 0.75
        mx = x_side_start + r_f_eff * math.cos(a_mid)
        my = y_c + r_f_eff * math.sin(a_mid)

    with BuildSketch(Plane.XY) as sk:
        if not use_flare:
            eff_w = max(0.5, width - 2.0 * b)
            eff_x_tip = x_tip - b
            eff_tip_r = max(0.2, min(tip_r - b, eff_w * 0.45))
            total_len = max(0.5, eff_x_tip - x_back)
            with Locations((x_back + total_len / 2.0, 0.0)):
                RectangleRounded(total_len, eff_w, radius=eff_tip_r)
        else:
            eff_x_tip = x_tip - b
            eff_tip_r = max(0.2, min(tip_r - b, half_w_eff * 0.85))
            x_t = eff_x_tip - eff_tip_r
            y_t = half_w_eff - eff_tip_r
            c45 = math.cos(math.pi / 4.0)
            s45 = math.sin(math.pi / 4.0)
            top_tip_mid = (x_t + eff_tip_r * c45, y_t + eff_tip_r * s45)
            bot_tip_mid = (x_t + eff_tip_r * c45, -(y_t + eff_tip_r * s45))
            x_root_back = min(x_back, tx - 0.5) if rim_radius is None else max(0.0, min(x_back, tx - 0.5))

            with BuildLine():
                Line((x_root_back, ty), (tx, ty))
                ThreePointArc((tx, ty), (mx, my), (x_side_start, half_w_eff))
                Line((x_side_start, half_w_eff), (x_t, half_w_eff))
                ThreePointArc((x_t, half_w_eff), top_tip_mid, (eff_x_tip, y_t))
                if y_t > 1e-4:
                    Line((eff_x_tip, y_t), (eff_x_tip, -y_t))
                ThreePointArc((eff_x_tip, -y_t), bot_tip_mid, (x_t, -half_w_eff))
                Line((x_t, -half_w_eff), (x_side_start, -half_w_eff))
                ThreePointArc((x_side_start, -half_w_eff), (mx, -my), (tx, -ty))
                Line((tx, -ty), (x_root_back, -ty))
                Line((x_root_back, -ty), (x_root_back, ty))
            make_face()

    assert sk.sketch is not None
    return sk.face()


def pull_tab_angular_clearance(tab: PullTabParams | None, r_outer: float, margin: float = 3.0) -> float:
    """Return half-angle (degrees) around +X occupied by the tab including its root flare."""
    if tab is None:
        return 0.0
    width = min(tab.width, _max_width(r_outer))
    half_span = width / 2.0 + min(tab.root_fillet, _max_root_fillet(tab.length, width, r_outer)) + margin
    return math.degrees(math.atan2(half_span, max(1.0, r_outer)))


# The piece of lid rim the tab is drawn against when it is opened on its own.
EXAMPLE_X_ATTACH: float = 6.0
DEFAULT_TOP_THICKNESS: float = 2.0


def _rim_size(params: PullTabParams, top_thickness: float) -> tuple[float, float]:
    """Width and height of a piece of rim that reaches past the tab on every side."""
    width = params.width + 2.0 * params.root_fillet + 8.0
    height = top_thickness + max(params.gusset_depth, 2.5) + 1.5
    return width, height


def _example_rim(params: PullTabParams, top_thickness: float, z_base: float) -> Part:
    width, height = _rim_size(params, top_thickness)
    with BuildPart(mode=Mode.PRIVATE) as rim:
        with BuildSketch(Plane.XY.offset(z_base)):
            with Locations((EXAMPLE_X_ATTACH - 2.0, 0.0)):
                Rectangle(4.0, width)
        extrude(amount=height)
    return rim.part


def _example_location(params: PullTabParams) -> Location:
    """Center the tab on the origin when it is opened on its own."""
    return Location((-(EXAMPLE_X_ATTACH + params.length / 2.0), 0.0, 0.0))


def create(
    params: PullTabParams,
    *,
    x_attach: float | None = None,
    top_thickness: float = DEFAULT_TOP_THICKNESS,
    max_gusset_depth: float | None = None,
    outer_bevel: float = 0.8,
    rim_radius: float | None = None,
    trim_solid: Solid | None = None,
    trim_radius: float | None = None,
    print_orientation: bool = True,
    location: Location | None = None,
) -> Part:
    """Build the pull tab.

    With ``x_attach`` it returns a solid to union onto a lid at that distance from the center.
    Without it, the tab is centered and fits the example rim that ``reference`` draws.

    With ``print_orientation=True`` the flat outer face sits at Z = 0 and the gusset rises from
    it, as a lid prints. Otherwise that face is at Z = ``top_thickness`` and the gusset hangs down.
    """
    standalone = x_attach is None
    params = replace(params, width=min(params.width, _max_width(rim_radius)))
    eff_x_attach = EXAMPLE_X_ATTACH if x_attach is None else x_attach

    stub_width, stub_height = _rim_size(params, top_thickness)

    eff_trim_solid = trim_solid
    stub_z_base = 0.0 if print_orientation else (top_thickness - stub_height)
    if standalone and eff_trim_solid is None:
        with BuildPart(mode=Mode.PRIVATE) as trim_part:
            with Locations((eff_x_attach - 4.0, 0.0, stub_z_base + stub_height / 2.0)):
                Box(5.0, stub_width + 4.0, stub_height + 2.0)
        eff_trim_solid = trim_part.part

    eff_gusset_depth = params.gusset_depth
    if max_gusset_depth is not None:
        eff_gusset_depth = min(eff_gusset_depth, max(0.0, max_gusset_depth))
    eff_bevel = min(max(0.0, outer_bevel), top_thickness * 0.85, params.width * 0.35, params.length * 0.4)

    with BuildPart(mode=Mode.PRIVATE) as tab_part:
        tab_face = _flared_tab_sketch(
            x_attach=eff_x_attach,
            length=params.length,
            width=params.width,
            root_fillet=params.root_fillet,
            rim_radius=rim_radius,
            inward_offset=0.0,
        )
        if eff_bevel > 0.05:
            bevel_face = _flared_tab_sketch(
                x_attach=eff_x_attach,
                length=params.length,
                width=params.width,
                root_fillet=params.root_fillet,
                rim_radius=rim_radius,
                inward_offset=eff_bevel,
            )
            if print_orientation:
                with BuildSketch(Plane.XY, mode=Mode.PRIVATE) as sk_bev_lo:
                    insert(bevel_face)
                with BuildSketch(Plane.XY.offset(eff_bevel), mode=Mode.PRIVATE) as sk_bev_hi:
                    insert(tab_face)
                loft([sk_bev_lo.sketch, sk_bev_hi.sketch], ruled=True, mode=Mode.ADD)
                with BuildSketch(Plane.XY.offset(eff_bevel)):
                    insert(tab_face)
                extrude(amount=top_thickness - eff_bevel, mode=Mode.ADD)
            else:
                with BuildSketch(Plane.XY):
                    insert(tab_face)
                extrude(amount=top_thickness - eff_bevel, mode=Mode.ADD)
                with BuildSketch(Plane.XY.offset(top_thickness - eff_bevel), mode=Mode.PRIVATE) as sk_bev_lo:
                    insert(tab_face)
                with BuildSketch(Plane.XY.offset(top_thickness), mode=Mode.PRIVATE) as sk_bev_hi:
                    insert(bevel_face)
                loft([sk_bev_lo.sketch, sk_bev_hi.sketch], ruled=True, mode=Mode.ADD)
        else:
            with BuildSketch(Plane.XY):
                insert(tab_face)
            extrude(amount=top_thickness, mode=Mode.ADD)

        if eff_gusset_depth > 0.2:
            gusset_overlap = min(0.25, top_thickness * 0.25)
            z_base = (top_thickness - gusset_overlap) if print_orientation else gusset_overlap
            z_peak = (top_thickness + eff_gusset_depth) if print_orientation else -eff_gusset_depth
            base_face = _flared_tab_sketch(
                x_attach=eff_x_attach,
                length=params.length * 0.75,
                width=params.width * 0.95,
                root_fillet=params.root_fillet * 0.9,
                rim_radius=rim_radius,
            )
            peak_face = _flared_tab_sketch(
                x_attach=eff_x_attach,
                length=params.length * 0.35,
                width=params.width * 0.75,
                root_fillet=params.root_fillet * 0.5,
                rim_radius=rim_radius,
            )
            with BuildPart(mode=Mode.PRIVATE) as gusset:
                with BuildSketch(Plane.XY.offset(z_base)):
                    insert(base_face)
                with BuildSketch(Plane.XY.offset(z_peak)):
                    insert(peak_face)
                loft(ruled=True)
                if trim_radius is not None:
                    z_trim_start = (z_base - 0.5) if print_orientation else (z_peak - 0.5)
                    with BuildSketch(Plane.XY.offset(z_trim_start)):
                        Circle(radius=trim_radius)
                    extrude(amount=eff_gusset_depth + gusset_overlap + 1.5, mode=Mode.SUBTRACT)
            if gusset.part is not None:
                gusset_solid = gusset.part
                if location is not None:
                    gusset_solid = gusset_solid.moved(location)
                if eff_trim_solid is not None:
                    gusset_solid = gusset_solid - eff_trim_solid
                if location is not None:
                    gusset_solid = gusset_solid.moved(location.inverse())
                insert(gusset_solid, mode=Mode.ADD)

        # Hanging through-hole (strictly outside x_attach)
        hole_d = min(params.hole_diameter, _max_hole_diameter(params))
        if params.hanging_hole and hole_d >= _MIN_HOLE:
            z_lo = -0.5 if print_orientation else (-eff_gusset_depth - 0.5)
            with BuildSketch(Plane.XY.offset(z_lo)):
                with Locations((eff_x_attach + params.length - (hole_d / 2.0 + _HOLE_WALL), 0.0)):
                    Circle(radius=hole_d / 2.0)
            extrude(amount=top_thickness + eff_gusset_depth + 1.5, mode=Mode.SUBTRACT)

        # Recessed non-slip traction grooves (strictly outside x_attach)
        if params.grip_ribs:
            rib_depth = min(0.55, top_thickness * 0.35)
            rib_span = max(3.0, params.width - 6.0)
            first_rib = min(1.8, params.length - 1.6)  # closer to the lid on the shortest tabs, which hold one
            for i in range(3):
                rib_x = eff_x_attach + first_rib + i * 2.1
                if rib_x + 0.7 < (eff_x_attach + params.length - 0.8):
                    if print_orientation:
                        with BuildSketch(Plane.XY.offset(-0.1)):
                            with Locations((rib_x, 0.0)):
                                RectangleRounded(0.95, rib_span, radius=0.35)
                        extrude(amount=rib_depth + 0.1, mode=Mode.SUBTRACT)
                    else:
                        with BuildSketch(Plane.XY.offset(top_thickness + 0.1)):
                            with Locations((rib_x, 0.0)):
                                RectangleRounded(0.95, rib_span, radius=0.35)
                        extrude(amount=-(rib_depth + 0.1), mode=Mode.SUBTRACT)

    assert tab_part.part is not None, "Failed to generate pull tab"
    result = tab_part.part
    if location is not None:
        return result.moved(location)
    if standalone:
        # Cut off the root that reaches into the rim, so what is left is the tab you see.
        return (result - _example_rim(params, top_thickness, stub_z_base)).moved(_example_location(params))
    return result


def reference(params: PullTabParams) -> Part:
    """Show the piece of lid rim the tab attaches to."""
    rim = _example_rim(params, DEFAULT_TOP_THICKNESS, 0.0).moved(_example_location(params))
    rim.label = "Reference Rim"
    return rim


def export_filename(params: PullTabParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    style = "hanging" if params.hanging_hole else ("ribbed" if params.grip_ribs else "smooth")
    return f"pull_tab_{params.length:g}x{params.width:g}mm_{style}"


if __name__ == "__main__":
    from slidercad import main

    main()
