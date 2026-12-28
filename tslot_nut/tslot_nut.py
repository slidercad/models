"""Slide-in or drop-in T-slot nut for a captive jam, hex or square nut, a heat-set insert, or a printed thread."""

from __future__ import annotations

import itertools
import math
from bisect import bisect_left
from collections.abc import Callable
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
from components.tslot_quarter_turn_lug.tslot_quarter_turn_lug import _ceil_step
from helpers.fasteners import (
    BOLT_TO_SCREW_PRESET,
    NutKind,
    create_internal_thread_features,
    listed_nuts,
    reference_insert,
    ruthex_inserts,
    takes_screw,
)
from helpers.tslot import (
    _floor_step,
    cavity_width_at_depth,
    compute_slot_geometry,
    height_to_clear,
    slot_center_offsets,
)
from specs.heat_set_insert import HeatSetInsertParams
from specs.machine_screw import MachineScrewParams
from specs.nut import NutParams
from specs.tslot_profile import TSlotProfileParams

MODEL_NAME: str = "T-Slot Nut"

# Plastic beside the nut pocket, insert hole or thread where the body is at its full width, in mm.
_DROP_IN_FIT_WALL = 1.15  # a bolt size is offered for drop-in from here up
_DROP_IN_MIN_WALL = 0.9  # fit settings may thin a drop-in wall down to here
_SLIDE_IN_FIT_WALL = 0.9
_SLIDE_IN_MIN_WALL = 0.45  # one printed line
# An insert sits where the sloped walls leave this beside its knurls, as it is pressed in hot. A captive nut only has
# to clear the extrusion: its pocket may open through the slope, and the body holds it by the flats further up.
_BESIDE_INSERT = 0.6
_ROOF = 1.0  # over a captive nut or insert, towards the lips
_SLIDE_IN_NUT_ROOF = 0.8  # less will do where a wide nut clamps it flat against both lips
_MIN_NECK_WALL = 0.8  # two printed lines; the neck is left open beside a bolt that leaves less
_DROP_IN_EXTRA_CLEARANCE = 0.15  # a drop-in body is this much narrower than the cavity, so it can turn

_MIN_NECK_WIDTH = 2.0
_MIN_BODY_HEIGHT = 1.8
_MIN_RIB_NECK = 0.8  # a lower neck has no room for the anti-slide ribs

_MAX_HOLES = 8
_MAX_LENGTH = 320.0  # fits a 350 mm bed
_MAX_HOLE_SPACING = 150.0
_BETWEEN_HOLES = 2.4  # plastic between neighbouring pockets, insert holes or threads

# Sizes Auto steps down through when the profile's bolt does not fit. Inch profiles try 1/4" too.
_SMALLER_BOLTS = ("m8", "1_4in", "m6", "m5", "m4", "m3", "m2_5")

_NUT_STYLES: dict[str, NutKind] = {"jam_nut": "jam", "hex_nut": "hex", "square_nut": "square"}
_STYLE_NAMES = {
    "jam_nut": "jam nut",
    "hex_nut": "hex nut",
    "square_nut": "square nut",
    "heat_set_insert": "heat-set insert",
    "printed_thread": "printed thread",
}

# The nut or insert the printed T-nut holds; a printed thread has none.
_Hardware = NutParams | HeatSetInsertParams


@cache
def _screw_preset(key: str) -> MachineScrewParams:
    # Auto is worked out on every slider move, for every profile and screw.
    return load_preset(MachineScrewParams, key)


def _smallest_bolt(p: TSlotNutParams) -> float:
    """The smallest thread Auto steps down to."""
    return 2.5 if p.nut.fastener_type in _NUT_STYLES else 3.0


