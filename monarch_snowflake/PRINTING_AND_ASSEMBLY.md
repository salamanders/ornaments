# Printing & Assembly Guide: Gossamer Monarch Lifecycle Kinetic Snowflake

## 1. Included Files (`stl/` & Scripts)

- [`monarch_snowflake_full_plate.stl`](stl/monarch_snowflake_full_plate.stl) — All **3 concentric spinning pieces** nested flat on `Z = 0` (`~197 × 196 mm` overall span, sized natively to fill a Prusa MK3S+ `250 × 210 mm` bed at 100% scale; `1.65 mm` max thickness) with `0.50 mm` print-in-place clearances at the point-to-point coaxial pivot cones.
- [`piece_1_center_egg_milkweed.stl`](stl/piece_1_center_egg_milkweed.stl) — Center medallion (`Ø 50.3 mm` ring + top/bottom `45°` convex point-to-point cones, `Ø 1.62 mm` crowned tips): **Stage 1** cross-ribbed faceted Monarch egg nestled on a gossamer 5-veined *Asclepias* milkweed leaf with curled floss tendrils.
- [`piece_2_middle_caterpillar_chrysalis.stl`](stl/piece_2_middle_caterpillar_chrysalis.stl) — Middle ring (`Ø 60.7–114.0 mm` + inner & outer opposing `45°` point-to-point cones): **Stages 2 & 3** — 6 adorable **3-tone** striped caterpillars (`0.30 / 0.90 / 1.20 mm`) with **big sweeping twin front feelers**, **small perky twin rear feelers**, tiny legs & prolegs perched on arched nibbled milkweed leaves, alternating with 4 wing-veined chrysalises accented with `1.20 mm` golden crown & jewel beads.
- [`piece_3_outer_monarch_snowflake.stl`](stl/piece_3_outer_monarch_snowflake.stl) — Outer 6-point snowflake (`Ø 124.3–197.4 mm` + inward `45°` point-to-point cones): **Stage 4** — 6 gossamer-lacy *Danaus plexippus* Monarch butterflies with smooth, unbroken outer wing edges, `16` stained-glass wing panes + `15` enclosed white-dot perforations per wing half, tapered segmented bodies with rounded heads, graceful open club-tipped antennae, and double-budded frost-fern dendrites.
- [`optional_stopper_beads.stl`](stl/optional_stopper_beads.stl) — Micro keeper washer beads (`OD 3.2 mm`, `ID 0.95 mm`, `H 0.90 mm`). You only need **1 bead** at the very bottom beneath the 6 o'clock butterfly's head (`y = -90.0 mm`) so your single bottom end knot cannot slip into the `0.76 mm` octagonal bore.

---

## 2. Recommended FDM Slicer Settings (Prusa MK3S+ `0.15mm QUALITY`, 0.4 mm Nozzle, White PLA)

| Parameter | Recommended Value | Why It Matters |
| :--- | :--- | :--- |
| **Material** | White PLA (standard or matte/silk) | Crisp opaque `1.20 mm` reinforced structural rings & bold stripes/beads vs. `0.90 mm` gossamer lace vs. glowing translucent `0.30 mm` white slits & egg/chrysalis panes |
| **Nozzle Diameter** | `0.40 mm` | Gossamer wing veins, caterpillar stripes & feelers, and egg/milkweed lace scale up cleanly to `~0.80–1.50 mm` for crisp `0.40 mm` perimeter walls |
| **Layer & First Layer Height** | **`0.15 mm` (both layer height AND first layer height)** | Aligns strictly with `0.30 / 0.90 / 1.20 / 1.65 mm` tiers (2 / 6 / 8 / 11 layers) & `0.45–1.20 mm` horizontal bores (PrusaSlicer defaults First Layer to `0.20 mm` — set it to **`0.15 mm`**) |
| **Wall Generator** | **Arachne** (default in PrusaSlicer / Bambu Studio / OrcaSlicer) | Essential for slicing gossamer lace webs, 3-tone caterpillar bands, delicate feelers, enclosed dot borders, and `0.40–2.20 mm` conical pivot cheeks solid and gap-free |
| **Perimeters / Infill** | **3 perimeters, 100% infill** | Keeps gossamer ribs & free-standing feelers stiff across the ~197 mm span while ensuring solid `45°` point-to-point pivot cones |
| **Top / Bottom Fill** | **Monotonic** (clean **smooth PEI** sheet) | Ensures the `0.30 mm` backlit egg, caterpillar, and chrysalis windows glow evenly without directional sheen stripes (standard or warm white PLA glows more brightly than opaque matte white) |
| **Supports / Brim / Raft** | **NONE (Disabled)** | `0.76 × 0.75 mm` octagonal bores (`Ø 0.75 mm` clear passage, `0.33 mm` top bridge) bridge cleanly in 5 layers and all cones feature a `45°` self-supporting taper with a `0.10 mm` bed-layer recess; brim would bridge the `0.50 mm` pivot gap or clog fine caterpillar feelers & wing dots |
| **Elephant-Foot Comp.** | **`-0.08` to `-0.12 mm`** (first layer X/Y comp) | Keeps caterpillar white slits & enclosed wing marginal dots sharp on the first layer while cones clear `Z = 0` by `0.10 mm` behind the tip |
| **Scale** | **100% (Already sized for Prusa MK3S+ bed)** | Natively `~197 × 196 mm` to fill a `250 × 210 mm` MK3S+ bed with exact `0.50 mm` pivot gaps and `1.65 mm` flat Z thickness |
| **Bed Removal** | **Let build plate cool completely to room temp** | Prevents bending or stretching the large `0.90 mm` gossamer wing lace, open clubbed antennae, and delicate caterpillar feelers while warm |

