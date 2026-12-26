# T-Slot Nut

Printable slide-in or drop-in T-slot nut using a captive hex or square nut, a brass heat-set insert, or printed internal threads.

## Uses

- **Captive metal nut**: **hex_nut** and **square_nut** hold hardware-store nuts inside the slot without spinning, pulled against a solid top roof.
- **Brass insert**: **heat_set_insert** presses in from the slot-floor side so tightening pulls the brass body against a solid retention flange.
- **No hardware**: **printed_thread** prints an ISO 60° internal thread for light-duty prototyping or plastic screws.
- **Multi-hole bar**: raise **Hole Count** on a **slide_in** nut to build a 2- or 3-hole T-nut bar for corner brackets and joining plates.

## Features

- Fits any extrusion in the [T-Slot Profile](../specs/tslot_profile/) spec and auto-selects the matching bolt from [Machine Screw](../specs/machine_screw/)
- **slide_in** nuts mirror the T-slot cavity walls and include optional anti-slide friction ribs for vertical rails
- **drop_in** hammer-head nuts drop straight through the slot mouth and lock at 90°
- Prints floor-side down without supports

## Measuring and Fit

Pick your extrusion in **T-Slot Profile**; **Bolt Size** defaults to Auto and follows the profile. Measure your hex or square nut across the flats and thickness if it differs from DIN 934 / DIN 562 / ASME standards, and enter them under **Nut Across-Flats Override** and **Nut Thickness Override**.

## Printing

Prints flat on its slot-floor face with no supports. Captive nut pockets include a single-layer stepped ceiling so the bolt clearance hole bridges cleanly; push a bolt or hex key through if a strand remains.

## Notes

**drop_in** nuts must fit through the slot opening, so full-size captive nuts typically require **slide_in** insertion. Dimensions are nominal and have not yet been test-printed across every extrusion series.
