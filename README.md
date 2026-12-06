# Ornaments

Parametric 3D-printable ornaments & procedural CAD projects.

## Kinetic "Lifecycle of a Monarch Butterfly" Snowflake

![Monarch Butterfly Lifecycle Kinetic Snowflake](monarch_snowflake/renders/preview_suncatcher.png)

A 3-piece concentric flat FDM snowflake (`~197 × 196 mm`, sized natively for a Prusa MK3S+ build plate; `1.65 mm` max thickness with `0.30 / 0.90 / 1.20 / 1.65 mm` backlit relief tiers, `0.15 mm` layer height & `0.15 mm` first layer, `0.40 mm` nozzle, white PLA, zero supports) designed to hang on a single taut vertical fishing line so all three lifecycle rings spin independently on **Point-to-Point Coaxial `45°` Pivot Cones** (one bottom knot, minimal axial friction, zero internal knots):

1. **Center Medallion (`Ø 50 mm`)** — Stage 1: Cross-ribbed faceted Monarch egg on a veined *Asclepias* milkweed leaf.
2. **Middle Ring (`Ø 61–114 mm`)** — Stages 2 & 3: 6 **3-tone** striped caterpillars with sweeping twin front & small rear feelers on arched nibbled milkweed leaves, plus 4 wing-veined chrysalises with raised golden beads.
3. **Outer Snowflake (`Ø 124–197 mm`)** — Stage 4: 6 gossamer-lacy *Danaus plexippus* Monarch butterflies traced from a real butterfly wing (`traced_monarch_wing.json`), open club-tipped antennae, and frost-scroll dendrites.

### Ready-to-Slice STL Files
- [Full Build Plate (`monarch_snowflake_full_plate.stl`)](monarch_snowflake/stl/monarch_snowflake_full_plate.stl) — All 3 concentric pieces nested flat on `Z = 0` with `0.50 mm` print-in-place pivot clearances
- [Piece 1 — Egg on Milkweed (`piece_1_center_egg_milkweed.stl`)](monarch_snowflake/stl/piece_1_center_egg_milkweed.stl)
- [Piece 2 — Caterpillars & Chrysalises (`piece_2_middle_caterpillar_chrysalis.stl`)](monarch_snowflake/stl/piece_2_middle_caterpillar_chrysalis.stl)
- [Piece 3 — Gossamer Monarch Snowflake (`piece_3_outer_monarch_snowflake.stl`)](monarch_snowflake/stl/piece_3_outer_monarch_snowflake.stl)
- [Bottom Keeper Washers (`optional_stopper_beads.stl`)](monarch_snowflake/stl/optional_stopper_beads.stl)

### Source Code & Guides
- **Wing Tracer**: [monarch_snowflake/trace_monarch_wing.py](monarch_snowflake/trace_monarch_wing.py) (uses [monarch_snowflake/assets/monarch_wing_reference.jpg](monarch_snowflake/assets/monarch_wing_reference.jpg) → [monarch_snowflake/traced_monarch_wing.json](monarch_snowflake/traced_monarch_wing.json))
- **Parametric CAD Generator & Audits**: [monarch_snowflake/generate_monarch_snowflake.py](monarch_snowflake/generate_monarch_snowflake.py)
- **Slicer Settings & 10-Second Assembly**: [monarch_snowflake/PRINTING_AND_ASSEMBLY.md](monarch_snowflake/PRINTING_AND_ASSEMBLY.md)
- **Layer Heightmap & Macro Joint Views**: [preview_heightmap_and_bores.png](monarch_snowflake/renders/preview_heightmap_and_bores.png) | [preview_macro_details.png](monarch_snowflake/renders/preview_macro_details.png)

### Regenerate STLs Locally
```bash
pip install -r monarch_snowflake/requirements.txt
python3 monarch_snowflake/trace_monarch_wing.py
python3 monarch_snowflake/generate_monarch_snowflake.py
```