def _auto_bolt_preset(p: TSlotNutParams) -> str:
    """The profile's bolt, or the largest one below it whose nut, insert or thread fits."""
    default = BOLT_TO_SCREW_PRESET.get(p.profile.default_bolt, "5_16in")
    if p.nut.fastener_type == "printed_thread" and p.nut.insertion != "drop_in":
        return default
    # Default fit and hardware, so tuning a clearance or picking a nut never swaps the bolt.
    nominal = replace(p, fit=TSlotNutFitParams(), nut=replace(p.nut, insert=None, captive_nut=None))
    largest = _screw_preset(default).major_diameter
    smallest = _smallest_bolt(p)
    inch = p.profile.default_bolt in ("5/16", "1/4")
    for key in (default, *_SMALLER_BOLTS):
        if key == "1_4in" and not inch:
            continue
        screw = _screw_preset(key)
        if smallest <= screw.major_diameter <= largest and _screw_problem(screw, nominal) is None:
            return key
    return default


def _resolve_screw(p: TSlotNutParams) -> MachineScrewParams:
    return p.nut.screw or _screw_preset(_auto_bolt_preset(p))


def _listed(p: TSlotNutParams) -> dict[str, _Hardware]:
    """The library's nuts or inserts of the chosen thread style, which Auto picks from."""
    if p.nut.fastener_type == "heat_set_insert":
        return ruthex_inserts()
    return listed_nuts(_NUT_STYLES[p.nut.fastener_type])


def _picked(p: TSlotNutParams) -> _Hardware | None:
    return p.nut.insert if p.nut.fastener_type == "heat_set_insert" else p.nut.captive_nut


def _listed_name(p: TSlotNutParams) -> str:
    """What the library lists for the chosen thread style, for messages."""
    return "Ruthex insert" if p.nut.fastener_type == "heat_set_insert" else _STYLE_NAMES[p.nut.fastener_type]


def _auto_key(screw: MachineScrewParams, p: TSlotNutParams, listed: dict[str, _Hardware]) -> str:
    """The deepest listed nut or insert with the bolt's thread that fits the slot."""
    keys = [key for key, hardware in listed.items() if takes_screw(hardware, screw)]
    keys.sort(key=lambda key: -_room(listed[key], p).depth)
    for key in keys:
        if _hardware_problem(listed[key], screw, p, wall=_min_wall(p)) is None:
            return key
    # Nothing fits, so the model refuses: show the smallest of the thread, or of the nearest one.
    return min(
        keys or listed, key=lambda k: (abs(listed[k].thread_diameter - screw.major_diameter), _room(listed[k], p).depth)
    )


def _bolt_hole(screw: MachineScrewParams) -> float:
    return screw.clearance_diameter or screw.major_diameter + 0.4


def _auto_nut_preset(p: TSlotNutParams) -> str:
    # The field is hidden for other thread styles, but still needs a key of its spec.
    return _auto_key(_resolve_screw(p), p, listed_nuts(_NUT_STYLES.get(p.nut.fastener_type, "jam")))


def _auto_insert_preset(p: TSlotNutParams) -> str:
    return _auto_key(_resolve_screw(p), p, ruthex_inserts())


def _resolve_hardware(p: TSlotNutParams) -> _Hardware | None:
    if p.nut.fastener_type == "printed_thread":
        return None
    listed = _listed(p)
    return _picked(p) or listed[_auto_key(_resolve_screw(p), p, listed)]


def _neck_width(p: TSlotNutParams) -> float:
    return max(_MIN_NECK_WIDTH, compute_slot_geometry(p.profile).slot_open - 2.0 * p.fit.neck_clearance)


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
    body_h = max(_MIN_BODY_HEIGHT, compute_slot_geometry(p.profile).depth - lip - p.fit.floor_clearance)
    if p.nut.neck_height is None:
        return body_h, max(0.0, lip - 0.5)
    return body_h, min(max(0.0, p.nut.neck_height), max(0.0, lip - 0.1))


