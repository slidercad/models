"""Bolt heads, the listed nuts and inserts, and cutters for fastener holes and printed threads."""

from __future__ import annotations

__role__ = "helper"

import math
from dataclasses import dataclass
from functools import cache
from typing import Any, Literal

from build123d import (
    Align,
    BuildPart,
    BuildSketch,
    Color,
    Cone,
    Cylinder,
    Edge,
    Face,
    Locations,
    Part,
    Plane,
    Rot,
    SlotCenterToCenter,
    Solid,
    Wire,
    extrude,
    loft,
    sweep,
)
from slidercad import group, load_preset, param

from specs.heat_set_insert import HeatSetInsertParams
from specs.machine_screw import MachineScrewParams
from specs.nut import NutParams

HeadStyle = Literal["through", "counterbore", "flanged_button", "countersunk"]

BOLT_TO_SCREW_PRESET: dict[str, str] = {
    "5/16": "5_16in",
    "1/4": "1_4in",
    "M10": "m10",
    "M8": "m8",
    "M6": "m6",
    "M5": "m5",
    "M4": "m4",
    "M3": "m3",
}

# The library's Ruthex inserts, the ones an Auto insert chooses from.
_RUTHEX_PRESETS: tuple[str, ...] = (
    "ruthex_m2",
    "ruthex_m2_5",
    "ruthex_m3",
    "ruthex_m3_short",
    "ruthex_m3_voron",
    "ruthex_m4",
    "ruthex_m4_short",
    "ruthex_m5",
    "ruthex_m5_short",
    "ruthex_m6",
    "ruthex_m6_short",
    "ruthex_m8",
    "ruthex_no4",
    "ruthex_no8",
    "ruthex_no10",
    "ruthex_1_4in",
    "ruthex_5_16in",
)

NutKind = Literal["jam", "hex", "square"]

_NUT_THREADS: tuple[str, ...] = ("m2", "m2_5", "m3", "m4", "m5", "m6", "m8", "m10", "1_4in", "5_16in")
# The threads with a nut of each kind in the library's Nut spec; #4 to #12 only come as full hex nuts.
_NUT_SIZES: dict[NutKind, tuple[str, ...]] = {
    "jam": _NUT_THREADS,
    "hex": (*_NUT_THREADS, "no4", "no6", "no8", "no10", "no12"),
    "square": _NUT_THREADS,
}


# Standard DIN 934 / ASME B18.2.2 hex nut (across_flats_mm, thickness_mm) keyed by nominal major diameter (mm).
HEX_NUT_SPECS: dict[float, tuple[float, float]] = {
    2.0: (4.0, 1.6),
    2.5: (5.0, 2.0),
    2.84: (6.35, 2.49),
    3.0: (5.5, 2.4),
    3.51: (7.94, 2.90),
    4.0: (7.0, 3.2),
    4.17: (8.73, 3.30),
    4.83: (9.53, 3.30),
    5.0: (8.0, 4.0),
    5.49: (11.11, 4.09),
    6.0: (10.0, 5.0),
    6.35: (11.11, 5.56),
    7.94: (12.70, 6.75),
    8.0: (13.0, 6.5),
    10.0: (17.0, 8.0),
}

# Standard DIN 562 (thin metric) / ASME B18.2.2 (inch) square nut (across_flats_mm, thickness_mm).
SQUARE_NUT_SPECS: dict[float, tuple[float, float]] = {
    2.0: (4.0, 1.2),
    2.5: (5.0, 1.6),
    3.0: (5.5, 1.8),
    4.0: (7.0, 2.2),
    5.0: (8.0, 2.7),
    6.0: (10.0, 3.2),
    6.35: (11.11, 5.56),
    7.94: (12.70, 6.75),
    8.0: (13.0, 4.0),
    10.0: (17.0, 5.0),
}


def resolve_hex_nut(screw: MachineScrewParams) -> tuple[float, float]:
    """Return ``(across_flats, thickness)`` in mm for a standard hex nut matching ``screw``."""
    d = screw.major_diameter
    for nom_d, spec in HEX_NUT_SPECS.items():
        if abs(d - nom_d) <= 0.08:
            return spec
    return (round(d * 1.65, 1), round(d * 0.8, 1))


