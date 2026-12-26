"""Straight, L-corner, T-shape, and cross spacers for drawers and enclosures."""

from dataclasses import dataclass
from typing import Literal

from build123d import *
from slidercad import group, param, param_list


@dataclass
class SpacerCutout:
    """One notch, pocket or hole in a leg of the spacer."""

    leg: Literal["x", "y"] = param("x", description="Which leg to cut; a straight spacer has only the one")
    align: Literal["start", "center", "end"] = param(
        "start", description="Where to measure from along the leg; on a corner piece, start is the corner end"
    )
    offset: float = param(
        0.0, description="Distance in from that end, or sideways from the center", unit="mm", step=1.0
    )
    v_align: Literal["top", "center", "bottom"] = param(
        "top", label="Vertical Align", description="Where to measure from up the side of the spacer"
    )
    v_offset: float = param(
        0.0,
        label="Vertical Offset",
        description="Distance in from the top or bottom, or up from the center; 0 leaves a notch open at that edge",
        unit="mm",
        step=1.0,
    )
    length: float = param(50.0, description="Size of the cutout along the leg", unit="mm", min=1.0, max=300.0, step=1.0)
    height: float = param(
        20.0, description="Size of the cutout up the side of the spacer", unit="mm", min=1.0, max=150.0, step=1.0
    )
    shape: Literal["rectangle", "circle", "chamfer"] = param(
        "rectangle", description="Outline of the cutout; chamfer slopes the corners of a rectangle"
    )
    radius: float = param(
        0.0,
        description="rectangle: rounds the inside corners. circle: radius of the circle (0 = sized to fit). chamfer: width of the slope (0 = 45°)",
        unit="mm",
        min=0.0,
        max=50.0,
        step=0.5,
    )
    entry_radius: float = param(
        0.0,
        description="Rounds or bevels the corners where the cutout opens at the top or bottom edge",
        unit="mm",
        min=0.0,
        max=20.0,
        step=0.5,
    )
    entry_treatment: Literal["fillet", "chamfer"] = param(
        "fillet", description="fillet: rounded corners. chamfer: beveled corners"
    )
    depth: float | None = param(
        None,
        description="How far into the leg to cut (Auto = all the way through)",
        unit="mm",
        min=0.5,
        max=80.0,
        step=0.5,
    )
    side: Literal["outer", "inner"] = param(
        "outer", description="Which face a partial cut starts from; outer is the side against the wall"
    )


def _min_leg_length(other_length: float) -> float:
    """A leg can be left out only while the other one is there."""
    return 0.0 if other_length > 0 else 1.0


def _legs(core: "CoreParams") -> tuple[float, float]:
    """The lengths of the legs that are built; 0 for one that is left out.

    A leg no longer than the other is wide does not stick out past it. When neither does, the longer one stays.
    """
    lx = max(0.0, core.leg_x_length)
    ly = max(0.0, core.leg_y_length)
    x_hidden = lx <= core.leg_y_width
    y_hidden = ly <= core.leg_x_width
    if lx > 0 and ly > 0 and (x_hidden or y_hidden):
        if x_hidden and (not y_hidden or ly >= lx):
            lx = 0.0
        else:
            ly = 0.0
    return lx, ly


def _align_position(align: str, max_pos: float, leg_name: str) -> float:
    """Where a leg starts along the other one before its offset."""
    mode = align.strip().lower()
    if mode == "start":
        return 0.0
    if mode == "center":
        return max_pos / 2.0
    if mode == "end":
        return max_pos
    raise ValueError(f"Invalid {leg_name}_align '{align}'. Expected 'start', 'center', or 'end'.")


def _offset_range(core: "CoreParams", align: str, leg_name: str) -> tuple[float, float]:
    """The offsets that still move a leg: it slides no further than the ends of the other one."""
    lx, ly = _legs(core)
    if lx <= 0 or ly <= 0:
        return -350.0, 350.0  # A straight spacer ignores the offsets.
    max_pos = lx - core.leg_y_width if leg_name == "leg_y" else ly - core.leg_x_width
    base = _align_position(align, max_pos, leg_name)
    return -base, max_pos - base


def _leg_position(core: "CoreParams", align: str, offset: float, leg_name: str) -> float:
    """Where a leg of a two-leg spacer starts along the other one."""
    low, high = _offset_range(core, align, leg_name)
    return max(low, min(offset, high)) - low