@dataclass(frozen=True)
class _Room:
    """The space a nut or insert takes in the printed T-nut."""

    hole: float  # across the printed pocket's flats, or the hole's diameter
    widest: float  # between the narrow sides: an insert's knurls, or the pocket
    across: float  # across the slot, where a drop-in nut turns a pocket's corners
    depth: float  # from where it sits up to the end of the hole
    beside: float  # plastic it needs on each side where the sloped walls are closest
    roof: float  # plastic it needs over it
    neck_wall: float  # wall the neck must leave around the hole for it to reach in there


def _room(hardware: _Hardware, p: TSlotNutParams) -> _Room:
    if isinstance(hardware, HeatSetInsertParams):
        knurls = hardware.outer_diameter
        return _Room(hardware.hole_diameter, knurls, knurls, hardware.length, _BESIDE_INSERT, _ROOF, hardware.min_wall)
    drop_in = p.nut.insertion == "drop_in"
    hole = hardware.width + p.fit.nut_clearance
    corners = hole * (math.sqrt(2.0) if hardware.shape == "square" else 2.0 / math.sqrt(3.0))
    return _Room(
        hole=hole,
        widest=hole,
        across=corners if drop_in else hole,
        depth=hardware.height + p.fit.nut_clearance,
        beside=0.0,
        roof=_ROOF if drop_in else _SLIDE_IN_NUT_ROOF,
        # A drop-in nut pulls on the lips beside the neck, so the neck does not add to its roof.
        neck_wall=math.inf if drop_in else _SLIDE_IN_FIT_WALL,
    )


def _seat(room: _Room, p: TSlotNutParams) -> float | None:
    """How far above the floor face a nut or insert sits, as low as it stays clear of the sloped walls.

    The hole is open below it. None where the body is nowhere wide enough.
    """
    fit = p.fit
    g = compute_slot_geometry(p.profile)
    extra = _DROP_IN_EXTRA_CLEARANCE if p.nut.insertion == "drop_in" else 0.0
    width = max(room.across, room.widest + extra) + 2.0 * room.beside
    seat = height_to_clear(p.profile, width, floor_clearance=fit.floor_clearance, cavity_clearance=fit.cavity_clearance)
    if seat is None:
        return None
    # The walls round in again just behind the lips.
    top_depth = g.depth - fit.floor_clearance - min(seat + room.depth, _heights(p)[0])
    if cavity_width_at_depth(p.profile, top_depth, geom=g) - 2.0 * fit.cavity_clearance < width - 1e-6:
        return None
    return seat


def _ceiling(room: _Room, p: TSlotNutParams) -> float:
    """The height above the floor face that the hole and the plastic over it may reach."""
    body_h, neck_h = _heights(p)
    needed = max(room.widest + 2.0 * room.beside, room.hole + 2.0 * room.neck_wall)
    return body_h + neck_h if _neck_width(p) >= needed - 1e-6 else body_h


def _hardware_problem(hardware: _Hardware, screw: MachineScrewParams, p: TSlotNutParams, *, wall: float) -> str | None:
    """Why the nut or insert cannot sit whole in the T-nut with ``wall`` beside its hole, or None."""
    if not takes_screw(hardware, screw):
        return f"For a {hardware.thread_diameter:g} mm thread, not {screw.major_diameter:g} mm"
    if isinstance(hardware, NutParams):
        shape = "square" if p.nut.fastener_type == "square_nut" else "hex"
        if hardware.shape != shape:
            return f"A {hardware.shape} nut, not {shape}"
    room = _room(hardware, p)
    too_wide = "Too wide to drop through this slot" if p.nut.insertion == "drop_in" else "Too wide for this slot"
    if _body_width(p) < max(room.hole + 2.0 * wall, room.widest + 2.0 * room.beside) - 1e-6:
        return too_wide
    seat = _seat(room, p)
    if seat is None:
        return too_wide
    if seat + room.depth + room.roof > _ceiling(room, p) + 1e-4:
        return "Too deep for this slot"
    return None


def _insert_compatible(brass: HeatSetInsertParams, p: TSlotNutParams) -> str | None:
    if p.nut.fastener_type != "heat_set_insert":
        return None
    return _hardware_problem(brass, _resolve_screw(p), p, wall=_min_wall(p))


