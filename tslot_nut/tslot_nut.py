"""Slide-in or drop-in T-slot nut with captive hex/square nut, heat-set insert, or printed thread."""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, replace
from functools import cache
from typing import Literal

from build123d import (
    Align,
    Box,
    BuildPart,
    BuildSketch,
    Circle,
    Color,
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
    RegularPolygon,
    Rot,
    Solid,
    extrude,
    insert,
    loft,
)
from slidercad import group, load_preset, param, register_libraries

register_libraries(__file__)
from components.tslot_extrusion import reference_extrusion
from helpers.fasteners import (
    BOLT_TO_SCREW_PRESET,
    create_internal_thread_features,
    reference_insert,
    resolve_hex_nut,
    resolve_square_nut,
    ruthex_inserts,
    takes_screw,
)
from helpers.tslot import cavity_width_at_depth, compute_slot_geometry, height_to_clear, slot_center_offsets
from specs.heat_set_insert import HeatSetInsertParams
from specs.machine_screw import MachineScrewParams
from specs.tslot_profile import TSlotProfileParams

MODEL_NAME: str = "T-Slot Nut"

# Side wall beside the nut pocket, insert hole or thread, in mm.
_DROP_IN_FIT_WALL = 1.15  # a bolt size is offered for drop-in from here up
_DROP_IN_MIN_WALL = 0.9  # fit settings may thin a drop-in wall down to here
_SLIDE_IN_FIT_WALL = 0.9
_SLIDE_IN_MIN_WALL = 0.45  # one printed line
_DROP_IN_MIN_ROOF = 1.0  # over a captive nut, where the lips bear
_INSERT_ROOF = 1.0  # over a heat-set insert, towards the lips
_BESIDE_INSERT = 0.6  # beside its widest knurls, as it is pressed in hot
_DROP_IN_EXTRA_CLEARANCE = 0.15  # a drop-in body is this much narrower than the cavity, so it can turn

# Sizes Auto steps down through when the profile's bolt is too wide to drop in.
_SMALLER_BOLTS = ("m8", "m6", "m5", "m4", "m3", "m2_5")

_FASTENER_NAMES = {
    "hex_nut": "hex nut",
    "square_nut": "square nut",
    "heat_set_insert": "heat-set insert",
    "printed_thread": "printed thread",
}


@cache
def _screw_preset(key: str) -> MachineScrewParams:
    # Auto is worked out on every slider move, for every profile and screw.
    return load_preset(MachineScrewParams, key)


def _auto_bolt_preset(p: TSlotNutParams) -> str:
    """The profile's bolt, or the largest one up to it that leaves sound walls or has an insert that fits."""
    default = BOLT_TO_SCREW_PRESET.get(p.profile.default_bolt, "5_16in")
    heat_set = p.nut.fastener_type == "heat_set_insert"
    if p.nut.insertion != "drop_in" and not heat_set:
        return default
    # Default fit and insert, so tuning a clearance or picking an insert never swaps the bolt.
    nominal = replace(p, fit=TSlotNutFitParams(), nut=replace(p.nut, insert=None))
    largest = _screw_preset(default).major_diameter
    smallest = 2.5 if p.nut.fastener_type in ("hex_nut", "square_nut") else 3.0
    for key in (default, *_SMALLER_BOLTS):
        screw = _screw_preset(key)
        if smallest <= screw.major_diameter <= largest and _nut_screw_compatible(screw, nominal) is None:
            return key
    return default


def _max_neck_height(p: TSlotNutParams) -> float:
    return round(max(0.0, p.profile.effective_lip_depth - 0.1), 2)


def _resolve_screw(params: TSlotNutParams) -> MachineScrewParams:
    return params.nut.screw or _screw_preset(_auto_bolt_preset(params))


def _ruthex_for(screw: MachineScrewParams) -> list[str]:
    """Keys of the Ruthex inserts with the thread of ``screw``, longest first."""
    inserts = ruthex_inserts()
    keys = [key for key, brass in inserts.items() if takes_screw(brass, screw)]
    return sorted(keys, key=lambda key: -inserts[key].length)


def _auto_insert_preset(p: TSlotNutParams) -> str:
    """The longest Ruthex insert with the bolt's thread that fits the slot."""
    inserts = ruthex_inserts()
    screw = _resolve_screw(p)
    keys = _ruthex_for(screw)
    for key in keys:
        if _insert_problem(inserts[key], screw, p, wall=_min_wall(p)) is None:
            return key
    # Nothing fits, so the model refuses: show the smallest of the thread, or of the nearest one.
    keys = keys or list(inserts)
    return min(keys, key=lambda k: (abs(inserts[k].thread_diameter - screw.major_diameter), inserts[k].length))


def _resolve_insert(p: TSlotNutParams) -> HeatSetInsertParams:
    return p.nut.insert or ruthex_inserts()[_auto_insert_preset(p)]


def _resolve_feature_width(screw: MachineScrewParams, p: TSlotNutParams) -> float:
    ftype = p.nut.fastener_type
    if ftype == "hex_nut":
        af, _ = resolve_hex_nut(screw)
        eff_af = p.fit.nut_width_override if p.fit.nut_width_override is not None else af
        return eff_af + p.fit.nut_clearance
    if ftype == "square_nut":
        af, _ = resolve_square_nut(screw)
        eff_af = p.fit.nut_width_override if p.fit.nut_width_override is not None else af
        return eff_af + p.fit.nut_clearance
    if ftype == "heat_set_insert":
        return _resolve_insert(p).hole_diameter
    return screw.major_diameter + p.fit.thread_clearance


