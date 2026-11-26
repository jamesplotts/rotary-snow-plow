"""Generates seamless 1024x1024 PBR textures (BaseColor + Unity DXT5nm Normal Map
+ optional Blender RGB Normal Map) for the UP 03005 / 074 / 900074 ALCO-Cooke
1922 Leslie Rotary Snow Plow.

Materials:
  - wood_siding:   vertical tongue-and-groove wooden carbody planks (near-white base for tinting)
  - painted_steel: heavy riveted boiler-plate steel (hood, drum, chute, underframe, stack)
  - rotor_steel:   scuffed, snow-scoured & weathered cutting-blade steel
  - roof_canvas:   weathered tarred-canvas / sheet-metal locomotive cab roof
  - brass_hw:      aged locomotive brass (whistle, safety valves, builder's plate)
"""
import argparse
import os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "..", "Textures")
SIZE = 1024


def periodic_noise(shape, freq_y, freq_x, rng):
    H, W = shape
    grid = rng.random((freq_y, freq_x)).astype(np.float32)
    ys = np.linspace(0, freq_y, H, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, freq_x, W, endpoint=False, dtype=np.float32)
    yi = np.floor(ys).astype(np.int32)
    xi = np.floor(xs).astype(np.int32)
    yf = ys - yi
    xf = xs - xi
    sy = yf * yf * yf * (yf * (yf * 6.0 - 15.0) + 10.0)
    sx = xf * xf * xf * (xf * (xf * 6.0 - 15.0) + 10.0)
    y0, y1 = yi % freq_y, (yi + 1) % freq_y
    x0, x1 = xi % freq_x, (xi + 1) % freq_x
    c00 = grid[y0[:, None], x0[None, :]]
    c10 = grid[y0[:, None], x1[None, :]]
    c01 = grid[y1[:, None], x0[None, :]]
    c11 = grid[y1[:, None], x1[None, :]]
    a = c00 + (c10 - c00) * sx[None, :]
    b = c01 + (c11 - c01) * sx[None, :]
    return a + (b - a) * sy[:, None]


def fbm(shape, octaves, rng):
    acc = np.zeros(shape, dtype=np.float32)
    wsum = 0.0
    for fy, fx, w in octaves:
        acc += periodic_noise(shape, fy, fx, rng) * w
        wsum += w
    return acc / max(wsum, 1e-6)


