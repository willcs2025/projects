import argparse
import math
import os
import shutil
import subprocess
import sys
import time
import numpy as np

CHARS = np.array(list(" .:-=+*#%@"))


def box_faces(center, size, color, n_per_edge=16):
    """Gera pontos na superfície de uma caixa 3D alinhada aos eixos."""
    cx, cy, cz = center
    sx, sy, sz = size
    u = np.linspace(-0.5, 0.5, n_per_edge)
    uu, vv = np.meshgrid(u, u)
    uu = uu.ravel()
    vv = vv.ravel()

    faces = [
        (np.full_like(uu, 0.5), uu, vv),
        (np.full_like(uu, -0.5), uu, vv),
        (uu, np.full_like(uu, 0.5), vv),
        (uu, np.full_like(uu, -0.5), vv),
        (uu, vv, np.full_like(uu, 0.5)),
        (uu, vv, np.full_like(uu, -0.5)),
    ]

    pts = []
    for fx, fy, fz in faces:
        x = cx + fx * sx
        y = cy + fy * sy
        z = cz + fz * sz
        pts.append(np.column_stack([x, y, z]))

    all_pts = np.vstack(pts)
    colors = np.tile(np.array(color, dtype=np.float32), (len(all_pts), 1))
    return all_pts, colors


def build_gift_with_ribbon(center, size, box_color, ribbon_color):
    """Cria uma caixa de presente com fitas cruzadas e laço no topo."""
    cx, cy, cz = center
    sx, sy, sz = size

    # Caixa principal
    box_p, box_c = box_faces(center, size, box_color, n_per_edge=15)

    # Fita ao longo do eixo X e eixo Z
    rib1_p, rib1_c = box_faces(center, (sx * 1.03, sy * 1.03, sz * 0.16), ribbon_color, n_per_edge=10)
    rib2_p, rib2_c = box_faces(center, (sx * 0.16, sy * 1.03, sz * 1.03), ribbon_color, n_per_edge=10)

    # Pequeno laço no topo
    bow_p, bow_c = sphere_points((cx, cy + sy * 0.55, cz), radius=min(sx, sz) * 0.16, color=ribbon_color, n_pts=90)

    pts = np.vstack([box_p, rib1_p, rib2_p, bow_p])
    cols = np.vstack([box_c, rib1_c, rib2_c, bow_c])
    return pts, cols


def sphere_points(center, radius, color, n_pts=220, seed=42):
    """Amostra pontos aproximadamente uniformes numa esfera."""
    rng = np.random.default_rng(seed)
    u = rng.uniform(-1.0, 1.0, n_pts)
    theta = rng.uniform(0.0, 2.0 * np.pi, n_pts)
    r_xy = np.sqrt(np.maximum(0.0, 1.0 - u * u))
    x = center[0] + radius * r_xy * np.cos(theta)
    y = center[1] + radius * u
    z = center[2] + radius * r_xy * np.sin(theta)
    pts = np.column_stack([x, y, z])
    cols = np.tile(np.array(color, dtype=np.float32), (n_pts, 1))
    return pts, cols


def star_3d_points(center=(0.0, 4.42, 0.0), r_outer=0.52, r_inner=0.22, depth=0.16, color=(255, 232, 75)):
    """Gera uma estrela 3D de 5 pontas extrudida."""
    angles = np.linspace(0.0, 2.0 * np.pi, 10, endpoint=False) + np.pi / 2.0
    radii = np.where(np.arange(10) % 2 == 0, r_outer, r_inner)
    vx = radii * np.cos(angles)
    vy = radii * np.sin(angles)

    pts = []
    # Arestas frontais, traseiras e ligação de profundidade
    for i in range(10):
        j = (i + 1) % 10
        t = np.linspace(0.0, 1.0, 26)
        ex = vx[i] + (vx[j] - vx[i]) * t
        ey = vy[i] + (vy[j] - vy[i]) * t
        for z_off in (-depth / 2.0, 0.0, depth / 2.0):
            pts.append(np.column_stack([ex, ey, np.full_like(ex, z_off)]))

        # Preenchimento radial até ao centro para dar volume sólido à estrela
        s = np.linspace(0.15, 0.95, 10)
        for sv in s:
            pts.append(np.column_stack([ex * sv, ey * sv, np.zeros_like(ex)]))

    all_pts = np.vstack(pts) + np.array(center, dtype=np.float32)
    cols = np.tile(np.array(color, dtype=np.float32), (len(all_pts), 1))
    return all_pts, cols


