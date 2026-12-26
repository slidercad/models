# T-Slot Nut

Printable slide-in or drop-in T-slot nut using a captive hex or square nut, a brass heat-set insert, or printed internal threads.

## Uses

- **Captive metal nut**: **hex_nut** and **square_nut** hold hardware-store nuts inside the slot without spinning, pulled against a solid top roof.
- **Brass insert**: **heat_set_insert** presses in from the slot-floor side so tightening pulls the brass body against a solid retention flange.
- **No hardware**: **printed_thread** prints an ISO 60° internal thread for light-duty prototyping or plastic screws.
- **Multi-hole bar**: raise **Hole Count** on a **slide_in** nut to build a 2- or 3-hole T-nut bar for corner brackets and joining plates.

## Features

- Takes its slot shape from the [T-Slot Profile](../specs/tslot_profile/) spec and auto-selects a bolt from [Machine Screw](../specs/machine_screw/)
- **slide_in** nuts mirror the T-slot cavity walls and include optional anti-slide friction ribs for vertical rails
- **drop_in** hammer-head nuts drop straight through the slot mouth and lock at 90°
- Prints floor-side down without supports

## Measuring and Fit

Pick your extrusion in **T-Slot Profile**; **Bolt Size** defaults to Auto and follows the profile. Measure your hex or square nut across the flats and thickness if it differs from DIN 934 / DIN 562 / ASME standards, and enter them under **Nut Across-Flats Override** and **Nut Thickness Override**.

## Printing

Prints flat on its slot-floor face with no supports. Captive nut pockets include a single-layer stepped ceiling so the bolt clearance hole bridges cleanly; push a bolt or hex key through if a strand remains.

## Notes

A **drop_in** nut has to pass the slot opening. Where the profile's bolt is too wide for that, **Auto** picks a smaller one: on 15 series an M5 printed thread, an M3 insert or an M2.5 captive nut. 6 to 6.5 mm slots take only an M3 printed thread, and the 5.26 mm and 3 mm slots take no drop-in nut. Use **slide_in** for the full-size bolt.

Dimensions are nominal and have not yet been test-printed across every extrusion series.
