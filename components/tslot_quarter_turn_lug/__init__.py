"""Reusable T-slot quarter-turn locking lug component package."""

from .tslot_quarter_turn_lug import (
    DovetailSpec,
    TSlotQuarterTurnLugParams,
    compute_dovetail_spec,
    create_lug_dovetail_socket,
    create_tslot_quarter_turn_lug,
    lug_profile_compatible,
    min_z_top_for_vertical_dovetail,
    orient_lug_for_print,
)

__all__ = [
    "DovetailSpec",
    "TSlotQuarterTurnLugParams",
    "compute_dovetail_spec",
    "create_lug_dovetail_socket",
    "create_tslot_quarter_turn_lug",
    "lug_profile_compatible",
    "min_z_top_for_vertical_dovetail",
    "orient_lug_for_print",
]