def resolve_square_nut(screw: MachineScrewParams) -> tuple[float, float]:
    """Return ``(across_flats, thickness)`` in mm for a standard thin square nut matching ``screw``."""
    d = screw.major_diameter
    for nom_d, spec in SQUARE_NUT_SPECS.items():
        if abs(d - nom_d) <= 0.08:
            return spec
    return (round(d * 1.65, 1), round(d * 0.55, 1))


@cache
def ruthex_inserts() -> dict[str, HeatSetInsertParams]:
    """The Ruthex inserts by preset key, read from the spec once."""
    return {key: load_preset(HeatSetInsertParams, key) for key in _RUTHEX_PRESETS}


@cache
def listed_nuts(kind: NutKind) -> dict[str, NutParams]:
    """The library's nuts of one kind by preset key, read from the spec once."""
    keys = (f"{size}_{kind}" for size in _NUT_SIZES[kind])
    return {key: load_preset(NutParams, key) for key in keys}


def listed_nut(screw: MachineScrewParams, kind: NutKind) -> NutParams | None:
    """The library's nut of ``kind`` for ``screw``, if it lists one."""
    return next((nut for nut in listed_nuts(kind).values() if takes_screw(nut, screw)), None)


def takes_screw(hardware: NutParams | HeatSetInsertParams, screw: MachineScrewParams) -> bool:
    """Whether the nut or insert has the thread of ``screw``."""
    # Tight, as M8 and 5/16" are only 0.06 mm apart.
    return abs(hardware.thread_diameter - screw.major_diameter) < 0.02


def reference_insert(insert: HeatSetInsertParams) -> Solid:
    """The brass insert at its widest, from Z=0 upward, for previews."""
    body = Solid.make_cylinder(insert.outer_diameter / 2.0, insert.length)
    bore = Solid.make_cylinder(insert.thread_diameter / 2.0, insert.length)
    part = body - bore
    part.label = "Reference Insert"
    part.color = Color(0.55, 0.58, 0.64)  # solid gray because it sits in a pocket
    return part


def head_style_compatible(screw: MachineScrewParams, head_style: HeadStyle | None) -> str | None:
    """Return a reason if ``screw`` does not list the head that ``head_style`` needs, else ``None``."""
    if head_style == "counterbore" and screw.socket is None:
        return "No socket head listed"
    if head_style == "flanged_button" and screw.flanged_button is None:
        return "No flanged button head listed"
    if head_style == "countersunk" and screw.flat is None:
        return "No flat head listed"
    return None


def _head_compatible(screw: MachineScrewParams, p: Any) -> str | None:
    return head_style_compatible(screw, getattr(getattr(p, "fastener", None), "head_style", None))


@dataclass
class FastenerParams:
    """Fastener size, head style, and optional slot elongation."""

    screw: MachineScrewParams = group(
        MachineScrewParams,
        label="Bolt",
        description="Pick a screw size or add your own in Machine Screw",
        preset="m5",
        compatible=_head_compatible,
    )
    head_style: HeadStyle = param(
        "counterbore",
        label="Head Style",
        description="Plain through hole, recess for a socket or flanged button head, or flat-head countersink",
    )
    head_depth: float | None = param(
        None,
        label="Counterbore Depth",
        description="How deep the bolt head sits; Auto sinks it flush",
        unit="mm",
        min=1.0,
        max=20.0,
        step=0.1,
        when={"head_style": ["counterbore", "flanged_button"]},
    )
    slot_elongation: float = param(
        0.0,
        label="Slot Elongation",
        description="Extra slot length for adjusting the position; 0 makes round holes",
        unit="mm",
        min=0.0,
        max=20.0,
        step=0.5,
    )


@dataclass(frozen=True)
class ResolvedFastener:
    """Concrete fastener dimensions resolved from FastenerParams and profile defaults."""

    hole_diameter: float
    head_style: HeadStyle
    head_diameter: float
    head_depth: float
    countersink_angle: float
    slot_elongation: float

    @property
    def recessed(self) -> bool:
        """Whether the head sits in a flat-bottomed recess."""
        return self.head_style in ("counterbore", "flanged_button")