def _nut_compatible(nut: NutParams, p: TSlotNutParams) -> str | None:
    if p.nut.fastener_type not in _NUT_STYLES:
        return None
    return _hardware_problem(nut, _resolve_screw(p), p, wall=_min_wall(p))


def _screw_problem(screw: MachineScrewParams, p: TSlotNutParams) -> str | None:
    """Why this bolt cannot be used: no thread, or neither a picked nor a listed nut or insert fits."""
    profile = p.profile
    ftype = p.nut.fastener_type
    if screw.major_diameter > profile.slot_opening:
        return f"Bolt exceeds {profile.slot_opening:g} mm slot opening"
    if ftype == "printed_thread":
        if screw.pitch is None:
            return "No thread pitch listed"
        if screw.major_diameter < 3.0:
            return "Too small for printed threads"
        if (_body_width(p) - screw.major_diameter - p.fit.thread_clearance) / 2.0 < _fit_wall(p) - 1e-6:
            if p.nut.insertion == "drop_in":
                return f"Too wide to drop through the {profile.slot_opening:g} mm slot; use Slide-In or a smaller bolt"
            return f"Too wide for {profile.slot_inner_width - 2.0 * p.fit.cavity_clearance:.1f} mm slot cavity"
        return None

    candidates = [hardware for hardware in (*_listed(p).values(), _picked(p)) if hardware is not None]
    candidates = [hardware for hardware in candidates if takes_screw(hardware, screw)]
    if not candidates:
        return f"No {_listed_name(p)} listed for this bolt"
    candidates.sort(key=lambda hardware: _room(hardware, p).depth)
    problems = [_hardware_problem(hardware, screw, p, wall=_fit_wall(p)) for hardware in candidates]
    if None in problems:
        return None
    what = "Insert" if ftype == "heat_set_insert" else "Nut"
    return f"{what} {problems[0][0].lower()}{problems[0][1:]}"


def _advice(problem: str, fixes: list[str]) -> str:
    text = ", or ".join(fixes)
    return f"{problem} {text[0].upper()}{text[1:]}."


def _thread_refusal(p: TSlotNutParams) -> str | None:
    screw = _resolve_screw(p)
    if (_body_width(p) - screw.major_diameter - p.fit.thread_clearance) / 2.0 >= _min_wall(p) - 1e-6:
        return None
    what = f"The {screw.major_diameter:g} mm printed thread"
    fixes = ["set Bolt Size to Auto or a smaller bolt"] if p.nut.screw is not None else []
    if p.nut.insertion == "drop_in":
        problem = f"{what} is too wide to drop through the {p.profile.slot_opening:g} mm slot."
        fixes.append("use Slide-In")
    else:
        problem = f"{what} leaves no side walls in the {p.profile.slot_inner_width:g} mm slot cavity."
    return _advice(problem, [*fixes, "change Thread Style"])


def _refusal(p: TSlotNutParams) -> str | None:
    """Why these values cannot make a sound nut, and what to change."""
    if p.nut.fastener_type == "printed_thread":
        return _thread_refusal(p)
    screw = _resolve_screw(p)
    hardware = _resolve_hardware(p)
    problem = _hardware_problem(hardware, screw, p, wall=_min_wall(p))
    if problem is None:
        return None

    insert_style = p.nut.fastener_type == "heat_set_insert"
    name = "heat-set insert" if insert_style else "nut"
    field = "Heat-Set Insert" if insert_style else "Nut"
    listed = _listed_name(p)
    picked = _picked(p) is not None
    wrong_thread = not takes_screw(hardware, screw)
    fixes = []
    if picked and wrong_thread:
        text = (
            f"The picked {name} is for a {hardware.thread_diameter:g} mm thread, "
            f"not the {screw.major_diameter:g} mm bolt."
        )
        fixes.append(f"set {field} to Auto")
    elif picked:
        text = f"The picked {name} cannot be used here: {problem[0].lower()}{problem[1:]}."
        fixes.append(f"set {field} to Auto or another one")
    elif not any(takes_screw(other, screw) for other in _listed(p).values()):
        text = f"No {listed} listed for this bolt."
        fixes.append(f"pick your own in {field}")
    elif p.nut.screw is not None:
        text = f"No {listed} for a {screw.major_diameter:g} mm bolt fits whole in this slot."
    else:
        text = f"No {listed} for a bolt of {_smallest_bolt(p):g} mm or more fits whole in this slot."
    if p.nut.screw is not None:
        fixes.append("pick the bolt it takes" if picked and wrong_thread else "set Bolt Size to Auto or a smaller bolt")
    if p.nut.insertion == "drop_in" and not (picked and wrong_thread):
        fixes.append("use Slide-In")
    return _advice(text, [*fixes, "change Thread Style"])