def _resolve_nut_thickness(screw: MachineScrewParams, p: TSlotNutParams) -> float:
    _, std_h = resolve_hex_nut(screw) if p.nut.fastener_type == "hex_nut" else resolve_square_nut(screw)
    return p.fit.nut_thickness_override if p.fit.nut_thickness_override is not None else std_h


def _neck_width(p: TSlotNutParams) -> float:
    return max(2.0, compute_slot_geometry(p.profile).slot_open - 2.0 * p.fit.neck_clearance)


def _body_width(p: TSlotNutParams) -> float:
    """The body's width where it is narrowest along a side wall, leaving aside the slope to the slot floor."""
    if p.nut.insertion == "drop_in":
        return _neck_width(p)  # the whole nut has to pass the slot opening
    return compute_slot_geometry(p.profile).inner_w - 2.0 * p.fit.cavity_clearance


def _fit_wall(p: TSlotNutParams) -> float:
    return _DROP_IN_FIT_WALL if p.nut.insertion == "drop_in" else _SLIDE_IN_FIT_WALL


def _min_wall(p: TSlotNutParams) -> float:
    return _DROP_IN_MIN_WALL if p.nut.insertion == "drop_in" else _SLIDE_IN_MIN_WALL


def _heights(p: TSlotNutParams) -> tuple[float, float]:
    """``(body, neck)``: the height behind the lips and the ridge in the slot mouth."""
    lip = p.profile.effective_lip_depth
    body_h = max(1.8, compute_slot_geometry(p.profile).depth - lip - p.fit.floor_clearance)
    if p.nut.neck_height is None:
        return body_h, max(0.0, lip - 0.5)
    return body_h, min(max(0.0, p.nut.neck_height), max(0.0, lip - 0.1))


def _side_wall(screw: MachineScrewParams, p: TSlotNutParams) -> float:
    """Wall left on each side of the pocket or hole where the body is narrowest."""
    return (_body_width(p) - _resolve_feature_width(screw, p)) / 2.0


def _insert_clear_width(brass: HeatSetInsertParams, p: TSlotNutParams) -> float:
    """The cavity width, less the clearances, that the body needs for ``brass`` and the plastic beside it."""
    extra = _DROP_IN_EXTRA_CLEARANCE if p.nut.insertion == "drop_in" else 0.0
    return brass.outer_diameter + 2.0 * _BESIDE_INSERT + extra


def _insert_seat(brass: HeatSetInsertParams, p: TSlotNutParams) -> float | None:
    """How far above the floor face ``brass`` sits, as low as it stays clear of the sloped walls.

    The hole is open below it. None where the body is nowhere wide enough.
    """
    fit = p.fit
    g = compute_slot_geometry(p.profile)
    bottom = g.depth - fit.floor_clearance
    width = _insert_clear_width(brass, p)
    seat = height_to_clear(p.profile, width, floor_clearance=fit.floor_clearance, cavity_clearance=fit.cavity_clearance)
    if seat is None:
        return None
    # The walls round in again just behind the lips.
    top = min(seat + brass.length, _heights(p)[0])
    if cavity_width_at_depth(p.profile, bottom - top, geom=g) - 2.0 * fit.cavity_clearance < width - 1e-6:
        return None
    return seat


def _neck_takes(brass: HeatSetInsertParams, p: TSlotNutParams) -> bool:
    """Whether the neck leaves ``brass`` the wall the maker asks for, and plastic beside its knurls."""
    neck_w = _neck_width(p)
    return (
        neck_w >= brass.outer_diameter + 2.0 * _BESIDE_INSERT - 1e-6
        and (neck_w - brass.hole_diameter) / 2.0 >= brass.min_wall - 1e-6
    )


def _insert_ceiling(brass: HeatSetInsertParams, p: TSlotNutParams) -> float:
    """The height above the floor face that ``brass`` and the plastic over it may reach."""
    body_h, neck_h = _heights(p)
    return body_h + neck_h if _neck_takes(brass, p) else body_h


def _insert_problem(
    brass: HeatSetInsertParams, screw: MachineScrewParams, p: TSlotNutParams, *, wall: float
) -> str | None:
    """Why ``brass`` cannot sit whole in the nut with ``wall`` beside its hole, or None."""
    if not takes_screw(brass, screw):
        return f"For a {brass.thread_diameter:g} mm thread, not {screw.major_diameter:g} mm"
    too_wide = "Too wide to drop through this slot" if p.nut.insertion == "drop_in" else "Too wide for this slot"
    body_w = _body_width(p)
    if body_w < max(brass.hole_diameter + 2.0 * wall, brass.outer_diameter + 2.0 * _BESIDE_INSERT) - 1e-6:
        return too_wide
    seat = _insert_seat(brass, p)
    if seat is None:
        return too_wide
    if seat + brass.length + _INSERT_ROOF > _insert_ceiling(brass, p) + 1e-4:
        return "Too long for this slot"
    return None


def _insert_compatible(brass: HeatSetInsertParams, p: TSlotNutParams) -> str | None:
    if p.nut.fastener_type != "heat_set_insert":
        return None
    return _insert_problem(brass, _resolve_screw(p), p, wall=_min_wall(p))


def _screw_insert_problem(screw: MachineScrewParams, p: TSlotNutParams) -> str | None:
    """Why no insert for ``screw`` fits: neither the one picked nor any from Ruthex."""
    inserts = [ruthex_inserts()[key] for key in _ruthex_for(screw)]
    if p.nut.insert is not None and takes_screw(p.nut.insert, screw):
        inserts.append(p.nut.insert)
    if not inserts:
        return "No Ruthex insert listed for this thread"
    problems = [_insert_problem(brass, screw, p, wall=_fit_wall(p)) for brass in inserts]
    if None in problems:
        return None
    shortest = min(range(len(inserts)), key=lambda i: inserts[i].length)
    problem = problems[shortest]
    return f"Insert {problem[0].lower()}{problem[1:]}"


