# Printing & Assembly Guide: Gossamer Monarch Lifecycle Kinetic Snowflake

## 1. Included Files (`stl/` & Scripts)

- [`monarch_snowflake_full_plate.stl`](stl/monarch_snowflake_full_plate.stl) — All **3 concentric spinning pieces** nested flat on `Z = 0` (`Ø 138 mm` overall span) with `0.50 mm` print-in-place clearances at the point-to-point coaxial pivot cones (prints together in one ~40–50 minute job).
- [`piece_1_center_egg_milkweed.stl`](stl/piece_1_center_egg_milkweed.stl) — Center medallion (`Ø 34.0 mm` ring + top/bottom `45°` convex point-to-point cones, `Ø 1.78 mm` crowned tips): **Stage 1** cross-ribbed faceted Monarch egg nestled on a gossamer 5-veined *Asclepias* milkweed leaf with curled floss tendrils.
- [`piece_2_middle_caterpillar_chrysalis.stl`](stl/piece_2_middle_caterpillar_chrysalis.stl) — Middle ring (`Ø 41.0–77.0 mm` + inner & outer opposing `45°` point-to-point cones): **Stages 2 & 3** — 6 adorable **3-tone** striped caterpillars (`0.60 / 1.20 / 1.60 mm`) with **big sweeping twin front feelers**, **small perky twin rear feelers**, tiny legs & prolegs perched on arched nibbled milkweed leaves, alternating with 4 wing-veined chrysalises accented with `1.60 mm` golden crown & jewel beads.
- [`piece_3_outer_monarch_snowflake.stl`](stl/piece_3_outer_monarch_snowflake.stl) — Outer 6-point snowflake (`Ø 84.0–138.0 mm` + inward `45°` point-to-point cones): **Stage 4** — 6 gossamer-lacy *Danaus plexippus* Monarch butterflies with smooth, unbroken outer wing edges, `16` stained-glass wing panes + `15` enclosed white-dot perforations per wing half, tapered segmented bodies with rounded heads, graceful open club-tipped antennae, and double-budded frost-fern dendrites.
- [`optional_stopper_beads.stl`](stl/optional_stopper_beads.stl) — Micro keeper washer beads (`OD 3.2 mm`, `ID 0.95 mm`, `H 1.20 mm`). You only need **1 bead** at the very bottom beneath the 6 o'clock butterfly's head (`y = -60.8 mm`) so your single bottom end knot cannot slip into the `0.96 mm` bore.

---

## 2. Recommended FDM Slicer Settings (0.4 mm Nozzle, White PLA)

| Parameter | Recommended Value | Why It Matters |
| :--- | :--- | :--- |
| **Material** | White PLA (standard or matte/silk) | Crisp opaque `1.60 mm` bold stripes/beads vs. `1.20 mm` pearl bands vs. warm glowing `0.60 mm` white slits & egg/chrysalis facets |
| **Nozzle Diameter** | `0.40 mm` | Gossamer wing veins, caterpillar stripes & feelers, and egg/milkweed lace are `0.54–0.90 mm`, dialed cleanly for `0.40 mm` perimeter walls |
| **Layer Height** | **`0.20 mm` (exact)** | Aligns strictly with `0.60 / 1.20 / 1.60 / 2.00 mm` tiers & `0.60–1.40 mm` horizontal bores |
| **Wall Generator** | **Arachne** (default in PrusaSlicer / Bambu Studio / OrcaSlicer) | Essential for slicing `0.54–0.90 mm` lace webs, 3-tone caterpillar bands, delicate feelers, enclosed dot borders, and `0.41–1.26 mm` conical pivot cheeks solid and gap-free |
| **Perimeters / Infill** | **3 perimeters, 100% infill** | Keeps delicate gossamer ribs & free-standing feelers crisp while ensuring solid `45°` point-to-point pivot cones |
| **Supports / Brim / Raft** | **NONE (Disabled)** | `0.96 × 0.80 mm` bores bridge cleanly in 4 layers and all cones feature a `45°` self-supporting taper with a `0.14 mm` bed-layer recess; brim would bridge the `0.50 mm` pivot gap or clog fine caterpillar feelers & wing dots |
| **Elephant-Foot Comp.** | **`-0.08` to `-0.12 mm`** (first layer X/Y comp) | Keeps `0.43 mm` caterpillar white slits & enclosed wing marginal dots (`Ø >= 0.70 mm`) sharp on the first layer while cones clear `Z = 0` by `0.14 mm` behind the tip |
| **Bed Removal** | **Let build plate cool completely to room temp** | Prevents bending or stretching the fine gossamer wing lace, open clubbed antennae, and delicate caterpillar feelers while warm |

> [!TIP]
> Before printing, preview layers 4–7 (`Z = 0.80–1.40 mm`) in your slicer along `X = 0` to verify the `0.50 mm` air gap stays separated between each opposing pair of `Ø 1.78 mm` point-to-point cone tips and that the `0.96 mm` coaxial bore exits cleanly through both the top (`y = +60.8 mm`) and bottom (`y = -60.8 mm`) butterfly heads.

---

## 3. 10-Second Single-Knot Assembly (Minimal Contact, Zero Binding)

Because all 4 pivot joints use convex **point-to-point `45°` cones** (`Ø 1.78 mm` crowned faces concentric with the `0.96 mm` vertical fishing line), **there are no concave cups to wedge or bind** — each inner piece rests exclusively on the narrow flat lip right around the taut filament with minimal friction and `~3.0 mm` outer ring clearance.

1. **Cut ~50 cm (`20 in`) of clear monofilament fishing line (`0.25–0.40 mm` / `6–12 lb` test)** and bevel the leading tip.
2. **Thread straight down through the top (`12 o'clock`) butterfly's rounded head (`y = +60.8 mm`) between its open club-tipped antennae, all the way out the bottom (`6 o'clock`) butterfly's head (`y = -60.8 mm`)** in a single straight pass:
   - Piece 3 top head → Piece 3 top body → Piece 3 top cone → Piece 2 top outer cone → Piece 2 top frame → Piece 2 top inner cone → Piece 1 top cone → Piece 1 Egg → Piece 1 bottom cone → Piece 2 bottom inner cone → Piece 2 bottom frame → Piece 2 bottom outer cone → Piece 3 bottom inner cone → Piece 3 bottom body → Piece 3 bottom head (`y = -60.8 mm`).
3. **Tie ONE single bottom stopper knot**:
   - Slide **1 optional keeper washer bead** (`optional_stopper_beads.stl`) up against the bottom exit at the 6 o'clock butterfly's head (`y = -60.8 mm`, tucked neatly between its open antennae) and tie a single **double-overhand stopper knot** right beneath it (or hang a small crystal/drop bead below).
4. **Hang & Spin**: Tie a simple hanging loop at the top end (`~15 cm` above Piece 3). As soon as the ornament hangs on the taut vertical line, Piece 1 drops `0.50 mm` to rest point-to-point on Piece 2's bottom inner cone (`y = -19.00 mm`), and Piece 2 drops `0.50 mm` to rest point-to-point on Piece 3's bottom inner cone (`y = -40.50 mm`) — spinning effortlessly `360°` on minimal axial contact.