def resolve_fastener(params: Any, *, auto_bolt: str = "5/16") -> ResolvedFastener:
    """Resolve ``FastenerParams`` (or ``TSlotFastenerParams``) into concrete dimensions."""
    screw = params.screw or load_preset(MachineScrewParams, BOLT_TO_SCREW_PRESET.get(auto_bolt, "5_16in"))
    hole_d = screw.clearance_diameter if screw.clearance_diameter is not None else screw.major_diameter + 0.4
    if params.head_style == "countersunk":
        if screw.flat is not None:
            head_d = screw.flat.diameter + 0.6
            cs_angle = screw.flat.angle
        else:
            head_d = screw.major_diameter * 2.0 + 0.6
            cs_angle = 90.0
        default_head_depth = hole_d
    elif params.head_style == "counterbore":
        if screw.socket is not None:
            head_d = screw.socket.diameter + 0.8
            default_head_depth = screw.socket.height + 0.4
        else:
            head_d = screw.major_diameter * 1.75 + 0.8
            default_head_depth = screw.major_diameter + 0.4
        cs_angle = 90.0
    elif params.head_style == "flanged_button":
        # Roomier than a socket head, as the flange size varies between makers.
        if screw.flanged_button is not None:
            head_d = screw.flanged_button.diameter + 1.2
            default_head_depth = screw.flanged_button.height + 0.6
        else:
            head_d = screw.major_diameter * 2.3 + 1.2
            default_head_depth = screw.major_diameter * 0.55 + 0.6
        cs_angle = 90.0
    else:  # through
        head_d = (screw.socket.diameter + 0.8) if screw.socket is not None else hole_d + 3.0
        default_head_depth = (screw.socket.height + 0.4) if screw.socket is not None else hole_d
        cs_angle = 90.0

    head_depth = params.head_depth if params.head_depth is not None else default_head_depth
    return ResolvedFastener(
        hole_diameter=hole_d,
        head_style=params.head_style,
        head_diameter=max(hole_d + 0.4, head_d),
        head_depth=max(0.5, head_depth),
        countersink_angle=cs_angle,
        slot_elongation=max(0.0, params.slot_elongation),
    )


def countersink_depth(resolved: ResolvedFastener) -> float:
    """How deep the cone for a countersunk head reaches below the surface."""
    half_angle = math.radians(resolved.countersink_angle / 2.0)
    return (resolved.head_diameter - resolved.hole_diameter) / 2.0 / max(0.1, math.tan(half_angle))


def _extrude_profile_along_neg_z(
    *, diameter: float, z_top: float, height: float, slot_elongation: float, slot_axis: Literal["X", "Y"]
) -> None:
    """Create a round or slotted prism inside the active BuildPart from z_top downward."""
    if height <= 0.0:
        return
    if slot_elongation <= 0.0:
        with Locations((0, 0, z_top)):
            Cylinder(radius=diameter / 2.0, height=height, align=(Align.CENTER, Align.CENTER, Align.MAX))
        return

    rot_z = 90.0 if slot_axis == "Y" else 0.0
    with BuildSketch(Plane.XY.offset(z_top).rotated((0, 0, rot_z))) as sk:
        SlotCenterToCenter(slot_elongation, diameter)
    extrude(sk.sketch, amount=-height)


def create_fastener_cutout(
    resolved: ResolvedFastener,
    *,
    depth: float,
    head_face_z: float = 0.0,
    head_clearance_above: float = 0.5,
    min_remaining_wall: float = 2.5,
    slot_axis: Literal["X", "Y"] = "X",
) -> Part:
    """Build a single solid cutter for a through, recessed, or countersunk fastener."""
    through_bottom = head_face_z - depth - 0.5
    through_top = head_face_z + head_clearance_above
    through_height = through_top - through_bottom

    with BuildPart() as cutter:
        _extrude_profile_along_neg_z(
            diameter=resolved.hole_diameter,
            z_top=through_top,
            height=through_height,
            slot_elongation=resolved.slot_elongation,
            slot_axis=slot_axis,
        )

        if resolved.recessed:
            max_cb_depth = max(0.0, depth - min_remaining_wall)
            cb_depth = min(resolved.head_depth, max_cb_depth)
            cb_top = head_face_z + head_clearance_above
            cb_height = cb_depth + head_clearance_above
            if cb_height > 0.0 and cb_depth > 0.0:
                _extrude_profile_along_neg_z(
                    diameter=resolved.head_diameter,
                    z_top=cb_top,
                    height=cb_height,
                    slot_elongation=resolved.slot_elongation,
                    slot_axis=slot_axis,
                )
        elif resolved.head_style == "countersunk":
            cs_depth = min(countersink_depth(resolved), max(0.6, depth - 0.5))

            if resolved.slot_elongation <= 0.0:
                with Locations((0, 0, head_face_z - cs_depth)):
                    Cone(
                        bottom_radius=resolved.hole_diameter / 2.0,
                        top_radius=resolved.head_diameter / 2.0,
                        height=cs_depth,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                    )
            else:
                rot_z = 90.0 if slot_axis == "Y" else 0.0
                with BuildSketch(Plane.XY.offset(head_face_z).rotated((0, 0, rot_z))) as sk_top:
                    SlotCenterToCenter(resolved.slot_elongation, resolved.head_diameter)
                with BuildSketch(Plane.XY.offset(head_face_z - cs_depth).rotated((0, 0, rot_z))) as sk_bot:
                    SlotCenterToCenter(resolved.slot_elongation, resolved.hole_diameter)
                loft([sk_top.sketch, sk_bot.sketch])

            if head_clearance_above > 0.0:
                _extrude_profile_along_neg_z(
                    diameter=resolved.head_diameter,
                    z_top=head_face_z + head_clearance_above,
                    height=head_clearance_above,
                    slot_elongation=resolved.slot_elongation,
                    slot_axis=slot_axis,
                )
        elif head_clearance_above > 0.5:
            _extrude_profile_along_neg_z(
                diameter=resolved.head_diameter,
                z_top=head_face_z + head_clearance_above,
                height=head_clearance_above,
                slot_elongation=resolved.slot_elongation,
                slot_axis=slot_axis,
            )

    return cutter.part