> [!TIP]
> Before printing, preview layers 4–8 (`Z = 0.60–1.20 mm`) in PrusaSlicer along `X = 0` to verify the `0.50 mm` air gap stays separated between each opposing pair of `Ø 1.62 mm` point-to-point cone tips and that the `0.76 × 0.75 mm` octagonal coaxial bore (`>= 0.40 mm` wall all around the cone tips) exits cleanly through both the top (`y = +90.0 mm`) and bottom (`y = -90.0 mm`) butterfly heads. Also double-check that **First layer height** is **`0.15 mm`** (not `0.20 mm`) so the `0.30 mm` translucent panes get 2 full cross-hatched layers.

---

## 3. 10-Second Single-Knot Assembly (Minimal Contact, Zero Binding)

Because all 4 pivot joints use convex **point-to-point `45°` cones** (`Ø 1.62 mm` crowned faces concentric with the `0.76 × 0.75 mm` octagonal vertical fishing-line bore), **there are no concave cups to wedge or bind** — each inner piece rests exclusively on the narrow flat lip right around the taut filament with minimal friction and `~4.6 mm` outer ring clearance.

1. **Cut ~60 cm (`24 in`) of clear monofilament fishing line (`0.25–0.35 mm` / `6–10 lb` test)** and bevel the leading tip.
2. **Thread straight down through the top (`12 o'clock`) butterfly's rounded head (`y = +90.0 mm`) between its open club-tipped antennae, all the way out the bottom (`6 o'clock`) butterfly's head (`y = -90.0 mm`)** in a single straight pass:
   - Piece 3 top head → Piece 3 top body → Piece 3 top cone → Piece 2 top outer cone → Piece 2 top frame → Piece 2 top inner cone → Piece 1 top cone → Piece 1 Egg → Piece 1 bottom cone → Piece 2 bottom inner cone → Piece 2 bottom frame → Piece 2 bottom outer cone → Piece 3 bottom inner cone → Piece 3 bottom body → Piece 3 bottom head (`y = -90.0 mm`).
3. **Tie ONE single bottom stopper knot**:
   - Slide **1 optional keeper washer bead** (`optional_stopper_beads.stl`) up against the bottom exit at the 6 o'clock butterfly's head (`y = -90.0 mm`, tucked neatly between its open antennae) and tie a single **double-overhand stopper knot** right beneath it (or hang a small crystal/drop bead below).
4. **Hang & Spin**: Tie a simple hanging loop at the top end (`~15 cm` above Piece 3). As soon as the ornament hangs on the taut vertical line, Piece 1 drops `0.50 mm` to rest point-to-point on Piece 2's bottom inner cone (`y = -28.00 mm`), and Piece 2 drops `0.50 mm` to rest point-to-point on Piece 3's bottom inner cone (`y = -59.82 mm`) — spinning effortlessly `360°` on minimal axial contact.
