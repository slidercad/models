# T-Slot Nut

Printable slide-in or drop-in T-nut that holds a **jam nut**, the thin hex nut also sold as a thin nut or half nut (DIN 439, about two thirds as thick as a full one). It can also hold a square or full hex nut or a brass heat-set insert, or have a printed thread.

## What to Buy

Pick your extrusion and read **Bolt Size** and **Nut**: Auto shows what fits. On 15 series that is the usual `5/16"-18` bolt with a `5/16"` jam nut (`1/2"` across the flats, `3/16"` thick). 80/20 1515 has a narrower slot floor and takes a `1/4"-20` bolt with a `1/4"` jam nut (`7/16"` across, `5/32"` thick). Smaller slots often take a smaller bolt than usual too.

## Uses

- **Captive jam nut**: the default. The nut is pushed in from the floor side, and the bolt pulls it up against a solid roof.
- **Square or full hex nut**: **Thread Style**. A full nut is thicker, so Auto usually takes a smaller bolt: `1/4"` on 15 series and M6 on 80/20 1515.
- **Brass insert**: **heat_set_insert** is melted in from the floor side, so tightening pulls the brass body against solid plastic.
- **No hardware**: **printed_thread** prints an ISO 60° internal thread for light-duty prototyping or plastic screws.
- **Multi-hole bar**: raise **Hole Count** on a **slide_in** nut to build a bar with up to 8 holes for corner brackets and joining plates. **Hole Spacing Override** keeps plastic between the holes, and the bar stays within 320 mm.

## Features

- Takes its slot shape from the [T-Slot Profile](../specs/tslot_profile/) spec, a bolt from [Machine Screw](../specs/machine_screw/), a nut from [Nut](../specs/nut/) and an insert from [Heat-Set Insert](../specs/heat_set_insert/)
- **slide_in** nuts follow the T-slot cavity walls and include optional anti-slide friction ribs for vertical rails
- **drop_in** hammer-head nuts drop straight through the slot mouth and lock at 90°
- Prints floor-side down without supports

## Measuring and Fit

Pick your extrusion in **T-Slot Profile**; **Bolt Size** and **Nut** default to Auto and follow it. The nut sits high enough to clear the slot's sloped walls, so near the floor its pocket may be open at the sides. The tab that keeps the nut straight in the slot closes around small bolts only. The slot's usual bolt is about as wide as the slot, so there the tab is two blocks, one on each side of the bolt along the slot. If your nut differs from the standard, save its size as a preset in [Nut](../specs/nut/) and pick it in **Nut**.

### Heat-Set Inserts

An insert has to sit whole inside the nut with plastic beside it, so most slots take a smaller bolt than usual and many take a short insert: a slide-in nut on 15 series gets an M5 short. 20 series and 15 series metric are too shallow for an M3 or larger Ruthex insert. Melt it in from the floor side, narrow end first, until it stops against the end of the hole; in some slots that leaves it just below the face.

## Printing

Prints flat on its slot-floor face with no supports. Captive nut pockets have a single-layer stepped roof so the bolt hole bridges cleanly; push a bolt or hex key through if a strand remains.

## Notes

A **drop_in** nut has to pass the slot opening. Where the profile's bolt is too wide for that, **Auto** picks a smaller one: on 15 series an M5 printed thread, an M3 insert or an M2.5 captive nut. 6 to 6.5 mm slots take only an M3 printed thread, and the 5.26 mm and 3 mm slots take no drop-in nut. Use **slide_in** for a bigger bolt.

Dimensions are nominal and have not yet been test-printed across every extrusion series. No nut or insert fit has been test-printed.