def _profile_compatible(profile: TSlotProfileParams, p: TSlotNutParams) -> str | None:
    if _refusal(replace(p, profile=profile)) is None:
        return None
    return f"Too small for this {_STYLE_NAMES[p.nut.fastener_type]} and insertion style"


def _furthest(
    p: TSlotNutParams, values: list[float], change: Callable[[TSlotNutParams, float], TSlotNutParams]
) -> float:
    """The furthest of ``values``, ordered from easy to tight, that still builds.

    The last one if even the first does not, as then this setting is not what stops it.
    """
    p = replace(p, nut=replace(p.nut, screw=_resolve_screw(p)))  # a limit is for the bolt now shown
    first_refused = bisect_left(values, True, key=lambda value: _refusal(change(p, value)) is not None)
    return values[first_refused - 1] if first_refused else values[-1]


def _fit_limit(
    name: str, lowest: float, highest: float, *, useful: Callable[[TSlotNutParams], float] | None = None
) -> Callable[[TSlotNutParams], float]:
    """The ``max`` of a fit setting: as far as the model still builds, in steps of 0.05 mm.

    ``useful`` is where the setting stops changing the part, if it does.
    """
    values = [step / 20.0 for step in range(round(lowest * 20), round(highest * 20) + 1)]

    def limit(p: TSlotNutParams) -> float:
        furthest = _furthest(p, values, lambda p, value: replace(p, fit=replace(p.fit, **{name: value})))
        return furthest if useful is None else max(lowest, min(furthest, _floor_step(useful(p), 0.05)))

    return limit


def _useful_neck_clearance(p: TSlotNutParams) -> float:
    return (compute_slot_geometry(p.profile).slot_open - _MIN_NECK_WIDTH) / 2.0


def _useful_floor_clearance(p: TSlotNutParams) -> float:
    return compute_slot_geometry(p.profile).depth - p.profile.effective_lip_depth - _MIN_BODY_HEIGHT


def _max_neck_height(p: TSlotNutParams) -> float:
    return _floor_step(max(0.0, p.profile.effective_lip_depth - 0.1), 0.1)


def _min_neck_height(p: TSlotNutParams) -> float:
    """The lowest neck that still covers a nut or insert reaching into it."""
    values = [step / 10.0 for step in range(round(_max_neck_height(p) * 10), -1, -1)]
    return _furthest(p, values, lambda p, value: replace(p, nut=replace(p.nut, neck_height=value)))


def _hole_spacing_when(p: TSlotNutParams) -> bool:
    return p.nut.insertion == "slide_in" and p.nut.hole_count > 1


def _neck_clearance_when(p: TSlotNutParams) -> bool:
    return p.nut.insertion == "drop_in" or _heights(p)[1] > 0.0


def _ribs_when(p: TSlotNutParams) -> bool:
    return p.nut.insertion == "slide_in" and _heights(p)[1] >= _MIN_RIB_NECK