def create_internal_thread_features(
    *, major_diameter: float, pitch: float, z_bottom: float, z_top: float, clearance: float = 0.3
) -> tuple[Part, Part]:
    """Build ``(bore_cutter, thread_ridge)`` for a 3D-printable vertical ISO 60° internal thread.

    Subtract ``bore_cutter`` (major-diameter cylinder + top/bottom lead-in chamfers)
    from the host solid, then union ``thread_ridge`` (inward-pointing helical thread
    coil overlapping into the bore wall) for reliable single-solid OCCT booleans.
    """
    eff_major = max(2.0, major_diameter + max(0.0, clearance))
    safe_pitch = max(0.4, pitch)
    height = max(safe_pitch * 3.0, z_top - z_bottom)
    h_tri = safe_pitch * math.sqrt(3.0) / 2.0
    minor_r = max(0.6, eff_major / 2.0 - 5.0 * h_tri / 8.0)
    major_r = eff_major / 2.0
    lead = min(safe_pitch * 0.9, 1.0, height * 0.2)

    with BuildPart() as bore:
        with Locations((0, 0, z_bottom - 0.5)):
            Cylinder(radius=major_r, height=height + 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        if lead > 0.1:
            with Locations((0, 0, z_top - lead)):
                Cone(
                    bottom_radius=major_r,
                    top_radius=major_r + 0.4,
                    height=lead + 0.25,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
            with Locations((0, 0, z_bottom - 0.25)):
                Cone(
                    bottom_radius=major_r + 0.4,
                    top_radius=major_r,
                    height=lead + 0.25,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )

    eps = 0.25
    hw_crest = 0.125 * safe_pitch
    hw_root = 0.42 * safe_pitch
    z_start = z_bottom + lead + hw_root
    z_end = z_top - lead - hw_root
    thread_h = max(safe_pitch, z_end - z_start)

    helix = Edge.make_helix(pitch=safe_pitch, height=thread_h, radius=major_r, center=(0, 0, z_start))
    z_axis_edge = Edge.make_line((0, 0, z_start - safe_pitch), (0, 0, z_start + thread_h + safe_pitch))
    # Profile normal points along +Y (matching helix start tangent) for valid outward solid orientation.
    profile_face = Face(
        Wire.make_polygon(
            [
                (minor_r, 0.0, z_start + hw_crest),
                (major_r + eps, 0.0, z_start + hw_root),
                (major_r + eps, 0.0, z_start - hw_root),
                (minor_r, 0.0, z_start - hw_crest),
            ]
        )
    )
    # Build inside an isolated BuildPart so sweep() never leaks into a caller's active BuildPart.
    with BuildPart() as ridge_part:
        sweep(profile_face, path=helix, binormal=z_axis_edge)
    # Rotate slightly around Z so the helical seam never coincides with the bore cylinder seam.
    ridge = Rot(0, 0, 17.0) * ridge_part.part
    return bore.part, ridge