def build_scene():
    """Constrói todos os elementos 3D da cena com tempos de revelação e cintilação."""
    rng = np.random.default_rng(123)
    # Tuplo: (pts, colors, start_t, end_t, twinkle_freq, twinkle_phase)
    parts = []

    # 1. Estrelas distantes no céu
    n_stars = 500
    star_pts = np.column_stack([
        rng.uniform(-19.0, 19.0, n_stars),
        rng.uniform(-3.5, 15.0, n_stars),
        rng.uniform(-19.0, 19.0, n_stars),
    ])
    star_cols = np.tile(np.array([210, 228, 255], dtype=np.float32), (n_stars, 1))
    parts.append((star_pts, star_cols, 0.00, 0.16, 2.2, 0.0))

    # 2. Base circular de neve/gelo
    n_base = 1800
    r_base = np.sqrt(rng.uniform(0.0, 1.0, n_base)) * 4.3
    ang_base = rng.uniform(0.0, 2.0 * np.pi, n_base)
    base_pts = np.column_stack([
        r_base * np.cos(ang_base),
        np.full(n_base, -2.4),
        r_base * np.sin(ang_base),
    ])
    base_cols = np.tile(np.array([105, 130, 155], dtype=np.float32), (n_base, 1))
    parts.append((base_pts, base_cols, 0.06, 0.25, 0.0, 0.0))

    # 2b. Anel luminoso na borda da base
    n_ring = 360
    ang_ring = np.linspace(0.0, 2.0 * np.pi, n_ring, endpoint=False)
    ring_pts = np.column_stack([
        4.28 * np.cos(ang_ring),
        np.full(n_ring, -2.36),
        4.28 * np.sin(ang_ring),
    ])
    ring_cols = np.zeros((n_ring, 3), dtype=np.float32)
    ring_cols[0::2] = [255, 200, 75]
    ring_cols[1::2] = [90, 205, 255]
    parts.append((ring_pts, ring_cols, 0.18, 0.34, 3.5, 1.1))

    # 3. Tronco
    n_trunk = 550
    h_trunk = rng.uniform(-2.4, -1.5, n_trunk)
    a_trunk = rng.uniform(0.0, 2.0 * np.pi, n_trunk)
    r_trunk = rng.uniform(0.0, 0.45, n_trunk)
    trunk_pts = np.column_stack([
        r_trunk * np.cos(a_trunk),
        h_trunk,
        r_trunk * np.sin(a_trunk),
    ])
    trunk_cols = np.tile(np.array([128, 76, 42], dtype=np.float32), (n_trunk, 1))
    parts.append((trunk_pts, trunk_cols, 0.14, 0.28, 0.0, 0.0))

    # 4. Árvore cónica em camadas com paleta rica de verdes
    n_tree = 7200
    t_h = rng.uniform(0.0, 1.0, n_tree) ** 0.85
    y_tree = -1.5 + t_h * 5.6
    max_r = (1.0 - t_h) * 2.60 + 0.08
    tier_wave = 0.84 + 0.16 * np.sin(t_h * 30.0)
    r_frac = np.sqrt(rng.uniform(0.25, 1.0, n_tree))
    r_tree = max_r * tier_wave * r_frac
    ang_tree = rng.uniform(0.0, 2.0 * np.pi, n_tree)

    tree_pts = np.column_stack([
        r_tree * np.cos(ang_tree),
        y_tree,
        r_tree * np.sin(ang_tree),
    ])

    # Pontas exteriores mais claras e interior verde-pinheiro profundo
    r_col = 18.0 + r_frac * 45.0 + rng.uniform(-8.0, 8.0, n_tree)
    g_col = 95.0 + r_frac * 105.0 + rng.uniform(-15.0, 15.0, n_tree)
    b_col = 35.0 + r_frac * 40.0 + rng.uniform(-8.0, 8.0, n_tree)
    tree_cols = np.clip(np.column_stack([r_col, g_col, b_col]), 0, 255).astype(np.float32)

    tree_start = 0.20 + t_h * 0.42
    tree_end = np.minimum(1.0, tree_start + 0.08)
    parts.append((tree_pts, tree_cols, tree_start, tree_end, 0.0, 0.0))

    # 5. Guirlanda dourada/vermelha em espiral
    n_garland = 1050
    s_g = np.linspace(0.03, 0.96, n_garland)
    y_g = -1.5 + s_g * 5.45
    r_g = ((1.0 - s_g) * 2.60 + 0.12) * 1.03
    ang_g = s_g * 2.0 * np.pi * 6.5
    garland_pts = np.column_stack([
        r_g * np.cos(ang_g),
        y_g,
        r_g * np.sin(ang_g),
    ])
    garland_cols = np.zeros((n_garland, 3), dtype=np.float32)
    garland_cols[:] = [255, 205, 65]
    garland_cols[0::4] = [255, 85, 85]
    parts.append((garland_pts, garland_cols, 0.52, 0.78, 3.0, 0.5))

    # 6. Bolas / luzes coloridas a piscar na árvore
    ornament_specs = [
        (0.18, 0.3, [255, 60, 80], 4.2, 0.0),
        (0.26, -1.9, [65, 185, 255], 3.6, 1.2),
        (0.35, 1.8, [255, 225, 75], 4.8, 2.4),
        (0.44, -0.7, [255, 95, 205], 3.9, 0.8),
        (0.54, 2.6, [85, 250, 175], 4.4, 1.9),
        (0.63, -2.3, [255, 135, 55], 3.7, 3.1),
        (0.73, 0.8, [95, 175, 255], 4.6, 0.4),
        (0.83, -1.1, [255, 75, 95], 4.1, 2.7),
    ]
    for idx, (h_frac, angle, col, freq, phase) in enumerate(ornament_specs):
        yy = -1.5 + h_frac * 5.5
        rr = ((1.0 - h_frac) * 2.60 + 0.10) * 0.97
        center = (rr * math.cos(angle), yy, rr * math.sin(angle))
        s_pts, s_cols = sphere_points(center, 0.16, col, n_pts=180, seed=100 + idx)
        parts.append((s_pts, s_cols, 0.60 + idx * 0.025, 0.76 + idx * 0.025, freq, phase))

    # 7. Estrela 3D de 5 pontas no topo
    star_top_pts, star_top_cols = star_3d_points((0.0, 4.45, 0.0), r_outer=0.52, r_inner=0.21, depth=0.16)
    parts.append((star_top_pts, star_top_cols, 0.70, 0.88, 5.0, 0.0))

    # 8. Caixas de presentes com fitas e laços à volta da base
    gifts = [
        ((-1.50, -2.04, 1.40), (0.76, 0.70, 0.76), [225, 50, 65], [255, 220, 90]),
        ((1.60, -2.09, 1.15), (0.68, 0.60, 0.68), [55, 145, 235], [245, 245, 255]),
        ((0.22, -2.11, 2.02), (0.58, 0.56, 0.58), [235, 175, 50], [220, 50, 70]),
        ((-1.85, -2.11, -1.00), (0.64, 0.58, 0.64), [155, 85, 225], [255, 215, 85]),
        ((1.35, -2.12, -1.45), (0.60, 0.54, 0.60), [45, 185, 130], [255, 95, 110]),
    ]
    for idx, (g_center, g_size, g_col, r_col) in enumerate(gifts):
        gp, gc = build_gift_with_ribbon(g_center, g_size, g_col, r_col)
        parts.append((gp, gc, 0.74 + idx * 0.035, 0.94 + idx * 0.035, 0.0, 0.0))

    return parts