def _nut_screw_compatible(screw: MachineScrewParams, p: TSlotNutParams) -> str | None:
    profile = p.profile
    ftype = p.nut.fastener_type
    if screw.major_diameter > profile.slot_opening:
        return f"Bolt exceeds {profile.slot_opening:g} mm slot opening"
    if ftype == "printed_thread":
        if screw.pitch is None:
            return "No thread pitch listed"
        if screw.major_diameter < 3.0:
            return "Too small for printed threads"
    if ftype == "heat_set_insert":
        return _screw_insert_problem(screw, p)

    drop_in = p.nut.insertion == "drop_in"
    if _side_wall(screw, p) < _fit_wall(p) - 1e-6:
        if drop_in:
            return f"Too wide to drop through the {profile.slot_opening:g} mm slot; use Slide-In or a smaller bolt"
        return f"Too wide for {profile.slot_inner_width - 2.0 * p.fit.cavity_clearance:.1f} mm slot cavity"

    if ftype in ("hex_nut", "square_nut"):
        nut_h = _resolve_nut_thickness(screw, p)
        body_h, neck_h = _heights(p)
        # A drop-in nut pulls on the lips beside the neck, so the neck does not add to its roof.
        room = body_h - _DROP_IN_MIN_ROOF if drop_in else body_h + neck_h - 1.0
        if nut_h + p.fit.nut_clearance > room:
            return f"Nut ({nut_h:g} mm) too thick for slot depth ({profile.slot_depth:g} mm)"

    return None


def _advice(problem: str, fixes: list[str]) -> str:
    text = ", or ".join(fixes)
    return f"{problem} {text[0].upper()}{text[1:]}."


def _insert_refusal(p: TSlotNutParams) -> str | None:
    screw = _resolve_screw(p)
    brass = _resolve_insert(p)
    if _insert_problem(brass, screw, p, wall=_min_wall(p)) is None:
        return None
    chosen = p.nut.insert is not None
    mismatch = not takes_screw(brass, screw)
    fixes = []
    if chosen and mismatch:
        problem = (
            f"The heat-set insert is for a {brass.thread_diameter:g} mm thread, "
            f"not the {screw.major_diameter:g} mm bolt."
        )
        fixes.append("set Heat-Set Insert to Auto")
    elif not chosen and not _ruthex_for(screw):
        problem = f"No Ruthex insert is listed for a {screw.major_diameter:g} mm bolt."
        fixes.append("pick your own in Heat-Set Insert")
    elif chosen:
        problem = f"The {brass.length:g} mm long heat-set insert does not fit whole in this slot."
        fixes.append("set Heat-Set Insert to Auto or a smaller one")
    elif p.nut.screw is not None:
        problem = f"No Ruthex insert for a {screw.major_diameter:g} mm bolt fits whole in this slot."
    else:
        problem = "No Ruthex insert for a bolt of 3 mm or more fits whole in this slot."
    if p.nut.screw is not None:
        fixes.append("pick the bolt it takes" if chosen and mismatch else "set Bolt Size to Auto or a smaller bolt")
    if p.nut.insertion == "drop_in" and not (chosen and mismatch):
        fixes.append("use Slide-In")
    fixes.append("change Thread Style")
    return _advice(problem, fixes)


def _refusal(p: TSlotNutParams) -> str | None:
    """Why these values cannot make a sound nut, and what to change."""
    if p.nut.fastener_type == "heat_set_insert":
        return _insert_refusal(p)
    screw = _resolve_screw(p)
    drop_in = p.nut.insertion == "drop_in"
    captive = p.nut.fastener_type in ("hex_nut", "square_nut")
    too_wide = _side_wall(screw, p) < _min_wall(p) - 1e-6
    too_thick = (
        drop_in
        and captive
        and _resolve_nut_thickness(screw, p) + p.fit.nut_clearance > _heights(p)[0] - _DROP_IN_MIN_ROOF + 1e-6
    )
    if not too_wide and not too_thick:
        return None

    what = f"{screw.major_diameter:g} mm {_FASTENER_NAMES[p.nut.fastener_type]}"
    if not too_wide:
        problem = f"The {what} is too thick for a drop-in nut in this slot."
    elif drop_in:
        problem = f"The {what} is too wide to drop through the {p.profile.slot_opening:g} mm slot."
    else:
        problem = f"The {what} leaves no side walls in the {p.profile.slot_inner_width:g} mm slot cavity."

    fixes = []
    if p.nut.screw is not None:
        fixes.append("set Bolt Size to Auto or a smaller bolt")
    if captive and (p.fit.nut_width_override is not None or p.fit.nut_thickness_override is not None):
        fixes.append("lower the nut overrides")
    if drop_in:
        fixes.append("use Slide-In")
    fixes.append("change Thread Style")
    return _advice(problem, fixes)


def _profile_compatible(profile: TSlotProfileParams, p: TSlotNutParams) -> str | None:
    if _refusal(replace(p, profile=profile)) is None:
        return None
    return f"Too small for this {_FASTENER_NAMES[p.nut.fastener_type]} and insertion style"


def _up_to(value: float, spare: float, *, lo: float, hi: float) -> float:
    """``value`` plus the ``spare`` it can still grow by, kept within ``lo`` and ``hi``."""
    return max(lo, min(hi, math.floor((value + spare) * 100.0 + 1e-6) / 100.0))


def _spare_width(p: TSlotNutParams) -> float:
    """How much wider the pocket or hole can get before its side walls are too thin."""
    return 2.0 * (_side_wall(_resolve_screw(p), p) - _min_wall(p))


