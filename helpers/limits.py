"""Slider limits found by trying values against a model's own check."""

from __future__ import annotations

__role__ = "helper"

from collections.abc import Callable
from dataclasses import replace
from typing import Any


def furthest(
    fits: Callable[[float], bool], value: float, low: float, high: float, step: float, *, upper: bool
) -> float:
    """The last value from ``value`` toward the ``upper`` or lower end of ``low``-``high`` that still fits.

    The values that fit are taken to be one unbroken run. If ``value`` does not fit, the run nearest to it is used.
    When nothing fits, the end itself is returned, so that the model's own message says why.
    """

    def on_step(x: float) -> float:
        return round(round(x / step) * step, 6)

    end = high if upper else low
    if fits(end):
        return end
    good = min(max(value, low), high)
    if not fits(good):
        samples = (on_step(low + (high - low) * i / 24) for i in range(25))
        good = min((x for x in samples if fits(x)), key=lambda x: abs(x - value), default=None)
        if good is None:
            return end
    bad = end
    while True:
        middle = on_step((good + bad) / 2)
        if not min(good, bad) < middle < max(good, bad):
            return good
        if fits(middle):
            good = middle
        else:
            bad = middle


def fitting_range(
    fits: Callable[[Any], bool],
    path: str,
    low: float,
    high: float,
    step: float,
    *,
    auto: Callable[[Any], float] | None = None,
) -> dict[str, Callable[[Any], float]]:
    """``min`` and ``max`` for the field at ``group.field``: how far it can go and ``fits(params)`` still hold.

    ``low`` and ``high`` are the ends it has when nothing else is in the way, and ``auto`` gives the value that a
    field left on Auto stands for.
    """
    group_name, field_name = path.split(".")

    def limit(params: Any, upper: bool) -> float:
        group = getattr(params, group_name)
        if group is None:  # An optional group that is switched off.
            return high if upper else low
        value = getattr(group, field_name)
        if value is None:
            value = auto(params)

        def fits_at(x: float) -> bool:
            changed = replace(group, **{field_name: type(value)(x)})
            return fits(replace(params, **{group_name: changed}))

        if isinstance(value, int):
            # Few enough to try them all, so a gap never hides the values beyond it.
            found = [x for x in range(int(low), int(high) + 1) if fits_at(x)]
            end = max if upper else min
            return end(found, default=int(high if upper else low))
        return type(value)(furthest(fits_at, value, low, high, step, upper=upper))

    return {"min": lambda p: limit(p, False), "max": lambda p: limit(p, True)}
