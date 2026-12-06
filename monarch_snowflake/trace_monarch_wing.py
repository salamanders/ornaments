#!/usr/bin/env python3
"""
Trace the generated real Danaus plexippus Monarch butterfly reference stencil
into an FDM-printable, smooth vector half-wing polygon (u >= 0, mirrored at CAD time).

Outputs:
  - /home/antigravity/monarch_snowflake/traced_monarch_wing.json
  - /home/antigravity/monarch_snowflake/renders/wing_trace_check.png
"""

import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath
import numpy as np
from PIL import Image
from scipy import ndimage
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import nearest_points, unary_union
from shapely import affinity


OUT_DIR = Path(__file__).resolve().parent
REF_IMAGE = OUT_DIR / "assets" / "monarch_wing_reference.jpg"
JSON_OUT = OUT_DIR / "traced_monarch_wing.json"
CHECK_OUT = OUT_DIR / "renders" / "wing_trace_check.png"


def mask_to_largest_polygon(bin_mask, smooth_sigma=1.1):
    """Extract the largest smooth closed contour polygon from a 2D boolean mask."""
    padded = np.pad(bin_mask.astype(np.float64), 2, mode="constant", constant_values=0.0)
    if smooth_sigma > 0:
        padded = ndimage.gaussian_filter(padded, sigma=smooth_sigma)
    fig, ax = plt.subplots()
    cs = ax.contour(padded, levels=[0.5])
    segs = cs.allsegs[0] if cs.allsegs else []
    plt.close(fig)

    best_poly = None
    best_area = 0.0
    for pts in segs:
        if len(pts) < 4:
            continue
        # contour coords are (col, row) with +2 padding offset
        coords = [(float(p[0] - 2.0), float(p[1] - 2.0)) for p in pts]
        poly = Polygon(coords).buffer(0)
        if isinstance(poly, MultiPolygon):
            poly = max(poly.geoms, key=lambda g: g.area)
        if isinstance(poly, Polygon) and poly.area > best_area:
            best_area = poly.area
            best_poly = poly
    return best_poly