def _inserts_in_play(p: TSlotNutParams) -> list[HeatSetInsertParams]:
    """The inserts a fit setting may leave room for: the one picked, or any Auto could take."""
    if p.nut.insert is not None:
        return [p.nut.insert]
    return [ruthex_inserts()[key] for key in _ruthex_for(_resolve_screw(p))]


def _max_neck_clearance(p: TSlotNutParams) -> float:
    drop_in = p.nut.insertion == "drop_in"
    if p.nut.fastener_type != "heat_set_insert":
        return _up_to(p.fit.neck_clearance, _spare_width(p) / 2.0, lo=0.05, hi=0.8) if drop_in else 0.8
    opening = compute_slot_geometry(p.profile).slot_open
    widest = []
    for brass in _inserts_in_play(p):
        seat = _insert_seat(brass, p)
        if seat is None:
            continue
        knurls = (opening - brass.outer_diameter) / 2.0 - _BESIDE_INSERT
        limit = min(knurls, (opening - brass.hole_diameter) / 2.0 - _min_wall(p)) if drop_in else 0.8
        if seat + brass.length + _INSERT_ROOF > _heights(p)[0]:  # it reaches into the neck
            limit = min(limit, knurls, (opening - brass.hole_diameter) / 2.0 - brass.min_wall)
        widest.append(limit)
    return _up_to(0.0, max(widest, default=0.0), lo=0.05, hi=0.8)


def _max_cavity_clearance(p: TSlotNutParams) -> float:
    if p.nut.fastener_type != "heat_set_insert":
        return 0.8
    g = compute_slot_geometry(p.profile)
    bottom = g.depth - p.fit.floor_clearance
    body_h = _heights(p)[0]
    widest = []
    for brass in _inserts_in_play(p):
        highest = _insert_ceiling(brass, p) - _INSERT_ROOF - brass.length
        if highest < 0.0:
            continue
        top = min(highest + brass.length, body_h)
        room = min(cavity_width_at_depth(p.profile, bottom - z, geom=g) for z in (highest, top))
        widest.append((room - _insert_clear_width(brass, p)) / 2.0)
    return _up_to(0.0, max(widest, default=0.0), lo=0.05, hi=0.8)


def _max_floor_clearance(p: TSlotNutParams) -> float:
    if p.nut.fastener_type != "heat_set_insert":
        return 1.5
    spare = [_insert_ceiling(i, p) - _INSERT_ROOF - i.length for i in _inserts_in_play(p)]
    return _up_to(p.fit.floor_clearance, max(spare, default=0.0), lo=0.05, hi=1.5)


def _min_neck_height(p: TSlotNutParams) -> float:
    """The lowest neck that still covers an insert reaching into it."""
    if p.nut.fastener_type != "heat_set_insert":
        return 0.0
    body_h = _heights(p)[0]
    needed = []
    for brass in _inserts_in_play(p):
        seat = _insert_seat(brass, p)
        if seat is None:
            continue
        over = seat + brass.length + _INSERT_ROOF - body_h
        if over <= 0.0 or _neck_takes(brass, p):
            needed.append(max(0.0, over))
    lowest = math.ceil(min(needed, default=0.0) * 10.0 - 1e-6) / 10.0
    return min(lowest, _max_neck_height(p))


def _max_nut_width(p: TSlotNutParams) -> float:
    screw = _resolve_screw(p)
    std_af, _ = resolve_hex_nut(screw) if p.nut.fastener_type == "hex_nut" else resolve_square_nut(screw)
    af = p.fit.nut_width_override if p.fit.nut_width_override is not None else std_af
    return _up_to(af, _spare_width(p), lo=4.0, hi=20.0)


def _max_nut_thickness(p: TSlotNutParams) -> float:
    if p.nut.insertion != "drop_in":
        return 10.0
    return _up_to(_heights(p)[0] - _DROP_IN_MIN_ROOF, -p.fit.nut_clearance, lo=1.2, hi=10.0)


def _max_nut_clearance(p: TSlotNutParams) -> float:
    return _up_to(p.fit.nut_clearance, _spare_width(p), lo=0.05, hi=0.8)


def _max_thread_clearance(p: TSlotNutParams) -> float:
    return _up_to(p.fit.thread_clearance, _spare_width(p), lo=0.0, hi=0.8)


def _hole_spacing_when(p: TSlotNutParams) -> bool:
    return p.nut.insertion == "slide_in" and p.nut.hole_count > 1


@dataclass
class TSlotNutCoreParams:
    """Insertion style, thread type, bolt size and bar layout."""

    insertion: Literal["slide_in", "drop_in"] = param(
        "slide_in",
        label="Insertion Style",
        description="Slide-in enters from the bar end; drop-in twists 90° in place and takes smaller bolts",
    )
    fastener_type: Literal["hex_nut", "square_nut", "heat_set_insert", "printed_thread"] = param(
        "hex_nut",
        label="Thread Style",
        description="Captive hex or square nut, brass heat-set insert, or printed internal thread",
    )
    screw: MachineScrewParams | None = group(
        MachineScrewParams,
        label="Bolt Size",
        description="Auto is the profile's bolt, or a smaller one if a drop-in nut or an insert needs it",
        preset=_auto_bolt_preset,
        enabled=False,
        compatible=_nut_screw_compatible,
    )
    insert: HeatSetInsertParams | None = group(
        HeatSetInsertParams,
        label="Heat-Set Insert",
        description="Auto is the longest Ruthex insert that fits; pick yours, or add it in Heat-Set Insert",
        preset=_auto_insert_preset,
        enabled=False,
        compatible=_insert_compatible,
        when={"fastener_type": "heat_set_insert"},
    )
    hole_count: int = param(
        1,
        label="Hole Count",
        description="Threaded holes spaced along a slide-in T-nut bar",
        min=1,
        max=3,
        step=1,
        when={"insertion": "slide_in"},
    )
    hole_spacing: float | None = param(
        None,
        label="Hole Spacing Override",
        description="Center-to-center distance between holes; Auto matches the extrusion width",
        unit="mm",
        min=12.0,
        max=80.0,
        step=0.5,
        when=_hole_spacing_when,
    )
    length: float | None = param(
        None,
        label="Nut Length Override",
        description="Length along the slot; Auto sizes cleanly around the nut or holes",
        unit="mm",
        min=10.0,
        max=160.0,
        step=1.0,
        when={"insertion": "slide_in"},
    )
    neck_height: float | None = param(
        None,
        label="Centering Neck Height",
        description="Ridge that rides in the slot mouth; Auto stops 0.5 mm below the outer face (0 removes it)",
        unit="mm",
        min=_min_neck_height,
        max=_max_neck_height,
        step=0.1,
    )


