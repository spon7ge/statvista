# Profile header mid-width layout

## Goal

When an NBA or NFL player profile header shrinks out of the three-column layout, the headshot and name stay together. The season stat boxes sit full width underneath.

## Current gap

Between the stacked phone header and the wide three-column header, the photo column uses `auto`. The stat row spans both columns but keeps its content width, so that `auto` column grows to the stat boxes. The name and team info are pushed to the leftover space on the right.

## Layout

- Wide (`@min-[800px]/game`): unchanged. Headshot, name, and stat boxes share one row.
- Mid (`@min-[648px]/game` and below 800px): headshot on the left, name and team info immediately beside it, stat boxes full width on the next row.
- Narrow (below 648px): unchanged stacked header. Name, then headshot, then stat boxes.

NBA and NFL profile headers share this wrap. Other pages stay unchanged.

## Implementation

On both profile headers, the mid-width grid columns become `max-content` plus `minmax(0,1fr)`, so the photo column stays as wide as the headshot. Those classes use the existing `@min-[648px]/game` container query, which Tailwind emits. The previous `@min-[648px]/game:max-[799px]/game` pair never made it into the stylesheet, so the name was landing in an implicit second column. From 800px the existing three-column classes still take over.

## Verification

At a mid-width container, the name starts next to the headshot, and the stat row is as wide as the header. Stacked and wide layouts keep their current arrangement. Existing profile header tests still pass.
