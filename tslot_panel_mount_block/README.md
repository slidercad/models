# T-Slot Panel Mount Block

Holds a panel flush with the face of a T-slot frame. It locks into the slot with a quarter turn, so you can add it to a finished frame without taking it apart.

## Features

- Fits any extrusion in the [T-Slot Profile](../specs/tslot_profile/) spec with room above the slot for the panel
- Any panel thickness, set flush or recessed for a gasket
- Printed threads, a self-tapping hole, a heat-set insert or a captive square nut
- Prints without supports

## Measuring and Fit

Print the [T-Slot Quarter-Turn Lug](../components/tslot_quarter_turn_lug/) test plug first to check the fit in your extrusion. Heat-set inserts vary by brand: the [Heat-Set Insert](../specs/heat_set_insert/) sizes are Ruthex's, so measure yours and add it there if it differs.

Narrower extrusions such as 10 and 20 series only fit thinner panels flush with the face; lower **Panel Thickness** first if your profile is greyed out.

## Assembly

1. Slide the lug into the back of the block until it stops.
2. Hold the block turned 90° and push the lug into the slot.
3. Turn the block clockwise until it stops.
4. Bolt the panel to the block.

## Parameters

### Fastener Style

**Square Nut** can slide along the slot, which helps when panel holes do not line up exactly. It reads its size from the [Nut](../specs/nut/) spec, and the bolt hole follows the nut. A **Heat-Set Insert** suits panels you remove often. Its size comes from the [Heat-Set Insert](../specs/heat_set_insert/) spec. **Printed Thread** and **Self Tapping** read their screw sizes from the [Machine Screw](../specs/machine_screw/) spec.