@dataclass
class CoreParams:
    """Size of the spacer and its two legs."""

    height: float = param(56.0, description="How tall the spacer stands", unit="mm", min=2.0, max=150.0, step=1.0)
    leg_x_length: float = param(
        0.0,
        description="Length along the X wall; 0 leaves this leg out",
        unit="mm",
        min=lambda p: _min_leg_length(p.core.leg_y_length),
        max=350.0,
        step=1.0,
    )
    leg_x_width: float = param(
        15.0, description="Width of the gap this leg fills", unit="mm", min=3.0, max=80.0, step=0.5
    )
    leg_y_length: float = param(
        238.0,
        description="Length along the Y wall; 0 leaves this leg out",
        unit="mm",
        min=lambda p: _min_leg_length(p.core.leg_x_length),
        max=350.0,
        step=1.0,
    )
    leg_y_width: float = param(
        15.0, description="Width of the gap this leg fills", unit="mm", min=3.0, max=80.0, step=0.5
    )


@dataclass
class JunctionParams:
    """Where the two legs meet, and mirrored versions."""

    mirror_x: bool = param(False, description="Flip left to right, for the opposite corner")
    mirror_y: bool = param(False, description="Flip front to back, for the opposite corner")
    leg_y_align: Literal["start", "center", "end"] = param(
        "start", description="Where Leg Y joins Leg X; center makes a T"
    )
    leg_y_offset: float = param(
        0.0,
        description="Moves Leg Y along Leg X from that position",
        unit="mm",
        min=lambda p: _offset_range(p.core, p.junction.leg_y_align, "leg_y")[0],
        max=lambda p: _offset_range(p.core, p.junction.leg_y_align, "leg_y")[1],
    )
    leg_x_align: Literal["start", "center", "end"] = param(
        "start", description="Where Leg X joins Leg Y; center makes a T"
    )
    leg_x_offset: float = param(
        0.0,
        description="Moves Leg X along Leg Y from that position",
        unit="mm",
        min=lambda p: _offset_range(p.core, p.junction.leg_x_align, "leg_x")[0],
        max=lambda p: _offset_range(p.core, p.junction.leg_x_align, "leg_x")[1],
    )


@dataclass
class EdgeTreatmentParams:
    """Rounded corners and the top edge."""

    corner_radius: float = param(2.0, description="Rounds the vertical corners", unit="mm", min=0.0, max=20.0, step=0.5)
    outer_corner_radius: float | None = param(
        None,
        description="Rounds the outside of the corner where the legs meet (Auto = same as Corner Radius)",
        unit="mm",
        min=0.0,
        max=20.0,
        step=0.5,
    )
    inner_corner_radius: float | None = param(
        4.0,
        description="Rounds the inside of the corner where the legs meet (Auto = same as Corner Radius)",
        unit="mm",
        min=0.0,
        max=20.0,
        step=0.5,
    )
    end_corner_radius: float = param(
        0.0,
        description="Rounds the ends of the legs on corner pieces; leave at 0 to butt against another spacer",
        unit="mm",
        min=0.0,
        max=10.0,
        step=0.5,
    )
    edge_radius: float = param(
        1.0, description="Size of the rounding or bevel around the top edge", unit="mm", min=0.0, max=8.0, step=0.2
    )
    edge_treatment: Literal["fillet", "chamfer"] = param(
        "fillet", description="fillet: rounded edge. chamfer: beveled edge"
    )


@dataclass
class HollowParams:
    """Hollows out the underside to save filament."""

    enabled: bool = param(False, description="Leave the underside open and hollow")
    wall_thickness: float = param(
        2.0, description="Thickness of the side walls around the hollow", unit="mm", min=1.0, max=8.0, step=0.2
    )
    top_thickness: float = param(
        2.0, description="Thickness of the top above the hollow", unit="mm", min=1.0, max=8.0, step=0.2
    )


@dataclass
class FingerNotchParams:
    """Scoop in the top for lifting the spacer out."""

    enabled: bool = param(False, description="Add the scoop")
    radius: float = param(
        12.0, description="A larger radius makes a wider scoop", unit="mm", min=4.0, max=30.0, step=0.5
    )
    depth: float = param(2.5, description="How far the scoop cuts into the top", unit="mm", min=0.5, max=10.0, step=0.2)