@dataclass
class TSlotNutFitParams:
    """Slot clearances and thread pocket tuning."""

    cavity_clearance: float = param(
        0.25,
        label="Slot Cavity Clearance",
        description="Gap per side inside the T-slot cavity; raise if the nut binds",
        unit="mm",
        min=0.05,
        max=_max_cavity_clearance,
        step=0.05,
    )
    neck_clearance: float = param(
        0.2,
        label="Slot Neck Clearance",
        description="Gap per side on the centering neck or drop-in width",
        unit="mm",
        min=0.05,
        max=_max_neck_clearance,
        step=0.05,
    )
    floor_clearance: float = param(
        0.3,
        label="Slot Floor Clearance",
        description="Clearance between the nut bottom and the slot floor",
        unit="mm",
        min=0.05,
        max=_max_floor_clearance,
        step=0.05,
    )
    anti_slide_ribs: bool = param(
        True,
        label="Anti-Slide Friction Ribs",
        description="Subtle side ribs on the neck that stop slide-in nuts slipping down vertical rails",
        when={"nut.insertion": "slide_in"},
    )
    nut_width_override: float | None = param(
        None,
        label="Nut Across-Flats Override",
        description="Auto uses a standard nut for the selected bolt; measure your nut to override",
        unit="mm",
        min=4.0,
        max=_max_nut_width,
        step=0.1,
        when={"nut.fastener_type": ["hex_nut", "square_nut"]},
    )
    nut_thickness_override: float | None = param(
        None,
        label="Nut Thickness Override",
        description="Auto uses standard DIN 934 / DIN 562 / ASME thickness",
        unit="mm",
        min=1.2,
        max=_max_nut_thickness,
        step=0.1,
        when={"nut.fastener_type": ["hex_nut", "square_nut"]},
    )
    nut_clearance: float = param(
        0.25,
        label="Nut Pocket Clearance",
        description="Total clearance added to the captive nut width and depth",
        unit="mm",
        min=0.05,
        max=_max_nut_clearance,
        step=0.05,
        when={"nut.fastener_type": ["hex_nut", "square_nut"]},
    )
    thread_clearance: float = param(
        0.3,
        label="Thread Fit Clearance",
        description="Extra diameter on printed threads; raise if the bolt binds",
        unit="mm",
        min=0.0,
        max=_max_thread_clearance,
        step=0.05,
        when={"nut.fastener_type": "printed_thread"},
    )


@dataclass
class TSlotNutParams:
    """Parameters for a T-slot nut."""

    profile: TSlotProfileParams = group(TSlotProfileParams, preset="15_series", compatible=_profile_compatible)
    nut: TSlotNutCoreParams = group(TSlotNutCoreParams)
    fit: TSlotNutFitParams = group(TSlotNutFitParams)


@dataclass(frozen=True)
class _Layout:
    screw: MachineScrewParams
    body_h: float
    neck_h: float
    total_h: float
    neck_w: float
    length: float
    hole_xs: list[float]
    pocket_af: float
    pocket_h: float
    nut_af: float
    nut_h: float
    bolt_clear: float
    insert: HeatSetInsertParams | None = None
    insert_z: float = 0.0