def make_snow(n_snow=240, seed=99):
    """Inicializa partículas de neve a cair."""
    rng = np.random.default_rng(seed)
    x = rng.uniform(-8.5, 8.5, n_snow).astype(np.float32)
    y = rng.uniform(-2.4, 8.5, n_snow).astype(np.float32)
    z = rng.uniform(-6.5, 6.5, n_snow).astype(np.float32)
    speed = rng.uniform(0.75, 1.75, n_snow).astype(np.float32)
    drift = rng.uniform(0.0, 2.0 * np.pi, n_snow).astype(np.float32)
    return x, y, z, speed, drift


def render_frame(parts, snow_data, progress, elapsed, yaw, cols, rows):
    """Projeta pontos visíveis e neve para uma grelha ANSI com Z-buffer."""
    z_buffer = np.full((rows, cols), np.inf, dtype=np.float32)
    char_grid = np.full((rows, cols), " ", dtype="<U1")
    color_grid = np.zeros((rows, cols, 3), dtype=np.uint8)

    cos_y = math.cos(yaw)
    sin_y = math.sin(yaw)
    rot_y = np.array([
        [cos_y, 0.0, sin_y],
        [0.0, 1.0, 0.0],
        [-sin_y, 0.0, cos_y],
    ], dtype=np.float32)

    cam_dist = 9.6
    fov = 1.35
    aspect = (cols / max(rows, 1)) * 0.52

    # Monta lista de camadas incluindo neve dinâmica
    render_layers = list(parts)
    if progress > 0.12:
        sx0, sy0, sz0, s_speed, s_drift = snow_data
        snow_y = -2.4 + ((sy0 - s_speed * elapsed + 2.4) % 10.9)
        snow_x = sx0 + 0.28 * np.sin(elapsed * 1.4 + s_drift)
        snow_pts = np.column_stack([snow_x, snow_y, sz0])
        snow_cols = np.tile(np.array([235, 245, 255], dtype=np.float32), (len(snow_x), 1))
        render_layers.append((snow_pts, snow_cols, 0.12, 0.30, 0.0, 0.0))

    for pts, base_cols, t0, t1, tw_freq, tw_phase in render_layers:
        if np.isscalar(t0):
            if progress <= t0:
                continue
            local_p = np.clip((progress - t0) / max(t1 - t0, 1e-5), 0.0, 1.0)
            active_pts = pts
            active_cols = base_cols
            scale_factor = 0.25 + 0.75 * local_p
        else:
            local_p = np.clip((progress - t0) / np.maximum(t1 - t0, 1e-5), 0.0, 1.0)
            mask = local_p > 0.0
            if not np.any(mask):
                continue
            active_pts = pts[mask]
            active_cols = base_cols[mask]
            scale_factor = 1.0

        v = (active_pts * scale_factor) @ rot_y.T
        v[:, 1] -= 0.45
        z = v[:, 2] + cam_dist

        valid = z > 0.4
        if not np.any(valid):
            continue

        v = v[valid]
        z = z[valid]
        c = active_cols[valid]

        px = (v[:, 0] * fov) / (z * aspect)
        py = (v[:, 1] * fov) / z

        in_view = (px >= -1.0) & (px <= 1.0) & (py >= -1.0) & (py <= 1.0)
        if not np.any(in_view):
            continue

        px = px[in_view]
        py = py[in_view]
        z = z[in_view]
        c = c[in_view]

        col_idx = np.clip(((px + 1.0) * 0.5 * (cols - 1)).astype(np.int32), 0, cols - 1)
        row_idx = np.clip(((1.0 - py) * 0.5 * (rows - 1)).astype(np.int32), 0, rows - 1)

        twinkle = 1.0
        if tw_freq > 0.0:
            twinkle = 0.72 + 0.33 * math.sin(elapsed * tw_freq + tw_phase)

        shade = np.clip((1.25 - (z - cam_dist + 3.0) * 0.06) * twinkle, 0.35, 1.35)
        lit_c = np.clip(c * shade[:, None], 0, 255).astype(np.uint8)
        char_idx = np.clip(((shade - 0.35) / 0.95) * (len(CHARS) - 1), 0, len(CHARS) - 1).astype(np.int32)
        ch_arr = CHARS[char_idx]

        order = np.argsort(-z)
        row_idx = row_idx[order]
        col_idx = col_idx[order]
        z = z[order]
        lit_c = lit_c[order]
        ch_arr = ch_arr[order]

        for r, cl, zz, rgb, ch in zip(row_idx, col_idx, z, lit_c, ch_arr):
            if zz < z_buffer[r, cl]:
                z_buffer[r, cl] = zz
                char_grid[r, cl] = ch
                color_grid[r, cl] = rgb

    lines = []
    for r in range(rows):
        row_chars = char_grid[r]
        row_cols = color_grid[r]
        buf = []
        prev_rgb = None
        for cl in range(cols):
            ch = row_chars[cl]
            if ch == " ":
                buf.append(" ")
                prev_rgb = None
                continue
            rgb = (int(row_cols[cl, 0]), int(row_cols[cl, 1]), int(row_cols[cl, 2]))
            if rgb != prev_rgb:
                buf.append(f"\033[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m")
                prev_rgb = rgb
            buf.append(ch)
        buf.append("\033[0m")
        lines.append("".join(buf))

    return "\033[H" + "\n".join(lines)