def poly_to_patch(geom, **kwargs):
    if geom.is_empty:
        return None
    polys = [geom] if isinstance(geom, Polygon) else list(geom.geoms)
    verts, codes = [], []
    for p in polys:
        op = orient(p, sign=1.0)
        ext = np.asarray(op.exterior.coords)
        verts.extend(ext)
        codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(ext) - 2) + [MplPath.CLOSEPOLY])
        for h in op.interiors:
            hc = np.asarray(h.coords)
            verts.extend(hc)
            codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(hc) - 2) + [MplPath.CLOSEPOLY])
    return PathPatch(MplPath(verts, codes), **kwargs)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CHECK_OUT.parent.mkdir(parents=True, exist_ok=True)

    arr = np.asarray(Image.open(REF_IMAGE).convert("L"))
    H, W = arr.shape
    mask = arr < 128

    # Find symmetry axis
    best_x, best_err = W // 2, 1e18
    for cx in range(W // 2 - 40, W // 2 + 40):
        hw = min(cx, W - cx)
        err = np.sum(mask[:, cx - hw : cx][:, ::-1] != mask[:, cx : cx + hw])
        if err < best_err:
            best_err = err
            best_x = cx
    print(f"Image {W}x{H}, symmetry x0={best_x}")

    # Isolate the right wing cleanly without clipping the forewing costa:
    # Remove center body strip (x <= best_x + 28) and only the antenna zone above the costa
    right_mask = mask.copy()
    right_mask[:, : best_x + 28] = False
    right_mask[:295, : best_x + 50] = False
    right_mask[:240, : best_x + 118] = False

    # Keep only the largest connected black wing component (drops any stray speckles/antenna tips)
    lbl, n_comp = ndimage.label(right_mask)
    sizes = ndimage.sum(right_mask, lbl, range(1, n_comp + 1))
    main_id = int(np.argmax(sizes)) + 1
    wing_px = lbl == main_id

    # Fill all interior holes to extract clean, silky-smooth outer silhouette
    wing_filled = ndimage.binary_fill_holes(wing_px)
    outer_px_poly = mask_to_largest_polygon(wing_filled, smooth_sigma=1.6)

    # Extract each interior white cell hole independently via connected components of (~wing_px & wing_filled)
    holes_mask = wing_filled & (~wing_px)
    h_lbl, n_holes = ndimage.label(holes_mask)
    raw_cells = []
    for hid in range(1, n_holes + 1):
        cmask = h_lbl == hid
        if np.sum(cmask) < 40:  # ignore tiny compression specks while keeping real white dots
            continue
        cpoly = mask_to_largest_polygon(cmask, smooth_sigma=0.9)
        if cpoly is not None and not cpoly.is_empty:
            raw_cells.append(cpoly)
    print(f"Extracted smooth outer silhouette + {len(raw_cells)} raw interior wing cells/dots")

    # Map pixel coordinates (col=x, row=y downward) -> butterfly local mm (u >= 0, v up)
    x_root = float(best_x + 28)
    y_root = 435.0
    minx, miny, maxx, maxy = outer_px_poly.bounds
    px_w = maxx - x_root
    px_h = maxy - miny
    print(f"Pixel half-wing span from root: width={px_w:.1f} px, height={px_h:.1f} px (ratio {px_w/px_h:.3f})")

    # Nearly isotropic scale + gentle -6.5 deg outward pose opening
    # Fits cleanly onto Piece 3 inner rim (R=42..44 mm) and below outer crown (R<=68 mm)
    target_scale_x = 19.2 / px_w
    target_scale_y = 23.8 / px_h

    def px_to_mm(geom):
        g = affinity.translate(geom, xoff=-x_root, yoff=-y_root)
        g = affinity.scale(g, xfact=target_scale_x, yfact=-target_scale_y, origin=(0.0, 0.0))
        g = affinity.rotate(g, -6.5, origin=(0.0, 0.0))
        # Seat rounded hindwing cleanly onto Piece 3 inner rim (R = 42.0..44.0 mm)
        g = affinity.translate(g, xoff=1.40, yoff=55.85)
        return g.buffer(0)

    outer_mm = px_to_mm(outer_px_poly)
    outer_mm = outer_mm.buffer(0.42, join_style="round").buffer(-0.42, join_style="round")
    # Ensure wing root attaches solidly to butterfly body (u=1.05..3.80, v=45.5..59.0)
    root_bridge = Polygon([(1.05, 45.5), (3.80, 45.5), (3.80, 59.0), (1.05, 59.0)]).intersection(
        outer_mm.buffer(1.4)
    )
    outer_mm = unary_union([outer_mm, root_bridge]).buffer(0)

    cells_mm = [px_to_mm(c) for c in raw_cells]

    # Split major stained-glass panes vs reference marginal white dots
    main_panes = sorted([c for c in cells_mm if c.area >= 1.20], key=lambda g: g.area, reverse=True)
    ref_dots = sorted([c for c in cells_mm if 0.08 <= c.area < 1.20], key=lambda g: g.area, reverse=True)

    # Gossamer-lacy tolerances (optimized for 0.40 mm nozzle + Arachne, 6 layers = 1.20 mm flat)
    MIN_BORDER_MAIN = 0.70  # unbroken rim around major wing panes
    MIN_VEIN_MAIN = 0.68    # delicate interior Monarch veins
    MIN_BORDER_DOT = 0.58   # sleek closed outer rim around every marginal white dot (never breaks outer edge!)
    MIN_WALL_CELL = 0.56    # lacy web wall between dots and neighboring cells
    MIN_WALL_DOT = 0.64     # spacing between adjacent marginal dots

    # Reserve authentic dark hindwing border band ONLY along hindwing scalloped arc so white dots sit inside it
    hw_band_zone = Polygon([(6.5, 42.0), (22.0, 42.0), (22.0, 52.8), (6.5, 52.8)])
    hw_outer_reserve = outer_mm.difference(outer_mm.buffer(-1.94, join_style="round")).intersection(hw_band_zone)
    allowed_main = outer_mm.buffer(-MIN_BORDER_MAIN, join_style="round").difference(hw_outer_reserve)

    kept_panes = []
    for c in main_panes:
        c2 = c.buffer(-0.10, join_style="round").intersection(allowed_main)
        if c2.is_empty:
            continue
        subs = [c2] if isinstance(c2, Polygon) else list(c2.geoms)
        for s in subs:
            if s.area < 0.45:
                continue
            for prev in kept_panes:
                if s.distance(prev) < MIN_VEIN_MAIN:
                    s = s.difference(prev.buffer(MIN_VEIN_MAIN, join_style="round"))
                    if s.is_empty:
                        break
            if s.is_empty:
                continue
            s_clean = s.buffer(-0.08, join_style="round").buffer(0.08, join_style="round")
            s_subs = [s_clean] if isinstance(s_clean, Polygon) else list(s_clean.geoms)
            for ss in s_subs:
                if ss.area >= 0.45 and ss.distance(outer_mm.exterior) >= MIN_BORDER_MAIN - 0.04:
                    if all(ss.distance(prev) >= MIN_VEIN_MAIN - 0.03 for prev in kept_panes):
                        kept_panes.append(ss)

    # Place closed open white marginal dots strictly inside smooth outer_mm (never touching outer wing edge!)
    allowed_dot = outer_mm.buffer(-MIN_BORDER_DOT, join_style="round")
    ext_line = LineString(outer_mm.exterior.coords)
    kept_dots = []
    translucent_spots = []

    def try_place_dot(cand_poly, min_r=0.35, dot_spacing=MIN_WALL_DOT):
        ctr = cand_poly.centroid
        if cand_poly.area < math.pi * (min_r ** 2):
            cand = Point(ctr).buffer(min_r, quad_segs=14)
        else:
            cand = cand_poly.buffer(0.06, join_style="round").buffer(-0.06, join_style="round")
        p_edge = nearest_points(ext_line, ctr)[0]
        d_c = p_edge.distance(ctr)
        need_d = MIN_BORDER_DOT + min_r + 0.03
        if d_c < need_d and d_c > 1e-4:
            ux, uy = (ctr.x - p_edge.x) / d_c, (ctr.y - p_edge.y) / d_c
            shift = min(0.45, need_d - d_c)
            cand = affinity.translate(cand, xoff=ux * shift, yoff=uy * shift)
        cand = cand.intersection(allowed_dot)
        if cand.is_empty:
            return None
        if isinstance(cand, MultiPolygon):
            cand = max(cand.geoms, key=lambda g: g.area)
        for prev in kept_panes:
            if cand.distance(prev) < MIN_WALL_CELL:
                cand = cand.difference(prev.buffer(MIN_WALL_CELL, join_style="round"))
                if cand.is_empty:
                    return None
        for prev in kept_dots:
            if cand.distance(prev) < dot_spacing:
                cand = cand.difference(prev.buffer(dot_spacing, join_style="round"))
                if cand.is_empty:
                    return None
        cand = cand.buffer(-0.06, join_style="round").buffer(0.06, join_style="round")
        if cand.is_empty:
            return None
        if isinstance(cand, MultiPolygon):
            cand = max(cand.geoms, key=lambda g: g.area)
        if not cand.buffer(-0.27).is_empty and cand.area >= 0.30:
            if cand.distance(outer_mm.exterior) >= MIN_BORDER_DOT - 0.03:
                if all(cand.distance(p) >= MIN_WALL_CELL - 0.03 for p in kept_panes):
                    if all(cand.distance(d) >= dot_spacing - 0.03 for d in kept_dots):
                        return cand
        return None

    fw_dots = 0
    for rd in ref_dots:
        placed = try_place_dot(rd, min_r=0.35, dot_spacing=0.60)
        if placed is not None:
            kept_dots.append(placed)
            fw_dots += 1
        else:
            sp = rd.buffer(0.04, join_style="round").intersection(outer_mm.buffer(-0.52, join_style="round"))
            if not sp.is_empty and isinstance(sp, Polygon) and sp.area >= 0.16:
                if sp.distance(outer_mm.exterior) >= 0.52:
                    if all(sp.distance(p) >= 0.48 for p in kept_panes + kept_dots + translucent_spots):
                        translucent_spots.append(sp)

    # Coordinate-filtered hindwing marginal white dot arc inside smooth scalloped border
    holes_main_u = unary_union(kept_panes)
    bridge_pt = Point(13.86, 53.20)
    hw_edge_pts = []
    for s_val in np.linspace(0.0, ext_line.length, 90, endpoint=False):
        pe = ext_line.interpolate(s_val)
        if pe.x >= 7.5 and 43.2 <= pe.y <= 52.5 and math.hypot(pe.x, pe.y) >= 44.6 and pe.distance(bridge_pt) >= 1.8:
            hw_edge_pts.append(pe)
    hw_edge_pts.sort(key=lambda p: p.y)

    hw_dots = 0
    for pe in hw_edge_pts:
        p_in = nearest_points(holes_main_u, pe)[0]
        dist = pe.distance(p_in)
        if dist < 1.80:
            continue
        mid = Point(pe.x + 0.49 * (p_in.x - pe.x), pe.y + 0.49 * (p_in.y - pe.y))
        placed = try_place_dot(mid.buffer(0.35, quad_segs=14), min_r=0.35, dot_spacing=0.72)
        if placed is not None:
            kept_dots.append(placed)
            hw_dots += 1

    all_holes = kept_panes + kept_dots
    min_edge_dist = min(outer_mm.exterior.distance(h) for h in all_holes)
    assert min_edge_dist >= 0.55, f"Wing hole touched outer edge! min_edge_dist={min_edge_dist:.3f}"

    print(
        f"Kept {len(kept_panes)} stained-glass panes + {fw_dots} forewing open dots "
        f"+ {hw_dots} hindwing open dots + {len(translucent_spots)} 0.6mm micro-dots! "
        f"(min outer rim={min_edge_dist:.2f} mm)"
    )

    wing_poly = outer_mm.difference(unary_union(all_holes)).buffer(0)
    if isinstance(wing_poly, MultiPolygon):
        wing_poly = max(wing_poly.geoms, key=lambda g: g.area)

    wing_smooth = wing_poly.simplify(0.03, preserve_topology=True)
    skel = wing_smooth.buffer(-0.26)
    skel_list = [g for g in ([skel] if isinstance(skel, Polygon) else list(skel.geoms)) if g.area >= 0.01]
    print(f"Wing bounds: u=[{wing_smooth.bounds[0]:.2f}, {wing_smooth.bounds[2]:.2f}], v=[{wing_smooth.bounds[1]:.2f}, {wing_smooth.bounds[3]:.2f}]")
    print(f"Skeleton components at -0.26 mm erosion: {len(skel_list)}, area ratio: {skel.area / wing_smooth.area * 100:.1f}%")
    assert len(skel_list) == 1, f"Expected 1 connected wing skeleton under -0.26 mm erosion, got {len(skel_list)}"

    op = orient(wing_smooth, sign=1.0)
    payload = {
        "bounds": [round(x, 3) for x in op.bounds],
        "num_cells": len(op.interiors),
        "num_panes": len(kept_panes),
        "num_open_dots": len(kept_dots),
        "exterior": [[round(x, 3), round(y, 3)] for x, y in list(op.exterior.coords)[:-1]],
        "holes": [
            [[round(x, 3), round(y, 3)] for x, y in list(h.coords)[:-1]]
            for h in op.interiors
        ],
        "spots": [
            [[round(x, 3), round(y, 3)] for x, y in list(orient(sp, sign=1.0).exterior.coords)[:-1]]
            for sp in translucent_spots
        ],
    }
    JSON_OUT.write_text(json.dumps(payload, indent=2))
    print(
        f"Saved traced wing -> {JSON_OUT} "
        f"({len(op.interiors)} enclosed openings: {len(kept_panes)} panes + {len(kept_dots)} white dots, {len(translucent_spots)} 0.6mm spots)"
    )

    # Render side-by-side comparison diagnostic PNG
    fig, axes = plt.subplots(1, 2, figsize=(12, 6), dpi=200)
    axes[0].imshow(arr[:, best_x - 30 :], cmap="gray")
    axes[0].set_title("1. Reference Monarch Stencil (Right Half)", fontsize=11, fontweight="bold")
    axes[0].axis("off")

    ax = axes[1]
    ax.set_facecolor("#f8fafc")
    full_wing = unary_union([wing_smooth, affinity.scale(wing_smooth, xfact=-1.0, origin=(0.0, 0.0))])
    patch = poly_to_patch(full_wing, facecolor="#38bdf8", edgecolor="#0f172a", lw=0.7)
    ax.add_patch(patch)
    if translucent_spots:
        spots_u = unary_union(translucent_spots)
        full_spots = unary_union([spots_u, affinity.scale(spots_u, xfact=-1.0, origin=(0.0, 0.0))])
        sp_patch = poly_to_patch(full_spots, facecolor="#bae6fd", edgecolor="#0284c7", lw=0.5)
        ax.add_patch(sp_patch)
    # Draw Piece 3 inner rim arc (R=42..44) for alignment verification
    th = np.linspace(math.radians(55), math.radians(125), 80)
    ax.plot(44.0 * np.cos(th), 44.0 * np.sin(th), "r--", lw=1.0, label="Piece 3 Inner Rim (R=44 mm)")
    ax.plot(42.0 * np.cos(th), 42.0 * np.sin(th), "r:", lw=0.9, label="Piece 3 Inner Gap Edge (R=42 mm)")
    ax.legend(loc="lower right", fontsize=8)
    ax.set_xlim(-23, 23)
    ax.set_ylim(39, 70)
    ax.set_aspect("equal")
    ax.grid(True, lw=0.3, alpha=0.5)
    ax.set_title(
        f"2. Gossamer Lacy FDM Wing ({len(kept_panes)} panes + {len(kept_dots)} open dots/side, smooth edge)",
        fontsize=10.0,
        fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(CHECK_OUT, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved trace diagnostic -> {CHECK_OUT}")


if __name__ == "__main__":
    main()