def height_to_normals(h, strength):
    dh_du = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dh_dv = (np.roll(h, 1, axis=0) - np.roll(h, -1, axis=0)) * 0.5
    nx = -dh_du * strength
    ny = -dh_dv * strength
    nz = np.ones_like(h, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    return nx * inv_len, ny * inv_len, nz * inv_len


def save_normal(nx, ny, nz, path_dxt5nm, path_rgb=None):
    nx_b = np.clip(np.rint((nx * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    ny_b = np.clip(np.rint((ny * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    nz_b = np.clip(np.rint((nz * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    ones = np.full_like(nx_b, 255)
    dxt = np.stack([ones, ny_b, ones, nx_b], axis=-1)
    Image.fromarray(dxt, mode="RGBA").save(path_dxt5nm, optimize=True)
    if path_rgb is not None:
        rgb = np.stack([nx_b, ny_b, nz_b], axis=-1)
        Image.fromarray(rgb, mode="RGB").save(path_rgb, optimize=True)


def save_base(rgb_float, path):
    arr = np.clip(np.rint(rgb_float * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(arr, mode="RGB").save(path, optimize=True)


def gen_wood_siding(out_dir, rgb_dir):
    """Vertical tongue-and-groove carbody wood siding (16 narrow planks per tile across U)."""
    rng = np.random.default_rng(900074)
    shape = (SIZE, SIZE)
    u = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)[None, :]
    n_planks = 16
    pu = (u * n_planks) % 1.0
    pidx = np.floor(u * n_planks).astype(np.int32) % n_planks
    # Sharp V-groove seam between tongue-and-groove boards
    dist_edge = np.minimum(pu, 1.0 - pu)
    groove = np.clip(1.0 - dist_edge / 0.055, 0.0, 1.0) ** 1.6
    # Subtle per-plank tone variation
    p_tones = rng.uniform(0.93, 1.04, size=n_planks).astype(np.float32)[pidx]
    # Vertical wood fibers running along V
    fibers = fbm(shape, [(4, 64, 0.45), (8, 128, 0.35), (16, 256, 0.25)], rng)
    weather = fbm(shape, [(8, 8, 0.5), (24, 24, 0.35), (64, 64, 0.2)], rng)
    height = 0.28 * fibers + 0.08 * weather - 0.85 * groove
    nx, ny, nz = height_to_normals(height, strength=5.5)

    val = np.clip((0.86 + 0.09 * fibers + 0.05 * weather) * p_tones - 0.16 * groove, 0.58, 1.0)
    save_base(np.stack([val, val, val * 0.995], axis=-1), os.path.join(out_dir, "wood_siding_base.png"))
    save_normal(nx, ny, nz, os.path.join(out_dir, "wood_siding_normal.png"),
                os.path.join(rgb_dir, "wood_siding_normal_rgb.png") if rgb_dir else None)


def gen_painted_steel(out_dir, rgb_dir):
    """Heavy rolled & weathered boiler-plate steel."""
    rng = np.random.default_rng(58636)
    shape = (SIZE, SIZE)
    oilcan = fbm(shape, [(6, 6, 0.5), (12, 12, 0.35), (24, 24, 0.2)], rng)
    pit = fbm(shape, [(64, 64, 0.45), (128, 128, 0.35), (256, 256, 0.25)], rng)
    streaks = fbm(shape, [(6, 36, 0.5), (14, 96, 0.35)], rng)
    height = 0.30 * oilcan + 0.45 * pit + 0.20 * streaks
    nx, ny, nz = height_to_normals(height, strength=2.8)
    val = np.clip(0.83 + 0.10 * oilcan + 0.06 * streaks + 0.05 * (pit - 0.5), 0.70, 1.0)
    save_base(np.stack([val * 1.005, val, val * 0.992], axis=-1), os.path.join(out_dir, "painted_steel_base.png"))
    save_normal(nx, ny, nz, os.path.join(out_dir, "painted_steel_normal.png"),
                os.path.join(rgb_dir, "painted_steel_normal_rgb.png") if rgb_dir else None)


def gen_rotor_steel(out_dir, rgb_dir):
    """Snow-scoured, scraped & lightly oxidized heavy steel for the cutting wheel & scoops."""
    rng = np.random.default_rng(3005)
    shape = (SIZE, SIZE)
    scratches = fbm(shape, [(48, 6, 0.5), (128, 12, 0.35), (256, 24, 0.25)], rng)
    wear = fbm(shape, [(8, 8, 0.5), (20, 20, 0.35), (64, 64, 0.25)], rng)
    height = 0.55 * scratches + 0.45 * wear
    nx, ny, nz = height_to_normals(height, strength=3.6)
    # Brushed weathered gunmetal/steel with slight warm oxide patches
    base = 0.34 + 0.24 * scratches + 0.18 * wear
    rust_mask = np.clip((0.42 - wear) / 0.42, 0.0, 1.0) ** 1.8
    r = np.clip(base * (1.0 - 0.2 * rust_mask) + 0.22 * rust_mask, 0.14, 0.78)
    g = np.clip(base * (1.0 - 0.35 * rust_mask) + 0.11 * rust_mask, 0.12, 0.75)
    b = np.clip(base * (1.0 - 0.45 * rust_mask) + 0.06 * rust_mask, 0.11, 0.74)
    save_base(np.stack([r, g, b], axis=-1), os.path.join(out_dir, "rotor_steel_base.png"))
    save_normal(nx, ny, nz, os.path.join(out_dir, "rotor_steel_normal.png"),
                os.path.join(rgb_dir, "rotor_steel_normal_rgb.png") if rgb_dir else None)


def gen_roof_canvas(out_dir, rgb_dir):
    """Weathered tarred canvas / sheet-metal cab roof with fine pebble grit."""
    rng = np.random.default_rng(74)
    shape = (SIZE, SIZE)
    coarse = fbm(shape, [(10, 10, 0.5), (24, 24, 0.35)], rng)
    grit = fbm(shape, [(96, 96, 0.5), (256, 256, 0.5)], rng)
    height = 0.35 * coarse + 0.65 * grit
    nx, ny, nz = height_to_normals(height, strength=2.6)
    val = np.clip(0.80 + 0.12 * coarse + 0.06 * (grit - 0.5), 0.68, 0.98)
    save_base(np.stack([val, val, val], axis=-1), os.path.join(out_dir, "roof_canvas_base.png"))
    save_normal(nx, ny, nz, os.path.join(out_dir, "roof_canvas_normal.png"),
                os.path.join(rgb_dir, "roof_canvas_normal_rgb.png") if rgb_dir else None)


def gen_brass_hw(out_dir, rgb_dir):
    """Aged locomotive brass for chime whistle, pop safety valves & builder's plates."""
    rng = np.random.default_rng(1922)
    shape = (SIZE, SIZE)
    patina = fbm(shape, [(8, 8, 0.5), (24, 24, 0.35), (64, 64, 0.25)], rng)
    nx, ny, nz = height_to_normals(patina, strength=1.5)
    t = 0.75 + 0.25 * patina
    r = np.clip(0.78 * t, 0.35, 0.95)
    g = np.clip(0.60 * t, 0.26, 0.78)
    b = np.clip(0.24 * t, 0.10, 0.36)
    save_base(np.stack([r, g, b], axis=-1), os.path.join(out_dir, "brass_hw_base.png"))
    save_normal(nx, ny, nz, os.path.join(out_dir, "brass_hw_normal.png"),
                os.path.join(rgb_dir, "brass_hw_normal_rgb.png") if rgb_dir else None)


def gen_wood_trim(out_dir, rgb_dir):
    """Smooth painted timber without vertical siding grooves (window trim, doors, fascia, lettering board)."""
    rng = np.random.default_rng(19220)
    shape = (SIZE, SIZE)
    fibers = fbm(shape, [(64, 4, 0.5), (128, 8, 0.35), (256, 16, 0.2)], rng)
    weather = fbm(shape, [(8, 8, 0.5), (24, 24, 0.35)], rng)
    height = 0.55 * fibers + 0.25 * weather
    nx, ny, nz = height_to_normals(height, strength=2.6)
    val = np.clip(0.86 + 0.08 * fibers + 0.06 * weather, 0.72, 1.0)
    save_base(np.stack([val, val, val * 0.995], axis=-1), os.path.join(out_dir, "wood_trim_base.png"))
    save_normal(nx, ny, nz, os.path.join(out_dir, "wood_trim_normal.png"),
                os.path.join(rgb_dir, "wood_trim_normal_rgb.png") if rgb_dir else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--rgb-out", default=None)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if args.rgb_out:
        os.makedirs(args.rgb_out, exist_ok=True)
    gen_wood_siding(args.out, args.rgb_out)
    gen_wood_trim(args.out, args.rgb_out)
    gen_painted_steel(args.out, args.rgb_out)
    gen_rotor_steel(args.out, args.rgb_out)
    gen_roof_canvas(args.out, args.rgb_out)
    gen_brass_hw(args.out, args.rgb_out)
    print("Generated rotary textures in", args.out)


if __name__ == "__main__":
    main()