def _layout(params: TSlotNutParams) -> _Layout:
    profile = params.profile
    nut = params.nut
    fit = params.fit
    g = compute_slot_geometry(profile)
    screw = _resolve_screw(params)
    insert_spec = None
    insert_z = 0.0

    body_h, neck_h = _heights(params)
    total_h = body_h + neck_h
    neck_w = _neck_width(params)
    bolt_clear = screw.clearance_diameter if screw.clearance_diameter is not None else screw.major_diameter + 0.4

    if nut.fastener_type == "hex_nut":
        std_af, std_h = resolve_hex_nut(screw)
        nut_af = fit.nut_width_override if fit.nut_width_override is not None else std_af
        nut_h = fit.nut_thickness_override if fit.nut_thickness_override is not None else std_h
        pocket_af = nut_af + fit.nut_clearance
        pocket_h = min(nut_h + fit.nut_clearance, max(1.0, total_h - 1.0))
        feat_len = pocket_af / (math.sqrt(3.0) / 2.0)  # hex across corners
    elif nut.fastener_type == "square_nut":
        std_af, std_h = resolve_square_nut(screw)
        nut_af = fit.nut_width_override if fit.nut_width_override is not None else std_af
        nut_h = fit.nut_thickness_override if fit.nut_thickness_override is not None else std_h
        pocket_af = nut_af + fit.nut_clearance
        pocket_h = min(nut_h + fit.nut_clearance, max(1.0, total_h - 1.0))
        feat_len = pocket_af
    elif nut.fastener_type == "heat_set_insert":
        insert_spec = _resolve_insert(params)
        insert_z = _insert_seat(insert_spec, params) or 0.0
        nut_af = insert_spec.hole_diameter
        nut_h = 0.0
        pocket_af = nut_af
        pocket_h = 0.0
        feat_len = nut_af
    else:  # printed_thread
        eff_d = screw.major_diameter + fit.thread_clearance
        nut_af = eff_d
        nut_h = 0.0
        pocket_af = eff_d
        pocket_h = 0.0
        feat_len = eff_d

    if nut.insertion == "drop_in":
        span = max(neck_w + 1.5, g.inner_w - 2.0 * fit.cavity_clearance)
        return _Layout(
            screw=screw,
            body_h=body_h,
            neck_h=neck_h,
            total_h=total_h,
            neck_w=neck_w,
            length=span,
            hole_xs=[0.0],
            pocket_af=pocket_af,
            pocket_h=pocket_h,
            nut_af=nut_af,
            nut_h=nut_h,
            bolt_clear=bolt_clear,
            insert=insert_spec,
            insert_z=insert_z,
        )

    spacing = nut.hole_spacing if nut.hole_spacing is not None else profile.profile_width
    hole_xs = slot_center_offsets(nut.hole_count, spacing)
    end_margin = max(feat_len / 2.0 + 3.5, profile.profile_width * 0.28)
    auto_len = (hole_xs[-1] - hole_xs[0]) + 2.0 * end_margin
    eff_len = max(auto_len, nut.length) if nut.length is not None else auto_len

    return _Layout(
        screw=screw,
        body_h=body_h,
        neck_h=neck_h,
        total_h=total_h,
        neck_w=neck_w,
        length=eff_len,
        hole_xs=hole_xs,
        pocket_af=pocket_af,
        pocket_h=pocket_h,
        nut_af=nut_af,
        nut_h=nut_h,
        bolt_clear=bolt_clear,
        insert=insert_spec,
        insert_z=insert_z,
    )


def _sample_cavity_depths(profile: TSlotProfileParams, *, d_top: float, d_bot: float) -> list[float]:
    """Return sorted depths from outer face spanning [d_top, d_bot] across cavity transitions."""
    g = compute_slot_geometry(profile)
    d_back = g.half - g.x_lip_back
    d_web = g.half - g.x_web_end
    t_floor = g.r_floor * math.tan(g.turn_floor / 2.0) if g.r_floor > 0.15 else 0.0
    d_tan_floor = g.depth - t_floor * math.sin(g.turn_floor)

    cand: list[float] = []
    if g.r_cav > 0.15:
        cand.extend([d_back + 0.4 * g.r_cav, d_back + g.r_cav])
    if g.has_side_wall:
        if g.r_web > 0.15:
            alpha = math.atan2(g.diag_dy, g.diag_dx)
            t_web = g.r_web * math.tan(alpha / 2.0)
            cand.extend([d_web - t_web, d_web, d_web + t_web * math.cos(alpha)])
        else:
            cand.append(d_web)
    if g.r_floor > 0.15:
        cand.append(d_tan_floor)
        arc_span = d_bot - d_tan_floor
        if arc_span > 0.6:
            steps = max(2, min(4, math.ceil(arc_span / 0.8)))
            for i in range(1, steps):
                cand.append(d_tan_floor + arc_span * (i / steps))

    cand.sort()
    depths = [d_top]
    for d in cand:
        if depths[-1] + 0.25 < d < d_bot - 0.25:
            depths.append(d)
    depths.append(d_bot)
    return depths


def _build_slide_in_body(params: TSlotNutParams, lay: _Layout) -> Part:
    """Build the full-cavity slide-in T-nut blank lying floor-side down on Z=0."""
    profile = params.profile
    fit = params.fit
    g = compute_slot_geometry(profile)

    d_bot = g.depth - fit.floor_clearance
    d_top = d_bot - lay.body_h
    depths = _sample_cavity_depths(profile, d_top=d_top, d_bot=d_bot)

    def _section_sketch(x_pos: float, *, inset: float = 0.0) -> BuildSketch:
        pts_r: list[tuple[float, float]] = []
        for d in reversed(depths):
            z = d_bot - d
            # Follow the slot: its floor is narrower than the neck on several profiles.
            hw = (cavity_width_at_depth(profile, d, geom=g) - 2.0 * fit.cavity_clearance) / 2.0
            hw = max(0.2, hw - inset)
            pts_r.append((hw, z))
        if lay.neck_h > 0.15:
            neck_hw = max(0.8, lay.neck_w / 2.0 - inset)
            pts_r.append((neck_hw, lay.body_h))
            pts_r.append((neck_hw, max(lay.body_h + 0.1, lay.total_h - inset)))
        else:
            # Lower the top edge on beveled ends when there is no centering neck.
            hw_top, z_top = pts_r[-1]
            pts_r[-1] = (hw_top, max(0.4, z_top - inset))
        pts_l = [(-y, z) for y, z in reversed(pts_r)]
        with BuildSketch(Plane.YZ.offset(x_pos), mode=Mode.PRIVATE) as sk:
            Polygon(*(pts_r + pts_l), align=Align.NONE)
        return sk

    lead = min(0.7, lay.body_h * 0.25, lay.neck_w * 0.2, lay.length * 0.08)
    half_straight = lay.length / 2.0 - lead

    with BuildPart() as body:
        sk_mid = _section_sketch(0.0)
        extrude(sk_mid.sketch, amount=half_straight, both=True)

        # Clean ruled lead-in bevels at both ±X ends (immune to small-chord chamfer failures).
        if lead > 0.1:
            for sign in (-1.0, 1.0):
                sk_in = _section_sketch(sign * half_straight)
                sk_out = _section_sketch(sign * (lay.length / 2.0), inset=lead)
                loft([sk_in.sketch, sk_out.sketch], ruled=True)

        # Subtle anti-slide friction nibs on the neck flanks (placed clear of center bolt holes).
        if fit.anti_slide_ribs and lay.neck_h >= 0.8:
            rib_h = min(0.22, fit.neck_clearance * 1.1)
            rib_len = min(2.0, lay.length * 0.14)
            rib_z0 = lay.body_h + 0.15
            rib_z_h = max(0.4, lay.neck_h - 0.35)
            x_end = lay.length / 2.0 - lead - rib_len / 2.0 - 0.6
            rib_xs = (
                [0.0] if len(lay.hole_xs) % 2 == 0 else ([-x_end, x_end] if x_end > lay.bolt_clear / 2.0 + 1.0 else [])
            )
            for rx in rib_xs:
                for sign in (-1.0, 1.0):
                    y_in = sign * (lay.neck_w / 2.0 - 0.15)
                    y_peak = sign * (lay.neck_w / 2.0 + rib_h)
                    with BuildSketch(Plane.XY.offset(rib_z0)):
                        Polygon((rx - rib_len / 2.0, y_in), (rx + rib_len / 2.0, y_in), (rx, y_peak), align=Align.NONE)
                    extrude(amount=rib_z_h)

    return body.part


