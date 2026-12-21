# WDL v1.0 AI Skill (Compact)

Write UI in **WDL v1.0** (one element per line), never raw HTML/CSS.

## Syntax
`CODE[#name][*N(h|v|gC)][="text"][{color, size, pos, extras}][!c{action:arg}][->page.route]`
*N repeats ONE template N times. For different cards, omit *N inside RW.
Nesting: `CODE ... [` on opening line, `]` on its own closing line.

## Components
- Layout: `RW` row, `CO` column, `GD` grid, `BX` box, `SC` section, `NV` navbar
- UI: `BT1` button, `TX1..4` text, `SH1..12` shape (`SH3` circle, `SH11` pill), `CD1` card, `IN1` input (text=placeholder), `MD1` modal (hidden by default), `IM1` image, `LN1` line, `BG1` badge, `AV1` avatar

## Slots `{color, size, pos, extras}`
- **1 color:** `b w gy bl g r y o p br` + shade `0..100` (`bl80` dark, `bl20` light) + `@op` + `~blur` + target (`B` border, `T` text, `H` hover) | `hex(ff8800)`
- **2 size:** `1` sm, `2` md, `3` lg, `4` xl
- **3 pos:** `[l|c|r][u|m|d][offset%]` (e.g. `c`, `cu30`, `ld10`). Leave empty for flow: `{bl, 2, , wT}`.
- **extras (space-separated):** `tc= ts=1..6 tw=n|m|b w= h= pad= g= bw= e=type:size`

## Events `!c{...}`
- `!c{open:modal_id}` show modal, `!c{close:modal_id}` hide modal, `!c{alert:msg}` alert box

## Example
```wdl
RW#bar {gy10, , , pad=16 g=16} [
  TX2="WDL Studio" {gy90, , , tw=b ts=3}
  BT1#login_btn="Sign In" {bl, 2, , wT bl80H} !c{open:login}
]
CD1 {w, , , pad=24} [
  TX3="Feature" {gy80, , , tw=m}
  BT1="Open" {gy90, 1, , wT} !c{alert:Clicked!}
]
MD1#login {w, , , pad=24} [
  TX2="Welcome" {gy90, , , tw=b ts=3}
  IN1="Email" {w, 2}
  BT1="Close" {gy20, 2, , gy90T} !c{close:login}
]
