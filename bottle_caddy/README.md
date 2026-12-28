# Bottle Caddy

Holds round bottles upright on the bench or in a Gridfinity drawer. It was designed around 2 oz TLR shock oil bottles, and resizes to fit glue, threadlocker and dropper bottles.

## Features

- Straight rows, or staggered rows that pack tighter
- Flat base, or a Gridfinity base that sizes itself to the bottles
- Openings for reading labels and gripping bottles
- Solid floor that catches drips, or drain holes
- Magnets that close two copies into a carrying case
- Prints without supports

## Measuring and Fit

Measure the widest part of the bottle that goes into the well and enter it as **Diameter**. Before printing the whole caddy, turn on **Test Fit** to print one short collar and try it on a bottle. If it is tight, raise **Diametral Fit Clearance**.

While **Test Fit** is on, only the settings that shape the collar are shown.

## Assembly

To make a carrying case:

1. Turn on **Case Magnets** and set **Wall Height** to at least half the height of the bottle, or the two halves will not meet.
2. Turn off **Label Viewing Windows** if you want the case fully closed.
3. Print the caddy twice.
4. Push in the magnets, following the **Polarity Style** below. Check each one before you press it in.
5. Fill one half with bottles and lower the other onto it.

## Slider Limits

Sliders stop where the part stops changing, so a limit can move when you change another setting:

- **Top Lead-In Chamfer** always leaves a rim on the walls and dividers. Thicken both for a wider bevel.
- **Bottom Chamfer** depends on the outer wall and the floor.
- **Outer Corner Radius** stops before it cuts into the wall around the corner bottles.
- **Window Width Ratio**, **Window Depth Ratio** and **Drain Hole Ratio** have shorter ranges on narrow bottles or low walls. A wide, shallow window gets a flat bottom with rounded corners instead of a half circle.

A Gridfinity base grows in whole 42 mm units, so small changes to the walls or dividers may not change its outside size.

## Parameters

### Polarity Style

With `matched_pair`, every magnet in one half has the same pole facing up, and every magnet in the other half has the opposite pole up. The two halves only close with each other.

With `interchangeable`, load every half the same way: one pole up in the plain pockets, and the other pole up in the pockets with a dot in the floor. Any two copies then close together. This style cannot use pockets on the center lines, so it has room for fewer magnets.

### Magnet Count

Every pocket has to land on another pocket when the caddy is flipped, so pockets come in mirrored sets, usually of two or four. That is why only some counts work: a count in between uses the next lower one, so check the pockets before you press in magnets.

### Staggered Row Ends

A caddy with magnets only closes if its layout looks the same when mirrored. Straight rows always do. For staggered rows, use `trim` or `extend`; `offset` only works with an odd number of rows. A layout that mirrors in one direction only closes when flipped that way.

### Divider Thickness

Magnets need plastic around them. In a staggered layout, 6 mm magnets need dividers of about 4.2 mm; with thinner ones, use 4 × 2 mm magnets. Straight rows only have room for magnets with the `rectangular` **Outer Silhouette**.

With **Case Magnets** on, the sliders that shape the caddy stop where the pockets would no longer fit. To go further, such as to a smaller bottle, thicken the dividers first.
