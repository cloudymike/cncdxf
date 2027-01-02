# 100 mm calibration design

Source: [cubiko_test_100mm.dxf](../designs/calibration/cubiko_test_100mm.dxf). The current saved revision was read with ezdxf: AutoCAD 2000, units mm, 13 modelspace entities, zero audit errors. Actual unoffset geometry spans X 15–87 mm, Y 18–80 mm. Stock is not drawn as a machining contour.

| Layer | Feature | Nominal dimensions (mm) |
|---|---|---|
| OUTSIDE | square | 20 × 20 |
| OUTSIDE | disk | diameter 20 |
| OUTSIDE | notched rectangle | 15 × 20, notch 6 × 6 |
| INSIDE | circles | diameter 4, 6, 8, 10 |
| INSIDE | rounded slots | length 20; widths 1, 1.5, 2, 3, 4, 5 |

A cutter must fit the offset: for 1.6 mm disable 1 and 1.5 mm slots; for 3 mm disable 1, 1.5 and 2 mm slots. Equal-width slots (1 mm with 1 mm bit, 3 mm with 3 mm bit) are intentional centerline test cases, not routine compensated contours; skip them in the first profile. For 1.6 mm verify even the 2 mm slot for runout/offset and use a separate test if needed.

Start on separate workpieces for each bit. First test one simple contour with retained waste/part, then proceed to compatible features; measure with calipers at multiple locations after removing tabs. Record nominal vs actual values, surface condition, burning, tearout, chatter, and failures. Do not judge internal square corners against a sharp CAD corner: finite cutter radius limits them. Inspect actual compensation and stock/clamp fit in CAM and UGS; DXF structural audit does not validate machining.

## First disk export

See [DXF2GCODE integration regression](dxf2gcode_integration.md) for the first owner-reported 20 mm disk export and static checks. The through-cut path has no tabs; part retention and physical preflight remain open.

## Square retention-tab trial

The next proposed test is a [separate centered 20 mm square with four
retention regions](retention_tabs.md). It preserves the original drawing
and avoids the installed DXF2GCODE arc-to-chord limitation on the disk.
The actual tabbed export must be inspected before physical preflight.

The owner-pasted square NC was reviewed offline. To repeat the tab
screen on the original local export, use the explicit [tab plan and
validator instructions](retention_tab_validation.md). The [first physical trial](results/square_20mm_test01_2026-12-29.md) succeeded in through-cut and retention; the [second physical trial](results/square_20mm_test02_2026-12-29.md) also completed with all four tabs intact and no bottom lip. Dimensional accuracy and repeatability remain open; owner considers backing penetration acceptable. The next separate experiment is the [two-tab design](retention_tabs_two.md), keeping the other programmed settings unchanged and repeating full preflight. A later multi-size experiment can distinguish compensation from scaling error.

## Decorative design examples

The [original example collection](../designs/examples/README.md) expands the
workflow beyond calibration squares with six centered craft designs in a
75 mm target envelope. All examples require reviewed CAM export, retention,
fixture/travel validation, preflight and physical tests. Start with the
heart; internal openings and larger near-corner paths are separate steps.

The [first three-tab heart trial](results/heart_75mm_test01_2026-12-30.md) now demonstrates the large centered outside contour, actual angled BREAKS regions and retention screen, 75.2 × 69.8 mm measured, and three tabs retained. Internal openings remain untested; use a separate reviewed job.

## Circular pockets

The [six-opening coupon and procedure](pocket_calibration.md) compare
3.2–12 mm openings using layered pocket clearing in a disposable export.
Ordinary preparation rejects the smallest radius. The separate exact-coupon
workflow now supports offline preflight. [Pocket Calibration Test 01](results/pocket_40mm_test01_2027-01-01.md)
physically cleared all six openings with four exterior tabs intact; individual
opening dimensions do not uniformly meet the target and repeatability remains
unproven. Keep the current experimental baseline and evaluate changes separately.
