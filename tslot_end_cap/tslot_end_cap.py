"""Friction-fit end cap for single and multi-unit T-slot extrusions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from build123d import (
    Align,
    Axis,
    BuildPart,
    BuildSketch,
    Compound,
    Cone,
    Cylinder,
    Locations,
    Mode,
    Part,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    SlotCenterToCenter,
    chamfer,
    extrude,
    fillet,
    insert,
    loft,
)
from slidercad import group, param, register_libraries

register_libraries(__file__)
from components.tslot_extrusion import TSlotExtrusionParams, create as create_tslot_extrusion
from components.tslot_quarter_turn_lug.tslot_quarter_turn_lug import _ceil_step
from helpers.fasteners import countersink_depth, create_fastener_cutout, resolve_fastener
from helpers.tslot import TSlotFastenerParams, _floor_step, compute_slot_geometry, slot_center_offsets
from specs.tslot_profile import TSlotProfileParams

MODEL_NAME: str = "T-Slot End Cap"


_MAX_CAP_THICKNESS = 20.0
_BEHIND_EDGE = 0.5  # full-size plate left behind the outer edge finish or a countersink
_UNDER_HEAD = 1.2  # plastic left under a recessed bolt head
_OPENING_WALL = 0.8  # flat face left between an opening's chamfer and the outer edge or the next opening
_MIN_OPENING = 2.0
_MIN_SLOT_SPAN = 2.0
_AUTO_SLOT_SPAN = 14.0


def _cap_size(p: TSlotEndCapParams) -> tuple[float, float]:
    pw = p.profile.profile_width
    return p.cap.units_x * pw + 2.0 * p.cap.size_offset, p.cap.units_y * pw + 2.0 * p.cap.size_offset


def _min_cap_thickness(p: TSlotEndCapParams) -> float:
    """The thinnest plate that sinks the bolt head flush."""
    needed = 1.5
    if p.pass_through.style == "bolt":
        bolt = resolve_fastener(p.fastener, auto_bolt=p.profile.default_bolt)
        if bolt.recessed:
            needed = bolt.head_depth + _UNDER_HEAD
        elif bolt.head_style == "countersunk":
            needed = countersink_depth(bolt) + _BEHIND_EDGE
    return min(_MAX_CAP_THICKNESS, max(1.5, _ceil_step(needed, 0.5)))


def _max_edge_size(p: TSlotEndCapParams) -> float:
    return max(0.2, _floor_step(min(4.0, p.cap.cap_thickness - _BEHIND_EDGE, min(_cap_size(p)) * 0.2), 0.1))


def _max_corner_radius(p: TSlotEndCapParams) -> float:
    return _floor_step(min(15.0, min(_cap_size(p)) * 0.45), 0.2)


def _tab_width(p: TSlotEndCapParams) -> float:
    return compute_slot_geometry(p.profile).slot_open - 2.0 * p.tabs.fit_clearance


def _tab_recess(p: TSlotEndCapParams) -> float:
    """How far the tabs start below the extrusion's face, so they stay inside the bar and the cap's outline."""
    return max(0.3, compute_slot_geometry(p.profile).drop_at_lip + 0.15, 0.15 - p.cap.size_offset)


def _max_tab_depth(p: TSlotEndCapParams) -> float:
    return max(2.0, _floor_step(compute_slot_geometry(p.profile).depth - 0.5, 0.2))


def _min_tab_depth(p: TSlotEndCapParams) -> float:
    return min(_max_tab_depth(p), max(2.0, _ceil_step(_tab_recess(p) + 1.4, 0.2)))


def _tab_depth(p: TSlotEndCapParams) -> float:
    if p.tabs.tab_depth is None:
        return max(_min_tab_depth(p), compute_slot_geometry(p.profile).depth - 0.8)
    return min(max(p.tabs.tab_depth, _min_tab_depth(p)), _max_tab_depth(p))


def _max_rib_height(p: TSlotEndCapParams) -> float:
    return _floor_step(min(0.5, _tab_width(p) * 0.18), 0.05)


def _max_lead_in(p: TSlotEndCapParams) -> float:
    radial_t = _tab_depth(p) - _tab_recess(p)
    return _floor_step(min(4.0, p.tabs.tab_length * 0.35, _tab_width(p) * 0.32, radial_t * 0.35), 0.1)


def _even_grid(p: TSlotEndCapParams) -> bool:
    return p.cap.units_x % 2 == 0 or p.cap.units_y % 2 == 0


def _one_per_cell(p: TSlotEndCapParams) -> bool:
    # The center of an even grid lies between the bores, where a bolt has nothing to screw into.
    return p.pass_through.per_cell or (p.pass_through.style == "bolt" and _even_grid(p))


def _face_spans(p: TSlotEndCapParams) -> tuple[float, float]:
    """The width and height of flat outer face around each opening."""
    cap = p.cap
    edge = 0.0 if cap.edge_style == "flat" else min(cap.edge_size, _max_edge_size(p))
    if not _one_per_cell(p):
        width, height = _cap_size(p)
        return width - 2.0 * (edge + _OPENING_WALL), height - 2.0 * (edge + _OPENING_WALL)
    # Around an opening in a corner cell, which has an outer edge on one side and may have a neighbor on the other.
    to_edge = p.profile.profile_width / 2.0 + cap.size_offset - edge - _OPENING_WALL
    to_neighbor = (p.profile.profile_width - _OPENING_WALL) / 2.0
    return 2.0 * min(to_edge, to_neighbor), 2.0 * min(to_edge, to_neighbor)


def _opening_spans(p: TSlotEndCapParams) -> tuple[float, float]:
    """The largest opening, along X and Y, that stays clear of the tabs and the outer edge finish."""
    units_x, units_y = (1, 1) if _one_per_cell(p) else (p.cap.units_x, p.cap.units_y)
    margin = 2.0 * _tab_depth(p) + (3.0 if units_x == units_y == 1 else 4.0)
    pw = p.profile.profile_width
    face_x, face_y = _face_spans(p)
    return min(units_x * pw - margin, face_x), min(units_y * pw - margin, face_y)


def _max_opening_diameter(p: TSlotEndCapParams) -> float:
    span_x, span_y = _opening_spans(p)
    if p.pass_through.style == "slot":
        span_x -= _MIN_SLOT_SPAN
    return max(_MIN_OPENING, _floor_step(min(span_x, span_y), 0.5))


def _opening_diameter(p: TSlotEndCapParams) -> float:
    return min(p.pass_through.hole_diameter, _max_opening_diameter(p))


def _max_slot_length(p: TSlotEndCapParams) -> float:
    return max(_MIN_SLOT_SPAN, _floor_step(_opening_spans(p)[0] - _opening_diameter(p), 1.0))


def _slot_length(p: TSlotEndCapParams) -> float:
    length = _AUTO_SLOT_SPAN if p.pass_through.slot_length is None else p.pass_through.slot_length
    return min(length, _max_slot_length(p))


def _max_opening_chamfer(p: TSlotEndCapParams) -> float:
    diameter = _opening_diameter(p)
    length = diameter + (_slot_length(p) if p.pass_through.style == "slot" else 0.0)
    face_x, face_y = _face_spans(p)
    beside = min(face_x - length, face_y - diameter) / 2.0
    return max(0.0, _floor_step(min(3.0, p.cap.cap_thickness * 0.45, diameter * 0.25, beside), 0.1))


def _per_cell_when(p: TSlotEndCapParams) -> bool:
    if p.pass_through.style == "none" or p.cap.units_x == p.cap.units_y == 1:
        return False
    return p.pass_through.style != "bolt" or not _even_grid(p)


@dataclass
class EndCapCoreParams:
    """Cap grid size, thickness and outer edge finish."""

    units_x: int = param(
        1,
        label="Units Along X",
        description="Extrusion size in single-slot units (use 2 for 1530, 2040 or 4080)",
        min=1,
        max=6,
        step=1,
    )
    units_y: int = param(
        1,
        label="Units Along Y",
        description="Extrusion size along the perpendicular axis (use 2 for 2×2 bars)",
        min=1,
        max=6,
        step=1,
    )
    cap_thickness: float = param(
        3.5,
        label="Cap Thickness",
        description="Thickness of the flat outer face plate",
        unit="mm",
        min=_min_cap_thickness,
        max=_MAX_CAP_THICKNESS,
        step=0.5,
    )
    edge_style: Literal["chamfer", "fillet", "flat"] = param(
        "chamfer", label="Outer Face Edge", description="Bevel, round or sharp edge on the visible outer face"
    )
    edge_size: float = param(
        1.0,
        label="Outer Edge Size",
        description="Chamfer length or fillet radius around the outer face",
        unit="mm",
        min=0.2,
        max=_max_edge_size,
        step=0.1,
        when={"edge_style": ["chamfer", "fillet"]},
    )
    corner_radius: float | None = param(
        None,
        label="Corner Radius Override",
        description="Auto matches the extrusion's outer corner radius",
        unit="mm",
        min=0.0,
        max=_max_corner_radius,
        step=0.2,
    )
    size_offset: float = param(
        0.0,
        label="Outer Size Offset",
        description="Shrink slightly for flush clearance or grow for an overhanging bumper",
        unit="mm",
        min=-1.0,
        max=3.0,
        step=0.1,
    )


@dataclass
class EndCapTabParams:
    """Slot retention tabs that hold the cap by friction."""

    tab_length: float = param(
        10.0,
        label="Tab Insertion Depth",
        description="How far the retention tabs slide into the extrusion slots",
        unit="mm",
        min=4.0,
        max=40.0,
        step=0.5,
    )
    fit_clearance: float = param(
        0.15,
        label="Slot Width Clearance",
        description="Gap per side against the slot opening; lower for a tighter fit",
        unit="mm",
        min=-0.15,
        max=0.6,
        step=0.05,
    )
    tab_depth: float | None = param(
        None,
        label="Tab Radial Depth Override",
        description="How deep into the slot each tab reaches; Auto stops just clear of the floor",
        unit="mm",
        min=_min_tab_depth,
        max=_max_tab_depth,
        step=0.2,
    )
    retention_ribs: bool = param(
        True,
        label="Friction Crush Ribs",
        description="Small vertical ribs on the tab sides that compress slightly for a snug hold",
    )
    rib_height: float = param(
        0.2,
        label="Crush Rib Height",
        description="How far each rib protrudes from the tab flank",
        unit="mm",
        min=0.05,
        max=_max_rib_height,
        step=0.05,
        when={"retention_ribs": True},
    )
    lead_in_chamfer: float = param(
        1.2,
        label="Lead-In Chamfer",
        description="Taper at the tab tips so the cap guides smoothly into the extrusion",
        unit="mm",
        min=0.0,
        max=_max_lead_in,
        step=0.1,
    )


@dataclass
class PassThroughParams:
    """Optional opening through the cap for wires or an end-tapped bolt."""

    style: Literal["none", "round", "slot", "bolt"] = param(
        "none",
        label="Pass-Through Style",
        description="Solid cap, round or slotted wire pass-through, or bolt hole for an end-tapped bore",
    )
    per_cell: bool = param(
        False,
        label="One Per Extrusion Cell",
        description="Place an opening in every extrusion unit instead of a single centered one",
        when=_per_cell_when,
    )
    hole_diameter: float = param(
        10.0,
        label="Opening Diameter",
        description="Diameter of the round hole or width of the pass-through slot",
        unit="mm",
        min=_MIN_OPENING,
        max=_max_opening_diameter,
        step=0.5,
        when={"style": ["round", "slot"]},
    )
    slot_length: float | None = param(
        None,
        label="Slot Center Span",
        description="Center-to-center length along X; Auto is 14 mm, or less where the tabs leave less room",
        unit="mm",
        min=_MIN_SLOT_SPAN,
        max=_max_slot_length,
        step=1.0,
        when={"style": "slot"},
    )
    edge_chamfer: float = param(
        0.8,
        label="Opening Chamfer",
        description="Bevel on the outer face edge of the opening to protect cables",
        unit="mm",
        min=0.0,
        max=_max_opening_chamfer,
        step=0.1,
        when={"style": ["round", "slot"]},
    )


@dataclass
class TSlotEndCapParams:
    """Parameters for a T-slot extrusion end cap."""

    profile: TSlotProfileParams = group(TSlotProfileParams, preset="15_series")
    cap: EndCapCoreParams = group(EndCapCoreParams)
    tabs: EndCapTabParams = group(EndCapTabParams)
    pass_through: PassThroughParams = group(PassThroughParams)
    fastener: TSlotFastenerParams = group(
        TSlotFastenerParams,
        hide=("slot_elongation",),
        params={"head_style": "countersunk"},
        when={"pass_through.style": "bolt"},
    )

    def max_fastener_head_depth(self) -> float:
        """The deepest head recess that the cap plate holds."""
        return self.cap.cap_thickness - _UNDER_HEAD


def _build_slot_tab(params: TSlotEndCapParams, *, cap_t: float) -> Part:
    """Build one retention tab at X=0 pointing inward along -X, rising along +Z from Z=cap_t."""
    g = compute_slot_geometry(params.profile)
    tabs = params.tabs

    tab_w = _tab_width(params)
    outer_recess = _tab_recess(params)
    x_out = -outer_recess
    x_in = -_tab_depth(params)
    radial_t = x_out - x_in
    tab_len = tabs.tab_length
    lead = min(tabs.lead_in_chamfer, _max_lead_in(params))
    z_base = cap_t - 0.4  # overlap into cap plate for clean single-solid union
    z_taper_start = cap_t + tab_len - lead
    z_top = cap_t + tab_len

    with BuildPart() as tab:
        # Straight prism up to the lead-in taper.
        with BuildSketch(Plane.XY.offset(z_base)):
            Polygon(
                (x_in, -tab_w / 2.0), (x_out, -tab_w / 2.0), (x_out, tab_w / 2.0), (x_in, tab_w / 2.0), align=Align.NONE
            )
        extrude(amount=z_taper_start - z_base)

        # Tapered insertion tip (lofted so it never fails on thin tabs or beside crush ribs).
        if lead > 0.0:
            inset = lead * 0.75
            with BuildSketch(Plane.XY.offset(z_taper_start)) as sk_bot:
                Polygon(
                    (x_in, -tab_w / 2.0),
                    (x_out, -tab_w / 2.0),
                    (x_out, tab_w / 2.0),
                    (x_in, tab_w / 2.0),
                    align=Align.NONE,
                )
            with BuildSketch(Plane.XY.offset(z_top)) as sk_top:
                Polygon(
                    (x_in + inset, -(tab_w / 2.0 - inset)),
                    (x_out - inset, -(tab_w / 2.0 - inset)),
                    (x_out - inset, tab_w / 2.0 - inset),
                    (x_in + inset, tab_w / 2.0 - inset),
                    align=Align.NONE,
                )
            loft([sk_bot.sketch, sk_top.sketch], ruled=True)

        # Subtle vertical triangular crush ribs positioned within the slot lip zone.
        if tabs.retention_ribs:
            rib_h = min(tabs.rib_height, _max_rib_height(params))
            rib_base = min(1.0, radial_t * 0.4)
            # Center rib on the aluminum lip bearing region, staying well inside the tab's radial extent.
            x_lip_mid = -min(g.lip_t * 0.65 + outer_recess * 0.35, outer_recess + radial_t * 0.5)
            x_rib_c = min(x_out - rib_base / 2.0 - 0.15, max(x_in + rib_base / 2.0 + 0.15, x_lip_mid))
            rib_z_top = z_taper_start - 0.4
            rib_lead = min(1.2, max(0.3, (rib_z_top - cap_t) * 0.25))
            for sign in (-1.0, 1.0):
                y_wall = sign * (tab_w / 2.0 - 0.15)
                y_peak = sign * (tab_w / 2.0 + rib_h)
                with BuildSketch(Plane.XY.offset(cap_t - 0.2)) as r_bot:
                    Polygon(
                        (x_rib_c - rib_base / 2.0, y_wall),
                        (x_rib_c + rib_base / 2.0, y_wall),
                        (x_rib_c, y_peak),
                        align=Align.NONE,
                    )
                extrude(r_bot.sketch, amount=(rib_z_top - rib_lead) - (cap_t - 0.2))

                # 45° ramp back into the tab wall at the top of the rib.
                with BuildSketch(Plane.XY.offset(rib_z_top - rib_lead)) as r_mid:
                    Polygon(
                        (x_rib_c - rib_base / 2.0, y_wall),
                        (x_rib_c + rib_base / 2.0, y_wall),
                        (x_rib_c, y_peak),
                        align=Align.NONE,
                    )
                with BuildSketch(Plane.XY.offset(rib_z_top)) as r_tip:
                    Polygon(
                        (x_rib_c - rib_base / 2.0, y_wall),
                        (x_rib_c + rib_base / 2.0, y_wall),
                        (x_rib_c, sign * (tab_w / 2.0 - 0.05)),
                        align=Align.NONE,
                    )
                loft([r_mid.sketch, r_tip.sketch], ruled=True)

    return tab.part


def create(params: TSlotEndCapParams) -> Part:
    """Build a friction-fit T-slot end cap lying flat on Z=0 (tabs rising along +Z)."""
    g = compute_slot_geometry(params.profile)
    cap = params.cap
    pt = params.pass_through

    pw = g.width
    ext_w = cap.units_x * pw
    ext_h = cap.units_y * pw
    cap_w, cap_h = _cap_size(params)
    cap_t = cap.cap_thickness

    raw_r = cap.corner_radius if cap.corner_radius is not None else g.corner_r + max(0.0, cap.size_offset)
    corner_r = min(raw_r, _max_corner_radius(params))
    edge = 0.0 if cap.edge_style == "flat" else min(cap.edge_size, _max_edge_size(params))
    # OCCT cannot chamfer around a corner tighter than the chamfer, so there the corners are rounded afterwards.
    round_last = cap.edge_style == "chamfer" and 0.0 < corner_r < edge

    cx_list = slot_center_offsets(cap.units_x, pw)
    cy_list = slot_center_offsets(cap.units_y, pw)
    single_tab = _build_slot_tab(params, cap_t=cap_t)

    with BuildPart() as end_cap:
        with BuildSketch(Plane.XY):
            if corner_r > 0.0 and not round_last:
                RectangleRounded(cap_w, cap_h, corner_r)
            else:
                Rectangle(cap_w, cap_h)
        extrude(amount=cap_t)

        # Outer face edge finish on Z=0 (kept clear of the back face at Z=cap_t).
        if edge > 0.0:
            bottom_edges = end_cap.faces().sort_by(Axis.Z)[0].outer_wire().edges()
            if cap.edge_style == "chamfer":
                chamfer(bottom_edges, length=edge)
            else:
                fillet(bottom_edges, radius=edge)
        if round_last:
            with BuildSketch(Plane.XY):
                RectangleRounded(cap_w, cap_h, corner_r)
            extrude(amount=cap_t, mode=Mode.INTERSECT)

        # Retention tabs on all outer perimeter slots.
        for cy in cy_list:
            insert(Pos(ext_w / 2.0, cy, 0) * single_tab)
            insert(Pos(-ext_w / 2.0, cy, 0) * Rot(0, 0, 180) * single_tab)
        for cx in cx_list:
            insert(Pos(cx, ext_h / 2.0, 0) * Rot(0, 0, 90) * single_tab)
            insert(Pos(cx, -ext_h / 2.0, 0) * Rot(0, 0, -90) * single_tab)

        # Optional pass-through cutout(s).
        if pt.style != "none":
            centers = [(cx, cy) for cx in cx_list for cy in cy_list] if _one_per_cell(params) else [(0.0, 0.0)]
            if pt.style == "bolt":
                resolved = resolve_fastener(params.fastener, auto_bolt=params.profile.default_bolt)
                # Bolt head sits on the outer face (Z=0), shank goes toward +Z into the extrusion bore.
                cutter = create_fastener_cutout(
                    resolved, depth=cap_t, head_face_z=0.0, head_clearance_above=0.5, min_remaining_wall=_UNDER_HEAD
                )
                # Flip cutter so head_face_z=0 opens on -Z (the visible outer face at Z=0) and shank extends +Z.
                flipped = Rot(180, 0, 0) * cutter
                for hx, hy in centers:
                    with Locations((hx, hy, 0)):
                        insert(flipped, mode=Mode.SUBTRACT)
            elif pt.style == "round":
                r_hole = _opening_diameter(params) / 2.0
                safe_c = min(pt.edge_chamfer, _max_opening_chamfer(params))
                for hx, hy in centers:
                    with Locations((hx, hy, -0.5)):
                        Cylinder(
                            radius=r_hole,
                            height=cap_t + 1.0,
                            align=(Align.CENTER, Align.CENTER, Align.MIN),
                            mode=Mode.SUBTRACT,
                        )
                    if safe_c > 0.0:
                        with Locations((hx, hy, -0.1)):
                            Cone(
                                bottom_radius=r_hole + safe_c + 0.1,
                                top_radius=r_hole,
                                height=safe_c + 0.1,
                                align=(Align.CENTER, Align.CENTER, Align.MIN),
                                mode=Mode.SUBTRACT,
                            )
            else:  # slot
                eff_d = _opening_diameter(params)
                eff_span = _slot_length(params)
                safe_c = min(pt.edge_chamfer, _max_opening_chamfer(params))
                for hx, hy in centers:
                    with BuildSketch(Plane.XY.offset(-0.5)):
                        with Locations((hx, hy)):
                            SlotCenterToCenter(eff_span, eff_d)
                    extrude(amount=cap_t + 1.0, mode=Mode.SUBTRACT)
                    if safe_c > 0.0:
                        with BuildSketch(Plane.XY.offset(-0.1)) as c_bot:
                            with Locations((hx, hy)):
                                SlotCenterToCenter(eff_span, eff_d + 2.0 * (safe_c + 0.1))
                        with BuildSketch(Plane.XY.offset(safe_c)) as c_top:
                            with Locations((hx, hy)):
                                SlotCenterToCenter(eff_span, eff_d)
                        loft([c_bot.sketch, c_top.sketch], ruled=True, mode=Mode.SUBTRACT)

    part = end_cap.part
    part.label = "End Cap"
    return part


def reference(params: TSlotEndCapParams) -> Compound | Part:
    """Context T-slot extrusion bar(s) seated onto the back of the end cap."""
    profile = params.profile
    pw = profile.profile_width
    cap = params.cap
    bar_len = max(40.0, params.tabs.tab_length + 25.0)
    bar = create_tslot_extrusion(TSlotExtrusionParams(profile=profile, length=bar_len, centered=False))

    cx_list = slot_center_offsets(cap.units_x, pw)
    cy_list = slot_center_offsets(cap.units_y, pw)
    bars: list[Part] = []
    for idx, (cx, cy) in enumerate((cx, cy) for cx in cx_list for cy in cy_list):
        placed = Pos(cx, cy, cap.cap_thickness) * bar
        placed.label = f"Reference Extrusion {idx + 1}" if len(cx_list) * len(cy_list) > 1 else "Reference Extrusion"
        bars.append(placed)

    if len(bars) == 1:
        return bars[0]
    return Compound(children=bars)


def export_filename(params: TSlotEndCapParams) -> str:
    cap = params.cap
    pt = f"_{params.pass_through.style}" if params.pass_through.style != "none" else ""
    return f"tslot_end_cap_{params.profile.profile_width:g}mm_{cap.units_x}x{cap.units_y}{pt}"


if __name__ == "__main__":
    from slidercad import main

    main()