def _draw_drop_in_section(plane: Plane, *, width_x: float, cavity_w: float, sweep_clear: float) -> BuildSketch:
    """Draw one horizontal slice of a clockwise drop-in hammer-head T-nut in Plane.XY."""
    half_x = width_x / 2.0
    r_sweep = max(half_x + 0.05, cavity_w / 2.0 - sweep_clear)
    v_stop = max(r_sweep, cavity_w / 2.0 - max(0.05, sweep_clear * 0.5))
    step = v_stop - r_sweep
    ramp = min(max(step, 0.0), half_x * 0.5)

    with BuildSketch(plane) as sk:
        Circle(r_sweep)
        Rectangle(width_x, 2.0 * r_sweep, mode=Mode.INTERSECT)
        # Square rotation-stop corners on the locking diagonal (clockwise to lock viewed from +Z).
        for end in (1.0, -1.0):
            u = -end
            if step > 0.01:
                pts = [
                    (0.0, 0.0),
                    (0.0, end * r_sweep),
                    (u * ramp, end * (r_sweep + ramp)),
                    (u * half_x, end * v_stop),
                    (u * half_x, 0.0),
                ]
            else:
                pts = [(0.0, 0.0), (0.0, end * v_stop), (u * half_x, end * v_stop), (u * half_x, 0.0)]
            Polygon(*pts, align=Align.NONE)
    return sk


def _build_drop_in_body(params: TSlotNutParams, lay: _Layout) -> Part:
    """Build a drop-in quarter-turn hammer-head T-nut blank lying floor-side down on Z=0."""
    profile = params.profile
    fit = params.fit
    g = compute_slot_geometry(profile)

    d_bot = g.depth - fit.floor_clearance
    d_top = d_bot - lay.body_h
    depths = _sample_cavity_depths(profile, d_top=d_top, d_bot=d_bot)
    # Order from Z=0 (d_bot) upward to Z=body_h (d_top).
    z_depths = [(d_bot - d, d) for d in reversed(depths)]

    with BuildPart() as body:
        for (z0, d0), (z1, d1) in itertools.pairwise(z_depths):
            cav0 = cavity_width_at_depth(profile, d0, geom=g)
            cav1 = cavity_width_at_depth(profile, d1, geom=g)
            w0 = min(lay.neck_w, max(0.4, cav0 - 2.0 * fit.cavity_clearance - _DROP_IN_EXTRA_CLEARANCE))
            w1 = min(lay.neck_w, max(0.4, cav1 - 2.0 * fit.cavity_clearance - _DROP_IN_EXTRA_CLEARANCE))
            sk0 = _draw_drop_in_section(
                Plane.XY.offset(z0), width_x=w0, cavity_w=cav0, sweep_clear=fit.cavity_clearance
            )
            sk1 = _draw_drop_in_section(
                Plane.XY.offset(z1), width_x=w1, cavity_w=cav1, sweep_clear=fit.cavity_clearance
            )
            loft([sk0.sketch, sk1.sketch], ruled=True)

        # Round centering boss rising into the slot mouth so the nut turns smoothly around Z.
        if lay.neck_h > 0.15:
            with Locations((0, 0, lay.body_h - 0.3)):
                Cylinder(
                    radius=lay.neck_w / 2.0, height=lay.neck_h + 0.3, align=(Align.CENTER, Align.CENTER, Align.MIN)
                )

    return body.part


def _hex_rotation(params: TSlotNutParams) -> float:
    """Turn the hex so its flats, not its corners, face the body's narrow sides."""
    return 30.0 if params.nut.insertion == "drop_in" else 0.0