@dataclass(frozen=True)
class _Bar:
    """How the holes sit along a slide-in nut, and what its sliders may be set to."""

    max_holes: int
    min_spacing: float
    max_spacing: float
    hole_xs: list[float]
    min_length: float


def _bar(p: TSlotNutParams) -> _Bar:
    screw = _resolve_screw(p)
    hardware = _resolve_hardware(p)
    if hardware is None:
        widest_x = screw.major_diameter + p.fit.thread_clearance
    else:
        pocket = _room(hardware, p).hole
        if p.nut.fastener_type in ("jam_nut", "hex_nut"):
            pocket *= 2.0 / math.sqrt(3.0)  # hex across corners
        widest_x = max(pocket, _bolt_hole(screw))
    end_margins = 2.0 * max(widest_x / 2.0 + 3.5, p.profile.profile_width * 0.28)
    room = _MAX_LENGTH - end_margins

    min_spacing = max(8.0, _ceil_step(widest_x + _BETWEEN_HOLES, 0.5))
    auto_spacing = max(p.profile.profile_width, min_spacing)
    # A spacing of your own can shrink to fit any number of holes; Auto keeps the extrusion's.
    max_holes = _MAX_HOLES if p.nut.hole_spacing is not None else min(_MAX_HOLES, int(room / auto_spacing) + 1)
    holes = min(p.nut.hole_count, max_holes)
    max_spacing = min(_MAX_HOLE_SPACING, _floor_step(room / max(1, holes - 1), 0.5))
    if p.nut.hole_spacing is None:
        spacing = auto_spacing
    else:
        spacing = min(max(p.nut.hole_spacing, min_spacing), max_spacing)
    hole_xs = slot_center_offsets(holes, spacing)
    return _Bar(max_holes, min_spacing, max_spacing, hole_xs, hole_xs[-1] - hole_xs[0] + end_margins)