def start_audio(audio_path):
    """Inicia reprodução de áudio em segundo plano se disponível."""
    if not audio_path or not os.path.exists(audio_path):
        return None
    if shutil.which("mpv"):
        return subprocess.Popen(
            ["mpv", "--no-video", "--really-quiet", audio_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    if shutil.which("ffplay"):
        return subprocess.Popen(
            ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", audio_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    return None


def main():
    parser = argparse.ArgumentParser(description="Árvore de Natal 3D em ASCII/ANSI no terminal")
    parser.add_argument("--audio", type=str, default=None, help="Caminho para ficheiro de música (mp3/ogg/wav)")
    parser.add_argument("--fps", type=float, default=24.0, help="Frames por segundo")
    parser.add_argument("--grow-seconds", type=float, default=6.0, help="Duração da fase de crescimento")
    args = parser.parse_args()

    parts = build_scene()
    snow_data = make_snow()
    audio_proc = start_audio(args.audio)

    sys.stdout.write("\033[2J\033[?25l")
    sys.stdout.flush()

    start_time = time.monotonic()
    frame_interval = 1.0 / max(args.fps, 1.0)

    try:
        while True:
            t0 = time.monotonic()
            elapsed = t0 - start_time
            progress = min(1.0, elapsed / max(args.grow_seconds, 0.5))
            yaw = elapsed * 0.65

            term_size = shutil.get_terminal_size((120, 40))
            cols = max(40, term_size.columns)
            rows = max(15, term_size.lines - 1)

            frame = render_frame(parts, snow_data, progress, elapsed, yaw, cols, rows)
            sys.stdout.write(frame)
            sys.stdout.flush()

            dt = time.monotonic() - t0
            if dt < frame_interval:
                time.sleep(frame_interval - dt)
    except KeyboardInterrupt:
        pass
    finally:
        if audio_proc and audio_proc.poll() is None:
            audio_proc.terminate()
        sys.stdout.write("\033[0m\033[?25h\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()