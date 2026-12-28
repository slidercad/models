# T-Slot Joining Plate

A flat plate that joins T-slot extrusions end to end or where they meet.

## Features

- Straight, L, T and cross shapes
- Fits any extrusion in the [T-Slot Profile](../specs/tslot_profile/) spec, and sizes its arms, hole spacing and bolts to match
- Optional web to stiffen the inside corners of L and T plates
- Plain, counterbored, countersunk or slotted holes
- Optional tabs that sit in the slot and stop the plate twisting

## Parameters

### Holes Along X

Arms share the hole where they meet, so an L with three holes each way has five in total.

### Holes Along Y

On a cross with an odd number of holes along X, the arms share the center hole, so Y needs at least three. If the holes cannot be split evenly, one arm of the cross is a hole longer.

### Hole Pitch Override

The closest spacing keeps bolt heads and slots apart. On L, T and cross plates it also keeps each hole over its own extrusion. Auto uses the extrusion width, and spreads the holes further when long slots need it.

### Slot Elongation

Slots run along each arm. The ends of the arms grow when a long slot would otherwise break through; on an L, so does the outer side of the Y arm.

### Top Edge Chamfer

Stays smaller than **Corner Radius**, unless the corners are square.

## Printing

Prints flat on the build plate without supports. When **Alignment Tabs** are enabled, the plate flips face-down so the tabs print upward; use **Through** holes (the default) for support-free printing, or enable supports under counterbored bolt heads.