def create_tslot_nut(params: TSlotNutParams) -> Part:
    """Build a slide-in or drop-in T-slot nut lying floor-side down on Z=0."""
    problem = _refusal(params)
    if problem is not None:
        raise ValueError(problem)
    lay = _layout(params)
    nut = params.nut
    fit = params.fit

    blank = _build_drop_in_body(params, lay) if nut.insertion == "drop_in" else _build_slide_in_body(params, lay)

    with BuildPart() as part_builder:
        insert(blank)

        for hx in lay.hole_xs:
            if nut.fastener_type in ("hex_nut", "square_nut"):
                # Bottom-entry captive nut pocket (Z=0..pocket_h) with 1-layer bridge step so the
                # bolt clearance hole above prints support-free.
                with BuildSketch(Plane.XY.offset(-0.2)):
                    with Locations((hx, 0.0)):
                        if nut.fastener_type == "hex_nut":
                            r_circum = lay.pocket_af / math.sqrt(3.0)
                            RegularPolygon(radius=r_circum, side_count=6, rotation=_hex_rotation(params))
                        else:
                            Rectangle(lay.pocket_af, lay.pocket_af)
                extrude(amount=lay.pocket_h + 0.2, mode=Mode.SUBTRACT)

                # Sacrificial / stepped bridge ceiling above the pocket.
                bridge_h = 0.25 if lay.total_h - lay.pocket_h >= 1.25 else 0.0
                if bridge_h > 0.0:
                    with Locations((hx, 0.0, lay.pocket_h)):
                        Box(
                            lay.pocket_af,
                            lay.bolt_clear,
                            bridge_h,
                            align=(Align.CENTER, Align.CENTER, Align.MIN),
                            mode=Mode.SUBTRACT,
                        )

                with Locations((hx, 0.0, lay.pocket_h + bridge_h - 0.05)):
                    Cylinder(
                        radius=lay.bolt_clear / 2.0,
                        height=lay.total_h - lay.pocket_h + 0.6,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                        mode=Mode.SUBTRACT,
                    )

            elif nut.fastener_type == "heat_set_insert":
                hole_r = lay.insert.hole_diameter / 2.0
                hole_top = lay.insert_z + lay.insert.length
                # The insert goes in from the floor face until it stops at the top of the hole, so the
                # bolt pulls it against solid plastic.
                with Locations((hx, 0.0, -0.3)):
                    Cylinder(
                        radius=hole_r,
                        height=hole_top + 0.3,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                        mode=Mode.SUBTRACT,
                    )
                # Lead-in chamfer at Z=0 for straight insert alignment.
                with Locations((hx, 0.0, -0.1)):
                    Cone(
                        bottom_radius=hole_r + 0.55,
                        top_radius=hole_r,
                        height=0.65,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                        mode=Mode.SUBTRACT,
                    )
                # Through bolt clearance bore in the plastic over the insert.
                with Locations((hx, 0.0, hole_top - 0.1)):
                    Cylinder(
                        radius=lay.bolt_clear / 2.0,
                        height=lay.total_h - hole_top + 0.7,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                        mode=Mode.SUBTRACT,
                    )

            else:  # printed_thread
                pitch = (
                    lay.screw.pitch
                    if lay.screw.pitch is not None
                    else max(0.5, round(lay.screw.major_diameter * 0.16, 2))
                )
                bore_cutter, thread_ridge = create_internal_thread_features(
                    major_diameter=lay.screw.major_diameter,
                    pitch=pitch,
                    z_bottom=0.0,
                    z_top=lay.total_h,
                    clearance=fit.thread_clearance,
                )
                with Locations((hx, 0.0, 0.0)):
                    insert(bore_cutter, mode=Mode.SUBTRACT)
                    insert(thread_ridge, mode=Mode.ADD)

        if nut.fastener_type == "printed_thread":
            insert(blank, mode=Mode.INTERSECT)  # the ridge would stick out where the body is narrow
    out = part_builder.part
    out.label = "T-Slot Nut"
    return out


def preview_tslot_nut(params: TSlotNutParams) -> Compound | Part:
    """Context T-slot extrusion bar, plus the captive metal nut or heat-set insert in its pocket."""
    profile = params.profile
    lay = _layout(params)
    g = compute_slot_geometry(profile)

    # Nut bottom sits at Z=0 (depth = g.depth - floor_clearance), extrusion outer face at Z = g.depth - floor_clearance.
    z_ext_center = (g.depth - params.fit.floor_clearance) - g.half
    bar_len = max(55.0, lay.length + 24.0)
    # Extrusion runs along X with one T-slot facing +Z (wait: reference_extrusion has slots on ±X, ±Y;
    # Rot(0, 90, 0) puts bar axis along X and keeps ±Y and ±Z slots aligned!).
    ref_bar = Pos(0, 0, z_ext_center) * Rot(0, 90, 0) * reference_extrusion(profile, bar_len)
    ref_bar.label = "Reference Extrusion"

    if params.nut.fastener_type == "printed_thread":
        return ref_bar
    shapes: list[Part | Solid] = [ref_bar]
    if params.nut.fastener_type == "heat_set_insert":
        for hx in lay.hole_xs:
            shapes.append(Pos(hx, 0, lay.insert_z) * reference_insert(lay.insert))
        return Compound(children=shapes)

    for idx, hx in enumerate(lay.hole_xs):
        with BuildPart() as ref_nut_b:
            with BuildSketch(Plane.XY.offset(0.1)):
                if params.nut.fastener_type == "hex_nut":
                    RegularPolygon(radius=lay.nut_af / math.sqrt(3.0), side_count=6, rotation=_hex_rotation(params))
                else:
                    Rectangle(lay.nut_af, lay.nut_af)
            extrude(amount=min(lay.nut_h, lay.pocket_h - 0.1))
            with Locations((0, 0, -0.2)):
                Cylinder(
                    radius=lay.screw.major_diameter / 2.0,
                    height=lay.nut_h + 0.5,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
        ref_nut = Pos(hx, 0, 0) * ref_nut_b.part
        ref_nut.label = f"Reference Nut {idx + 1}" if len(lay.hole_xs) > 1 else "Reference Nut"
        ref_nut.color = Color(0.55, 0.58, 0.64)  # solid gray because it sits in a pocket
        shapes.append(ref_nut)

    return Compound(children=shapes)


def export_filename(params: TSlotNutParams) -> str:
    nut = params.nut
    holes = f"_{nut.hole_count}h" if nut.insertion == "slide_in" and nut.hole_count > 1 else ""
    return f"tslot_nut_{params.profile.profile_width:g}mm_{nut.insertion}_{nut.fastener_type}{holes}"


if __name__ == "__main__":
    from slidercad import main

    main()
