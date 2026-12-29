# Tool library

![Owner photograph of 1.6 and 3 mm bits](images/end-mills.webp)

Existing Genmitsu 10-piece Nano Blue Coat end mill set, 0.8–3.0 mm, 1/8-inch shank. The photographed 1.6 and 3 mm bits were visually identified as cross-cut/diamond-pattern cutters; precise flute count, tip center-cutting ability and chip-load model not independently verified. Confirm actual tool markings and suitable entry method. Do not assume two flutes or direct plunging. V-bits (20°, 0.1 mm tip) and drill bits are not part of initial contour tests.

| Tool ID | Diameter (mm) | Purpose |
|---|---:|---|
| 1 | 1.6 | default alias |
| 8 | 0.8 | very fine |
| 10 | 1.0 | fine |
| 12 | 1.2 | small features |
| 14 | 1.4 | detailed |
| 16 | 1.6 | first general test |
| 18 | 1.8 | general |
| 20 | 2.0 | medium |
| 22 | 2.2 | medium |
| 24 | 2.4 | larger |
| 30 | 3.0 | larger/simple |

All profiles command 10000 RPM and provisional start_radius 0.2 mm. Tool table only defines diameter, speed and start radius; feeds/depths must be set separately in CAM. Use one physical bit per file. No automatic tool change. A dedicated downcut bit may be worth comparing later if edge quality is poor; no purchase required for first tests.