@dataclass
class CutoutsParams:
    """Notches and holes for drawer locks, latches and bolts."""

    enabled: bool = param(False, description="Cut the notches and holes in the list")
    items: list[SpacerCutout] = param_list(
        lambda: [
            SpacerCutout(
                leg="x",
                align="end",
                offset=12.0,
                length=42.0,
                height=16.0,
                shape="rectangle",
                radius=2.0,
                entry_radius=2.0,
            )
        ],
        description="Notch, pocket, and pass-through cutout definitions",
        item_label="Cutout",
    )


@dataclass
class SpacerParams:
    """Parameters for the spacer."""

    core: CoreParams = group(CoreParams)
    junction: JunctionParams = group(JunctionParams)
    edges: EdgeTreatmentParams = group(EdgeTreatmentParams, label="Edge Treatment")
    hollow: HollowParams = group(HollowParams)
    finger_notch: FingerNotchParams = group(FingerNotchParams)
    cutouts: CutoutsParams = group(CutoutsParams)


def _apply_cutout(
    cutout: SpacerCutout, lx: float, wx: float, ly: float, wy: float, h: float, x0: float = 0.0, y0: float = 0.0
) -> None:
    """Subtract a single SpacerCutout inside an active BuildPart context."""
    leg = cutout.leg.strip().lower()
    if leg not in ("x", "y"):
        raise ValueError(f"Invalid cutout leg '{cutout.leg}'. Expected 'x' or 'y'.")
    # A straight spacer has one leg, so every cutout goes on it.
    if lx <= 0:
        leg = "y"
    elif ly <= 0:
        leg = "x"
    leg_len, leg_w, leg_base = (lx, wx, y0) if leg == "x" else (ly, wy, x0)

    if cutout.length <= 0:
        raise ValueError(f"Cutout length must be positive: got {cutout.length}")
    if cutout.height <= 0:
        raise ValueError(f"Cutout height must be positive: got {cutout.height}")

    shape = cutout.shape.strip().lower()
    if shape not in ("rectangle", "rect", "square", "circle", "round", "arc", "chamfer", "trapezoid", "ramp"):
        raise ValueError(f"Invalid cutout shape '{cutout.shape}'. Expected 'rectangle', 'circle', or 'chamfer'.")

    side = cutout.side.strip().lower()
    if side not in ("outer", "inner"):
        raise ValueError(f"Invalid cutout side '{cutout.side}'. Expected 'outer' or 'inner'.")

    # Resolve horizontal position along leg from align + offset
    h_align = cutout.align.strip().lower()
    if h_align == "start":
        u0 = cutout.offset
    elif h_align == "center":
        u0 = (leg_len - cutout.length) / 2.0 + cutout.offset
    elif h_align == "end":
        u0 = leg_len - cutout.offset - cutout.length
    else:
        raise ValueError(f"Invalid cutout align '{cutout.align}'. Expected 'start', 'center', or 'end'.")
    u1 = u0 + cutout.length
    u_mid = (u0 + u1) / 2.0

    # Resolve vertical bounds from v_align + v_offset
    v_align = cutout.v_align.strip().lower()
    if v_align == "top":
        z_top = h - cutout.v_offset
        z_bot = z_top - cutout.height
    elif v_align == "bottom":
        z_bot = cutout.v_offset
        z_top = z_bot + cutout.height
    elif v_align == "center":
        z_mid = h / 2.0 + cutout.v_offset
        z_bot = z_mid - cutout.height / 2.0
        z_top = z_mid + cutout.height / 2.0
    else:
        raise ValueError(f"Invalid cutout v_align '{cutout.v_align}'. Expected 'top', 'center', or 'bottom'.")

    open_top = z_top >= h - 1e-3
    open_bottom = z_bot <= 1e-3

    # Extrusion range across spacer thickness (overshoot by 1mm to avoid coplanar faces)
    overshoot = 1.0
    if cutout.depth is None or cutout.depth >= leg_w:
        d_start = leg_base - overshoot
        d_end = leg_base + leg_w + overshoot
    else:
        if cutout.depth <= 0:
            raise ValueError(f"Cutout depth must be positive or None: got {cutout.depth}")
        if side == "outer":
            d_start = leg_base - overshoot
            d_end = leg_base + cutout.depth
        else:
            d_start = leg_base + leg_w - cutout.depth
            d_end = leg_base + leg_w + overshoot

    extrude_amount = d_end - d_start

    # Construct side-elevation sketch plane where:
    #   sketch X (u) = distance along the leg
    #   sketch Y (v) = vertical Z height
    #   sketch +Z    = extrusion direction across spacer thickness
    if leg == "x":
        sketch_plane = Plane(origin=(0.0, d_end, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    else:
        sketch_plane = Plane(origin=(d_start, 0.0, 0.0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))

    z_pad = max(2.0, cutout.radius + 1.0, cutout.entry_radius + 1.0)
    mouth_u0: float | None = None
    mouth_u1: float | None = None
    avail_entry_h = 0.0

    with BuildSketch(sketch_plane) as sk_cut:
        if shape in ("rectangle", "rect", "square"):
            if open_top and open_bottom:
                rect_h = h + 2.0 * z_pad
                v_center = h / 2.0
                eff_r = 0.0
            elif open_top:
                eff_r = (
                    max(0.0, min(cutout.radius, cutout.length / 2.0 - 0.05, (h - z_bot) - 0.05))
                    if cutout.radius > 0
                    else 0.0
                )
                rect_h = (h - z_bot) + z_pad
                v_center = z_bot + rect_h / 2.0
                mouth_u0, mouth_u1 = u0, u1
                avail_entry_h = max(0.0, (h - z_bot) - eff_r - 0.05)
            elif open_bottom:
                eff_r = (
                    max(0.0, min(cutout.radius, cutout.length / 2.0 - 0.05, z_top - 0.05)) if cutout.radius > 0 else 0.0
                )
                rect_h = z_top + z_pad
                v_center = z_top - rect_h / 2.0
                mouth_u0, mouth_u1 = u0, u1
                avail_entry_h = max(0.0, z_top - eff_r - 0.05)
            else:
                # Closed interior window/slot
                eff_r = (
                    max(0.0, min(cutout.radius, cutout.length / 2.0 - 0.05, cutout.height / 2.0 - 0.05))
                    if cutout.radius > 0
                    else 0.0
                )
                rect_h = cutout.height
                v_center = (z_bot + z_top) / 2.0

            with Locations((u_mid, v_center)):
                if eff_r > 0.05:
                    RectangleRounded(cutout.length, rect_h, radius=eff_r)
                else:
                    Rectangle(cutout.length, rect_h)

        elif shape in ("circle", "round", "arc"):
            if open_top and not open_bottom:
                r = cutout.radius if cutout.radius > 0 else cutout.length / 2.0
                eff_h = h - z_bot
                v_c = z_bot + r
                with Locations((u_mid, v_c)):
                    Circle(radius=r)
                if eff_h > r:
                    slot_top = h + z_pad
                    slot_h = slot_top - v_c
                    with Locations((u_mid, v_c + slot_h / 2.0)):
                        Rectangle(2.0 * r, slot_h)
                    mouth_u0, mouth_u1 = u_mid - r, u_mid + r
                    avail_entry_h = max(0.0, eff_h - r - 0.05)
            elif open_bottom and not open_top:
                r = cutout.radius if cutout.radius > 0 else cutout.length / 2.0
                eff_h = z_top
                v_c = z_top - r
                with Locations((u_mid, v_c)):
                    Circle(radius=r)
                if eff_h > r:
                    slot_bot = -z_pad
                    slot_h = v_c - slot_bot
                    with Locations((u_mid, slot_bot + slot_h / 2.0)):
                        Rectangle(2.0 * r, slot_h)
                    mouth_u0, mouth_u1 = u_mid - r, u_mid + r
                    avail_entry_h = max(0.0, eff_h - r - 0.05)
            else:
                # Closed interior circular hole (or full-height)
                r = cutout.radius if cutout.radius > 0 else min(cutout.length, cutout.height) / 2.0
                with Locations((u_mid, (z_bot + z_top) / 2.0)):
                    Circle(radius=r)

        else:  # chamfer / trapezoid / ramp
            raw_c = cutout.radius if cutout.radius > 0 else cutout.height
            if open_top and not open_bottom:
                eff_h = h - z_bot
                c = max(0.0, min(raw_c, cutout.length / 2.0 - 0.05))
                pts = [(u0, h + 2.0), (u1, h + 2.0), (u1, h), (u1 - c, z_bot), (u0 + c, z_bot), (u0, h)]
            elif open_bottom and not open_top:
                c = max(0.0, min(raw_c, cutout.length / 2.0 - 0.05))
                pts = [(u0, -2.0), (u1, -2.0), (u1, 0.0), (u1 - c, z_top), (u0 + c, z_top), (u0, 0.0)]
            else:
                # Closed interior chamfered octagon/window
                c = max(0.0, min(raw_c, cutout.length / 2.0 - 0.05, cutout.height / 2.0 - 0.05))
                pts = [
                    (u0 + c, z_bot),
                    (u1 - c, z_bot),
                    (u1, z_bot + c),
                    (u1, z_top - c),
                    (u1 - c, z_top),
                    (u0 + c, z_top),
                    (u0, z_top - c),
                    (u0, z_bot + c),
                ]
            Polygon(*pts, align=None)

        # Optional mouth/entry rounding or chamfer where an edge cutout meets top or bottom border
        if cutout.entry_radius > 0.05 and mouth_u0 is not None and mouth_u1 is not None and avail_entry_h > 0.05:
            r_e = min(cutout.entry_radius, avail_entry_h)
            is_entry_chamfer = cutout.entry_treatment.strip().lower() == "chamfer"
            if open_top and not open_bottom:
                if is_entry_chamfer:
                    Polygon(
                        (mouth_u0 - r_e, h + z_pad),
                        (mouth_u0, h + z_pad),
                        (mouth_u0, h - r_e),
                        (mouth_u0 - r_e, h),
                        align=None,
                    )
                    Polygon(
                        (mouth_u1, h + z_pad),
                        (mouth_u1 + r_e, h + z_pad),
                        (mouth_u1 + r_e, h),
                        (mouth_u1, h - r_e),
                        align=None,
                    )
                else:
                    flare_h = r_e + z_pad
                    flare_v = h - r_e + flare_h / 2.0
                    with Locations((mouth_u0 - r_e / 2.0, flare_v), (mouth_u1 + r_e / 2.0, flare_v)):
                        Rectangle(r_e, flare_h)
                    with Locations((mouth_u0 - r_e, h - r_e), (mouth_u1 + r_e, h - r_e)):
                        Circle(radius=r_e, mode=Mode.SUBTRACT)
            elif open_bottom and not open_top:
                if is_entry_chamfer:
                    Polygon(
                        (mouth_u0 - r_e, -z_pad), (mouth_u0, -z_pad), (mouth_u0, r_e), (mouth_u0 - r_e, 0.0), align=None
                    )
                    Polygon(
                        (mouth_u1, -z_pad), (mouth_u1 + r_e, -z_pad), (mouth_u1 + r_e, 0.0), (mouth_u1, r_e), align=None
                    )
                else:
                    flare_h = r_e + z_pad
                    flare_v = r_e - flare_h / 2.0
                    with Locations((mouth_u0 - r_e / 2.0, flare_v), (mouth_u1 + r_e / 2.0, flare_v)):
                        Rectangle(r_e, flare_h)
                    with Locations((mouth_u0 - r_e, r_e), (mouth_u1 + r_e, r_e)):
                        Circle(radius=r_e, mode=Mode.SUBTRACT)

    extrude(sk_cut.sketch, amount=extrude_amount, mode=Mode.SUBTRACT)


def create_spacer(params: SpacerParams) -> Solid:
    """Build the spacer: straight with one leg, or an L, T or cross with two."""
    core = params.core
    junc = params.junction
    edges = params.edges
    hollow = params.hollow
    notch = params.finger_notch
    cutouts = params.cutouts

    lx, ly = _legs(core)
    wx = core.leg_x_width
    wy = core.leg_y_width
    h = core.height

    if lx <= 0 and ly <= 0:
        raise ValueError("At least one of leg_x_length or leg_y_length must be strictly greater than 0.")
    if h <= 0:
        raise ValueError(f"Height must be positive: got height={h}")

    is_junction = lx > 0 and ly > 0
    x0 = 0.0
    y0 = 0.0

    # Validation checks
    if is_junction:
        if wx <= 0 or wy <= 0:
            raise ValueError(f"Both leg widths must be positive: got leg_x_width={wx}, leg_y_width={wy}")
        x0 = _leg_position(core, junc.leg_y_align, junc.leg_y_offset, "leg_y")
        y0 = _leg_position(core, junc.leg_x_align, junc.leg_x_offset, "leg_x")
    elif lx > 0 and wx <= 0:
        raise ValueError(f"leg_x_width must be positive: got {wx}")
    elif ly > 0 and wy <= 0:
        raise ValueError(f"leg_y_width must be positive: got {wy}")

    # Radii
    r_outer = edges.outer_corner_radius if edges.outer_corner_radius is not None else edges.corner_radius
    r_inner = edges.inner_corner_radius if edges.inner_corner_radius is not None else edges.corner_radius
    r_end = edges.end_corner_radius
    r_top = edges.edge_radius
    # The narrowest side of the piece, which limits the hollow and the top edge; a short leg can be it.
    min_side = min(wx, wy) if is_junction else (min(lx, wx) if lx > 0 else min(ly, wy))

    with BuildPart() as builder:
        # Base 2D profile
        with BuildSketch(Plane.XY) as sk:
            if is_junction:
                with Locations((0.0, y0)):
                    Rectangle(lx, wx, align=(Align.MIN, Align.MIN))
                with Locations((x0, 0.0)):
                    Rectangle(wy, ly, align=(Align.MIN, Align.MIN))
            elif lx > 0:
                eff_cr = (
                    max(0.0, min(edges.corner_radius, min(lx, wx) / 2.0 - 0.05)) if edges.corner_radius > 0 else 0.0
                )
                if eff_cr > 0.05:
                    RectangleRounded(lx, wx, radius=eff_cr, align=(Align.MIN, Align.MIN))
                else:
                    Rectangle(lx, wx, align=(Align.MIN, Align.MIN))
            else:
                eff_cr = (
                    max(0.0, min(edges.corner_radius, min(ly, wy) / 2.0 - 0.05)) if edges.corner_radius > 0 else 0.0
                )
                if eff_cr > 0.05:
                    RectangleRounded(wy, ly, radius=eff_cr, align=(Align.MIN, Align.MIN))
                else:
                    Rectangle(wy, ly, align=(Align.MIN, Align.MIN))
        extrude(amount=h)

        # Hollow underside pocket (if enabled)
        if hollow.enabled and h > hollow.top_thickness + 1.0:
            eff_wall = min(hollow.wall_thickness, min_side / 2.0 - 0.5)
            if eff_wall > 0.5:
                with BuildSketch(Plane.XY) as sk_inner:
                    offset(sk.sketch, amount=-eff_wall)
                extrude(sk_inner.sketch, amount=h - hollow.top_thickness, mode=Mode.SUBTRACT)

        # Vertical corner fillets for L / T / Cross junction pieces
        if is_junction:
            eps = 1e-3
            outer_pts = []
            if x0 < eps and y0 < eps:
                outer_pts.append((0.0, 0.0))
            if abs((x0 + wy) - lx) < eps and y0 < eps:
                outer_pts.append((lx, 0.0))
            if x0 < eps and abs((y0 + wx) - ly) < eps:
                outer_pts.append((0.0, ly))
            if abs((x0 + wy) - lx) < eps and abs((y0 + wx) - ly) < eps:
                outer_pts.append((lx, ly))

            inner_pts = []
            if x0 > eps and y0 > eps:
                inner_pts.append((x0, y0))
            if (lx - (x0 + wy)) > eps and y0 > eps:
                inner_pts.append((x0 + wy, y0))
            if x0 > eps and (ly - (y0 + wx)) > eps:
                inner_pts.append((x0, y0 + wx))
            if (lx - (x0 + wy)) > eps and (ly - (y0 + wx)) > eps:
                inner_pts.append((x0 + wy, y0 + wx))

            def _edge_matches(edge, pts):
                c = edge.center()
                return any(abs(c.X - px) < 1e-2 and abs(c.Y - py) < 1e-2 for px, py in pts)

            arm_spans = [d for d in (x0, lx - (x0 + wy), y0, ly - (y0 + wx)) if d > eps]
            min_span = min(arm_spans) if arm_spans else min(lx, ly)

            eff_rout = max(0.0, min(r_outer, min(lx, ly) * 0.45))
            eff_rin = max(0.0, min(r_inner, min(wx, wy) * 0.85, min_span * 0.85))
            eff_rend = max(0.0, min(r_end, min(wx, wy) * 0.45))

            if eff_rout > 0.05 and outer_pts:
                outer_edges = [e for e in builder.edges().filter_by(Axis.Z) if _edge_matches(e, outer_pts)]
                if outer_edges:
                    fillet(outer_edges, radius=eff_rout)

            if eff_rin > 0.05 and inner_pts:
                inner_edges = [e for e in builder.edges().filter_by(Axis.Z) if _edge_matches(e, inner_pts)]
                if inner_edges:
                    fillet(inner_edges, radius=eff_rin)

            if eff_rend > 0.05:
                skip_pts = outer_pts + inner_pts
                end_edges = [
                    e
                    for e in builder.edges().filter_by(Axis.Z)
                    if not _edge_matches(e, skip_pts)
                    and (
                        abs(e.center().X) < 1e-2
                        or abs(e.center().X - lx) < 1e-2
                        or abs(e.center().Y) < 1e-2
                        or abs(e.center().Y - ly) < 1e-2
                    )
                ]
                if end_edges:
                    fillet(end_edges, radius=eff_rend)

        # Top perimeter edge treatment (fillet or chamfer)
        if r_top > 0.05 and h > r_top:
            max_er = min(h * 0.8, min_side * 0.45)
            if hollow.enabled:
                max_er = min(max_er, hollow.wall_thickness * 0.8)
            er = min(r_top, max_er)

            if er > 0.05:
                top_face = builder.faces().sort_by(Axis.Z)[-1]
                top_outer_edges = top_face.outer_wire().edges()
                if edges.edge_treatment.lower() == "chamfer":
                    chamfer(top_outer_edges, length=er)
                else:
                    fillet(top_outer_edges, radius=er)

        # Finger-lift scoop (if enabled)
        if notch.enabled and notch.radius > 0:
            fn_r = notch.radius
            fn_d = min(notch.depth, h * 0.5)
            if is_junction:
                cx = x0 + wy / 2.0
                cy = y0 + wx / 2.0
            elif lx > 0:
                cx = lx / 2.0
                cy = wx / 2.0
            else:
                cx = wy / 2.0
                cy = ly / 2.0
            cz = h + fn_r - fn_d
            with Locations((cx, cy, cz)):
                Sphere(radius=fn_r, mode=Mode.SUBTRACT)

        # Notches & cutouts (if enabled)
        if cutouts.enabled and cutouts.items:
            for cutout in cutouts.items:
                _apply_cutout(cutout, lx, wx, ly, wy, h, x0=x0, y0=y0)

    assert builder.part is not None, "Failed to generate spacer solid"
    part = builder.part

    # Optional mirroring (e.g. invert L-shape for opposite drawer corner)
    if junc.mirror_x:
        part = part.mirror(Plane.YZ)
    if junc.mirror_y:
        part = part.mirror(Plane.XZ)
    if junc.mirror_x or junc.mirror_y:
        bb = part.bounding_box()
        part = part.translate((-bb.min.X, -bb.min.Y, -bb.min.Z))

    return part


def export_filename(params: SpacerParams) -> str:
    """Return standardized lowercase filename stem (without extension) for exports."""
    c, j = params.core, params.junction
    lx, ly = _legs(c)
    if lx > 0 and ly > 0:
        dim_str = f"{int(lx)}x{int(ly)}x{int(c.height)}mm"
        x0 = _leg_position(c, j.leg_y_align, j.leg_y_offset, "leg_y")
        y0 = _leg_position(c, j.leg_x_align, j.leg_x_offset, "leg_x")
        mid_x = 1e-3 < x0 < (lx - c.leg_y_width - 1e-3)
        mid_y = 1e-3 < y0 < (ly - c.leg_x_width - 1e-3)
        if mid_x and mid_y:
            variant = "cross"
        elif mid_x or mid_y:
            variant = "t_shape"
        else:
            variant = "corner"
    elif lx > 0:
        dim_str = f"{int(lx)}x{int(c.leg_x_width)}x{int(c.height)}mm"
        variant = "straight"
    else:
        dim_str = f"{int(ly)}x{int(c.leg_y_width)}x{int(c.height)}mm"
        variant = "straight"

    if j.mirror_x or j.mirror_y:
        variant += "_mirrored"

    return f"spacer_{dim_str}_{variant}"


if __name__ == "__main__":
    from slidercad import main

    main()