@dataclass
class TSlotNutCoreParams:
    """Insertion style, thread type, bolt size and bar layout."""

    insertion: Literal["slide_in", "drop_in"] = param(
        "slide_in",
        label="Insertion Style",
        description="Slide-in enters from the bar end; drop-in twists 90° in place and takes smaller bolts",
    )
    fastener_type: Literal["jam_nut", "hex_nut", "square_nut", "heat_set_insert", "printed_thread"] = param(
        "jam_nut",
        label="Thread Style",
        description="Captive jam (thin), hex or square nut, brass heat-set insert, or printed internal thread",
    )
    screw: MachineScrewParams | None = group(
        MachineScrewParams,
        label="Bolt Size",
        description="Auto is the profile's bolt, or a smaller one where its nut, insert or thread does not fit",
        preset=_auto_bolt_preset,
        enabled=False,
        compatible=_screw_problem,
    )
    captive_nut: NutParams | None = group(
        NutParams,
        label="Nut",
        description="Auto is the nut of this style for the bolt; pick another, or add yours in Nut",
        preset=_auto_nut_preset,
        enabled=False,
        compatible=_nut_compatible,
        when={"fastener_type": list(_NUT_STYLES)},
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
        max=lambda p: _bar(p).max_holes,
        step=1,
        when={"insertion": "slide_in"},
    )
    hole_spacing: float | None = param(
        None,
        label="Hole Spacing Override",
        description="Center-to-center distance between holes; Auto matches the extrusion width",
        unit="mm",
        min=lambda p: _bar(p).min_spacing,
        max=lambda p: _bar(p).max_spacing,
        step=0.5,
        when=_hole_spacing_when,
    )
    length: float | None = param(
        None,
        label="Nut Length Override",
        description="Length along the slot; Auto sizes cleanly around the nut or holes",
        unit="mm",
        min=lambda p: _ceil_step(_bar(p).min_length, 1.0),
        max=_MAX_LENGTH,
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
        max=_fit_limit("cavity_clearance", 0.05, 0.8),
        step=0.05,
    )
    neck_clearance: float = param(
        0.2,
        label="Slot Neck Clearance",
        description="Gap per side on the centering neck or drop-in width",
        unit="mm",
        min=0.05,
        max=_fit_limit("neck_clearance", 0.05, 0.8, useful=_useful_neck_clearance),
        step=0.05,
        when=_neck_clearance_when,
    )
    floor_clearance: float = param(
        0.3,
        label="Slot Floor Clearance",
        description="Clearance between the nut bottom and the slot floor",
        unit="mm",
        min=0.05,
        max=_fit_limit("floor_clearance", 0.05, 1.5, useful=_useful_floor_clearance),
        step=0.05,
    )
    anti_slide_ribs: bool = param(
        True,
        label="Anti-Slide Friction Ribs",
        description="Subtle side ribs on the neck that stop slide-in nuts slipping down vertical rails",
        when=_ribs_when,
    )
    nut_clearance: float = param(
        0.25,
        label="Nut Pocket Clearance",
        description="Total clearance added to the captive nut width and depth",
        unit="mm",
        min=0.05,
        max=_fit_limit("nut_clearance", 0.05, 0.8),
        step=0.05,
        when={"nut.fastener_type": list(_NUT_STYLES)},
    )
    thread_clearance: float = param(
        0.3,
        label="Thread Fit Clearance",
        description="Extra diameter on printed threads; raise if the bolt binds",
        unit="mm",
        min=0.0,
        max=_fit_limit("thread_clearance", 0.0, 0.8),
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
    bolt_clear: float
    hardware: _Hardware | None
    room: _Room | None
    seat: float  # height of the nut's or insert's seat above the floor face


def _layout(params: TSlotNutParams) -> _Layout:
    profile = params.profile
    nut = params.nut
    fit = params.fit
    screw = _resolve_screw(params)
    hardware = _resolve_hardware(params)
    room = None if hardware is None else _room(hardware, params)
    seat = 0.0 if room is None else _seat(room, params) or 0.0
    body_h, neck_h = _heights(params)
    neck_w = _neck_width(params)

    if nut.insertion == "drop_in":
        g = compute_slot_geometry(profile)
        length = max(neck_w + 1.5, g.inner_w - 2.0 * fit.cavity_clearance)
        hole_xs = [0.0]
    else:
        bar = _bar(params)
        hole_xs = bar.hole_xs
        length = max(bar.min_length, min(nut.length or 0.0, _MAX_LENGTH))

    return _Layout(
        screw=screw,
        body_h=body_h,
        neck_h=neck_h,
        total_h=body_h + neck_h,
        neck_w=neck_w,
        length=length,
        hole_xs=hole_xs,
        bolt_clear=_bolt_hole(screw),
        hardware=hardware,
        room=room,
        seat=seat,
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
        if lay.neck_h > 0.05:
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

        # Subtle anti-slide friction nibs on the neck flanks (clear of the bolt holes).
        if fit.anti_slide_ribs and lay.neck_h >= _MIN_RIB_NECK:
            rib_h = min(0.22, fit.neck_clearance * 1.1)
            rib_len = min(2.0, lay.length * 0.14)
            rib_z0 = lay.body_h + 0.15
            rib_z_h = max(0.4, lay.neck_h - 0.35)
            x_end = lay.length / 2.0 - lead - rib_len / 2.0 - 0.6
            # Between the middle holes, or in the end margins, which are long enough to clear the outer holes.
            rib_xs = [0.0] if len(lay.hole_xs) % 2 == 0 else [-x_end, x_end]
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
        if lay.neck_h > 0.05:
            with Locations((0, 0, lay.body_h - 0.3)):
                Cylinder(
                    radius=lay.neck_w / 2.0, height=lay.neck_h + 0.3, align=(Align.CENTER, Align.CENTER, Align.MIN)
                )

    return body.part


def _nut_outline(width: float, params: TSlotNutParams) -> None:
    """Draw a nut ``width`` across the flats in the active sketch, a hex with flats to the body's narrow sides."""
    if params.nut.fastener_type == "square_nut":
        Rectangle(width, width)
    else:
        rotation = 30.0 if params.nut.insertion == "drop_in" else 0.0
        RegularPolygon(radius=width / math.sqrt(3.0), side_count=6, rotation=rotation)


def _neck_opening(hole_radius: float, neck_w: float) -> float:
    """Half the length of the gap that a bolt hole needs in the neck, or 0 where the neck can close around it.

    The slot's usual bolt is about as wide as the slot, so the neck would be left with slivers beside it.
    """
    solid_to = neck_w / 2.0 - _MIN_NECK_WALL
    return math.sqrt(hole_radius**2 - max(0.0, solid_to) ** 2) if hole_radius > solid_to + 1e-6 else 0.0


def create(params: TSlotNutParams) -> Part:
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
            if lay.room is not None:
                # The nut or insert goes in from the floor face up to the end of the hole, so the bolt
                # pulls it against solid plastic.
                top = lay.seat + lay.room.depth
                if nut.fastener_type == "heat_set_insert":
                    hole_r = lay.room.hole / 2.0
                    with Locations((hx, 0.0, -0.3)):
                        Cylinder(
                            radius=hole_r,
                            height=top + 0.3,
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
                else:
                    with BuildSketch(Plane.XY.offset(-0.2)):
                        with Locations((hx, 0.0)):
                            _nut_outline(lay.room.hole, params)
                    extrude(amount=top + 0.2, mode=Mode.SUBTRACT)
                    # One layer cut only as wide as the bolt hole, so the pocket roof bridges and the
                    # hole above prints without support.
                    with Locations((hx, 0.0, top)):
                        Box(
                            lay.room.hole,
                            lay.bolt_clear,
                            0.25,
                            align=(Align.CENTER, Align.CENTER, Align.MIN),
                            mode=Mode.SUBTRACT,
                        )
                    top += 0.25
                with Locations((hx, 0.0, top - 0.1)):
                    Cylinder(
                        radius=lay.bolt_clear / 2.0,
                        height=lay.total_h - top + 0.7,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                        mode=Mode.SUBTRACT,
                    )

            else:  # printed thread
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
            hole_d = lay.screw.major_diameter + fit.thread_clearance
        else:
            hole_d = lay.bolt_clear
        opening = _neck_opening(hole_d / 2.0, lay.neck_w)
        if opening > 0.0 and lay.neck_h > 0.0:
            with Locations(*[(hx, 0.0, lay.body_h) for hx in lay.hole_xs]):
                Box(
                    2.0 * opening,
                    lay.neck_w + 2.0,
                    lay.neck_h + 1.0,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
    out = part_builder.part
    out.label = "T-Slot Nut"
    return out


def reference(params: TSlotNutParams) -> Compound | Part:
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

    if lay.hardware is None:
        return ref_bar
    shapes: list[Part | Solid] = [ref_bar]
    if params.nut.fastener_type == "heat_set_insert":
        for hx in lay.hole_xs:
            shapes.append(Pos(hx, 0, lay.seat) * reference_insert(lay.hardware))
        return Compound(children=shapes)

    # The bolt has pulled the nut up against the roof of its pocket.
    height = lay.hardware.height
    bottom = lay.seat + lay.room.depth - height
    for idx, hx in enumerate(lay.hole_xs):
        with BuildPart() as ref_nut_b:
            with BuildSketch(Plane.XY.offset(bottom)):
                _nut_outline(lay.hardware.width, params)
            extrude(amount=height)
            with Locations((0, 0, bottom - 0.2)):
                Cylinder(
                    radius=lay.screw.major_diameter / 2.0,
                    height=height + 0.4,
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
    count = len(_layout(params).hole_xs)
    holes = f"_{count}h" if count > 1 else ""
    return f"tslot_nut_{params.profile.profile_width:g}mm_{nut.insertion}_{nut.fastener_type}{holes}"


if __name__ == "__main__":
    from slidercad import main

    main()
