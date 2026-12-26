# T-Slot Nut

Printable slide-in or drop-in T-slot nut using a captive hex or square nut, a brass heat-set insert, or printed internal threads.

## Uses

- **Captive metal nut**: **hex_nut** and **square_nut** hold hardware-store nuts inside the slot without spinning, pulled against a solid top roof.
- **Brass insert**: **heat_set_insert** is melted in from the slot-floor side, so tightening pulls the brass body against solid plastic.
- **No hardware**: **printed_thread** prints an ISO 60° internal thread for light-duty prototyping or plastic screws.
- **Multi-hole bar**: raise **Hole Count** on a **slide_in** nut to build a 2- or 3-hole T-nut bar for corner brackets and joining plates.

## Features

- Takes its slot shape from the [T-Slot Profile](../specs/tslot_profile/) spec, and auto-selects a bolt from [Machine Screw](../specs/machine_screw/) and an insert from [Heat-Set Insert](../specs/heat_set_insert/)
- **slide_in** nuts mirror the T-slot cavity walls and include optional anti-slide friction ribs for vertical rails
- **drop_in** hammer-head nuts drop straight through the slot mouth and lock at 90°
- Prints floor-side down without supports

## Measuring and Fit

Pick your extrusion in **T-Slot Profile**; **Bolt Size** defaults to Auto and follows the profile. Measure your hex or square nut across the flats and thickness if it differs from DIN 934 / DIN 562 / ASME standards, and enter them under **Nut Across-Flats Override** and **Nut Thickness Override**.

### Heat-Set Inserts

An insert has to sit whole inside the nut, so most slots take a smaller bolt than usual and many take a short insert: a slide-in nut on 15 series gets an M5 short. 20 series and 15 series metric are too shallow for an M3 or larger Ruthex insert. Melt it in from the floor side, narrow end first, until it stops against the end of the hole; in some slots that leaves it just below the face.

## Printing

Prints flat on its slot-floor face with no supports. Captive nut pockets include a single-layer stepped ceiling so the bolt clearance hole bridges cleanly; push a bolt or hex key through if a strand remains.

## Notes

A **drop_in** nut has to pass the slot opening. Where the profile's bolt is too wide for that, **Auto** picks a smaller one: on 15 series an M5 printed thread, an M3 insert or an M2.5 captive nut. 6 to 6.5 mm slots take only an M3 printed thread, and the 5.26 mm and 3 mm slots take no drop-in nut. Use **slide_in** for a bigger bolt.

Dimensions are nominal and have not yet been test-printed across every extrusion series. No insert fit has been test-printed.
