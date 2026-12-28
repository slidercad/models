# Can Lid

Snaps onto an opened drink or food can to keep it covered. It can be printed in flexible TPU, which stretches over the rim, or in a rigid plastic, with slots that let it flex.

## Features

- Sizes for standard and slim drink cans and 15 oz food cans, or your own measurements
- Pull tab with grip grooves and an optional hanging hole
- Inner ring that holds back splashes
- Groove in the top for stacking cans, which prints without supports
- Test ring for checking the fit

## Measuring and Fit

Measure across the outside of the rolled rim for **Rim Diameter**, and from its top edge to where it tucks in underneath for **Rim Height**.

Turn on **Test Ring** to print the lid without its middle, and check that it snaps on. To change the fit, adjust **Fit Tolerance**: lower is tighter. TPU needs a negative value so the lid stretches over the rim, and rigid plastic needs a small positive one.

## Parameters

### Flex Slots

Turn these on for PLA, PETG or PCTG, which do not stretch over the rim the way TPU does. Give the **Snap Bead** a smaller depth than you would for TPU, too.

### Stacking Groove

The ring that a can stands on drops into this groove. Measure across the outside of that ring, on the bottom of the can. Set **Groove Inset** to half the difference between it and the outside of the lid, less a little for clearance, and make **Groove Width** wider than the ring.

A groove deeper than the top allows raises the inside of the lid behind it. That needs room inside the can's rim, so measure **Rim Thickness** too. For more depth, increase **Groove Inset** or **Top Thickness**.

## Printing

The lid prints without supports, with its flat top on the bed. This includes the stacking groove and the pull tab.
