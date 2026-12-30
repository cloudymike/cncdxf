# External design workflow and licensing

External design originals and all digital derivatives (modified DXF,
SVG, previews reproducing artwork, CAM projects, generated NC) belong in
`designs/external/local/`, which is Git-ignored, unless redistribution
permission has been confirmed and recorded. Do not force-add or move
restricted derivatives to tracked directories. Review staged files
before committing; ignore rules do not protect already tracked files.
Record the individual source URL and license/version/date. A free
download or permission to manufacture does not establish redistribution
rights. Do not upload restricted assets even to a private remote without
permission. Use independent original synthetic geometry for CI.

## Stretch case: downloaded Halloween cat

Source: [DXF4Free](https://dxf4free.com/), owner-provided
`Black halloween Cat clipart--halloween -cliparts-cats.dxf`.
The [general Terms & License](https://dxf4free.com/terms), updated
2026-11-05 as retrieved, permit personal projects, modification for own
use and physical products, but prohibit redistribution of digital files
including modified copies, unless a design-specific provision differs.
See also [the site's guidance](https://dxf4free.com/blog/selling-laser-cut-products-licensing).
No design-specific redistribution permission has been established. Keep
the original and derived files local. This record does not reproduce
the artwork; no file, preview, coordinates or G-code are included.

Offline inspection of the owner-supplied file found AutoCAD 2007,
inch units, approximately 194.9 × 251.0 mm original size, six open
cubic spline entities that join in endpoint-matched pairs to form an
external silhouette and two internal eye outlines, all on one layer.
The structural DXF audit had no errors; that does not establish
machinability. At 75 mm height the width is ~58.25 mm. The eye openings
are approximately 5 × 4 mm and have a narrow attached pupil detail
(~1.09 mm width, ~0.58 mm connection). Fine fur/corners on the outside
and narrow internal features may require simplified geometry or a
smaller cutter; smaller tools do not guarantee exact detail or retention.

Suggested local progression: inspect/normalize units and join contours,
scale with permission and center, select a single tool, first examine
the silhouette, then a reviewed routing-friendly local revision,
then consider finer detail if justified. Plan retention and review
actual CAM export, clearance and supervised air cut; no physical cut
or CAM export for this design has been validated. This is a stretch
goal, not a prerequisite or a promise of exact reproduction.

Store any locally derived files with the original here, for example
`designs/external/local/halloween_cat/`. Do not commit them.
