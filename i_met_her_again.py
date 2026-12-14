"""'I Met Her Again' — Stardust rose & Hinglish poetry."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pygame
from PIL import Image, ImageFilter

# -------- POETIC REEL SETTINGS --------
BG_COLOR = (7, 5, 13)
QUOTE_1 = "Wo aaye the mera dard naapne..."
QUOTE_2 = "...dekh ke mujhko hasta hua, laut gaye."
WHISPER = "— Main phool dekh ke hi khush hoon."

W, H = 1440, 2560
FPS = 60
OUTPUT_SEC = 16.6
CYCLE_SEC = 25.5
MAX_PARTICLES = 15500

BASE_DIR = Path(__file__).resolve().parent
ART_REF_PATH = BASE_DIR / "rose_hand_ref.png"
THEMES = (
    "Blush Rose & Gold",
    "Crimson & Moonlight",
    "Celestial Lavender",
)


def _ease_out_cubic(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return 1.0 - (1.0 - u) ** 3


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 <= edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _load_serif_italic(size: int) -> pygame.font.Font:
    fonts = ("georgia", "timesnewroman", "garamond", "serif")
    for name in fonts:
        path = pygame.font.match_font(name, italic=True)
        if path:
            return pygame.font.Font(path, size)
    return pygame.font.SysFont("georgia", size, italic=True)


def _extract_stardust_particles() -> dict[str, np.ndarray]:
    """Extract Sobel stardust targets from ink rose art."""
    if not ART_REF_PATH.exists():
        raise FileNotFoundError(f"Missing art: {ART_REF_PATH}")

    raw = Image.open(ART_REF_PATH).convert("L")
    rw, rh = raw.size
    crop_box = (
        int(rw * 0.22),
        int(rh * 0.16),
        int(rw * 0.78),
        int(rh * 0.87),
    )
    cropped = raw.crop(crop_box)

    # Fit cleanly inside IG safe area (y in [615, 1935])
    target_h = 1320
    aspect = cropped.width / max(1, cropped.height)
    target_w = int(round(target_h * aspect))
    resized = cropped.resize(
        (target_w, target_h), Image.Resampling.LANCZOS
    )

    arr = np.asarray(resized, dtype=np.float32) / 255.0
    padded = np.pad(arr, 1, mode="edge")
    gx = (
        -padded[:-2, :-2] + padded[:-2, 2:]
        - 2.0 * padded[1:-1, :-2] + 2.0 * padded[1:-1, 2:]
        - padded[2:, :-2] + padded[2:, 2:]
    )
    gy = (
        -padded[:-2, :-2] - 2.0 * padded[:-2, 1:-1]
        - padded[:-2, 2:]
        + padded[2:, :-2] + 2.0 * padded[2:, 1:-1]
        + padded[2:, 2:]
    )
    grad = np.hypot(gx, gy) / 4.0
    edge_score = np.clip(0.58 * grad + 0.52 * arr, 0.0, 1.0)
    edge_score[edge_score < 0.11] = 0.0

    # Sample stardust points weighted by petal contours
    ys, xs = np.where(edge_score > 0.11)
    weights = edge_score[ys, xs] ** 1.35
    weights /= np.sum(weights)

    rng = np.random.default_rng(7711)
    n_pts = min(MAX_PARTICLES, len(xs))
    chosen = rng.choice(
        len(xs), size=n_pts, replace=False, p=weights
    )

    sy_local = ys[chosen].astype(np.float32)
    sx_local = xs[chosen].astype(np.float32)
    raw_bright = np.clip(
        edge_score[ys[chosen], xs[chosen]], 0.18, 1.0
    ).astype(np.float32)

    # Draw brighter petal highlights last
    order = np.argsort(raw_bright)
    sy_local = sy_local[order]
    sx_local = sx_local[order]
    raw_bright = raw_bright[order]

    x_off = (W - target_w) * 0.5 + 16.0
    y_off = 615.0
    jx = rng.uniform(-0.45, 0.45, size=n_pts).astype(np.float32)
    jy = rng.uniform(-0.45, 0.45, size=n_pts).astype(np.float32)
    tx = sx_local + x_off + jx
    ty = sy_local + y_off + jy

    # Zones: 0 = Rose Blossom, 1 = Leaves/Stem, 2 = Hand
    y_rel = sy_local / float(target_h)
    x_rel = sx_local / float(target_w)
    role = np.full(n_pts, 2, dtype=np.int32)
    is_blossom = (y_rel < 0.345) | (
        (y_rel < 0.39) & (x_rel > 0.35) & (x_rel < 0.78)
    )
    is_leaf = (
        (~is_blossom)
        & (y_rel < 0.62)
        & (x_rel < 0.56)
        & ((y_rel < 0.52) | (x_rel < 0.43))
    )
    role[is_leaf] = 1
    role[is_blossom] = 0

    # Scatter origins across midnight sky
    angles = rng.uniform(0.0, math.tau, size=n_pts).astype(
        np.float32
    )
    radii = (
        rng.uniform(0.24, 1.0, size=n_pts) ** 0.65 * 1080.0
    ).astype(np.float32)
    sx = np.clip(
        W * 0.5 + np.cos(angles) * radii * 0.90, 24.0, W - 24.0
    ).astype(np.float32)
    sy = np.clip(
        H * 0.50 + np.sin(angles) * radii * 1.15, 240.0, H - 260.0
    ).astype(np.float32)

    # Organic convergence wave from rose petals outward
    rose_cx, rose_cy = float(W * 0.50), 845.0
    dist_n = np.clip(
        np.hypot(tx - rose_cx, ty - rose_cy) / 1180.0, 0.0, 1.0
    )
    jit = rng.uniform(0.0, 0.36, size=n_pts).astype(np.float32)
    delay = np.clip(dist_n * 0.42 + jit, 0.0, 0.78).astype(
        np.float32
    )
    signs = rng.choice([-1.0, 1.0], size=n_pts).astype(np.float32)
    swirl = signs * rng.uniform(0.6, 1.8, size=n_pts).astype(
        np.float32
    )

    return {
        "tx": tx,
        "ty": ty,
        "sx": sx,
        "sy": sy,
        "bright": raw_bright,
        "role": role,
        "delay": delay,
        "swirl": swirl,
        "twinkle_phase": rng.uniform(0.0, math.tau, size=n_pts).astype(np.float32),
        "twinkle_speed": rng.uniform(1.6, 4.4, size=n_pts).astype(np.float32),
        "is_star": (rng.random(n_pts) < 0.14) & (raw_bright > 0.45),
        "sway_phase": rng.uniform(0.0, math.tau, size=n_pts).astype(np.float32),
    }


class MetHerAgainScene:
    """High-speed 2K stardust & atmosphere renderer for 'I Met Her Again'."""

    def __init__(self) -> None:
        self._theme_idx = 0
        self._data = _extract_stardust_particles()
        self._n = len(self._data["tx"])

        self._quote_font = _load_serif_italic(56)
        self._whisper_font = _load_serif_italic(40)
        self._text_cache: dict[tuple[int, str, tuple[int, int, int], tuple[int, int, int]], tuple[pygame.Surface, pygame.Surface]] = {}

        # Pre-allocate vectorized RGB frame buffer & bloom surfaces (strictly opaque RGB!)
        self._base_bg = np.zeros((H, W, 3), dtype=np.uint8)
        self._buf = np.empty((H, W, 3), dtype=np.uint8)
        self._part_surf = pygame.Surface((W, H))
        self._bloom_small = pygame.Surface((W // 4, H // 4))
        self._bloom_full = pygame.Surface((W, H))

        # Pre-compute theme color palettes per particle
        self._theme_colors = self._build_theme_colors()

        # Monsoon rain particles (150 cool silver-blue streaks falling down-left)
        rng = np.random.default_rng(2027)
        self._rain = [
            (
                float(rng.uniform(0, W + 260)),
                float(rng.uniform(0, H)),
                float(rng.uniform(620.0, 980.0)),
                float(rng.uniform(28.0, 56.0)),
                float(rng.uniform(0.45, 1.0)),
            )
            for _ in range(150)
        ]

        # Golden healed fireflies (185 meandering warm glowing orbs)
        self._fireflies = [
            (
                float(rng.uniform(70, W - 70)),
                float(rng.uniform(260, H - 320)),
                float(rng.uniform(26.0, 64.0)),   # upward drift speed
                float(rng.uniform(20.0, 54.0)),   # horizontal wander amp
                float(rng.uniform(0.0, math.tau)),
                float(rng.uniform(1.6, 3.8)),     # glow pulse speed
                float(rng.uniform(2.4, 5.0)),     # radius
            )
            for _ in range(185)
        ]

        # Floating luminous rose petals emerging during the plot twist
        self._petals = [
            (
                float(rng.uniform(360, 1080)),
                float(rng.uniform(520, 1120)),
                float(rng.uniform(22.0, 48.0)),   # drift speed
                float(rng.uniform(-28.0, 32.0)),  # horizontal drift
                float(rng.uniform(0.0, math.tau)),
                float(rng.uniform(6.0, 11.0)),    # petal length
            )
            for _ in range(34)
        ]

        # Background faint starfield (fixed ambient sky stars)
        self._bg_stars = [
            (
                int(rng.uniform(18, W - 18)),
                int(rng.uniform(220, H - 240)),
                float(rng.uniform(0.0, math.tau)),
                float(rng.uniform(0.8, 2.2)),
                float(rng.uniform(0.28, 0.78)),
            )
            for _ in range(155)
        ]

        # Top subtle glint highlights (pre-selected brightest rose blossom stars)
        star_idxs = np.where((self._data["role"] == 0) & (self._data["bright"] > 0.65))[0]
        if len(star_idxs) > 48:
            star_idxs = star_idxs[:: max(1, len(star_idxs) // 48)][:48]
        self._rose_glints = star_idxs

    def _build_theme_colors(self) -> list[np.ndarray]:
        """Pre-compute (N, 3) float32 colors for each theme cleanly."""
        role = self._data["role"]
        bright = self._data["bright"][..., None]
        rng = np.random.default_rng(99)
        mix = rng.uniform(0.0, 1.0, size=(self._n, 1)).astype(np.float32)

        palettes = [
            # Theme 0: Blush Rose & Gold (@coded.by.adri signature)
            {
                0: (np.array([1.00, 0.56, 0.72]), np.array([1.00, 0.85, 0.91])),  # Blossom: coral rose -> pastel blush
                1: (np.array([0.58, 0.86, 0.74]), np.array([0.85, 0.96, 0.90])),  # Leaves: misty sage-silver
                2: (np.array([0.84, 0.78, 0.96]), np.array([1.00, 0.97, 1.00])),  # Hand: lavender ivory -> pure white
            },
            # Theme 1: Crimson & Moonlight
            {
                0: (np.array([1.00, 0.28, 0.45]), np.array([1.00, 0.78, 0.84])),
                1: (np.array([0.65, 0.78, 0.88]), np.array([0.90, 0.95, 1.00])),
                2: (np.array([0.78, 0.86, 0.98]), np.array([0.98, 0.99, 1.00])),
            },
            # Theme 2: Celestial Lavender
            {
                0: (np.array([0.76, 0.52, 1.00]), np.array([0.98, 0.84, 1.00])),
                1: (np.array([0.55, 0.86, 0.94]), np.array([0.84, 0.97, 1.00])),
                2: (np.array([0.94, 0.86, 0.98]), np.array([1.00, 0.98, 1.00])),
            },
        ]

        out: list[np.ndarray] = []
        for pal in palettes:
            col = np.zeros((self._n, 3), dtype=np.float32)
            for r_id, (c0, c1) in pal.items():
                mask = role == r_id
                blend = c0[None, :] * (1.0 - mix[mask]) + c1[None, :] * mix[mask]
                col[mask] = blend * (0.42 + 0.58 * bright[mask])
            out.append(col)
        return out

    @property
    def theme_name(self) -> str:
        return THEMES[self._theme_idx]

    def cycle_theme(self) -> None:
        self._theme_idx = (self._theme_idx + 1) % len(THEMES)

    def phase_name(self, out_t: float) -> str:
        c = out_t % OUTPUT_SEC
        if c < 3.5:
            return "Sawan Rain & Stardust Swarm"
        if c < 6.0:
            return "Rose Blossom Crystallizing"
        if c < 11.6:
            return "Healed Smile & Golden Fireflies"
        return "Phool Dekh Ke Hi Khush Hoon"

    def _draw_background_sky(self, target: pygame.Surface, t: float, c: float) -> None:
        # Ambient subtle starry sky
        for sx, sy, ph, sp, amp in self._bg_stars:
            tw = (0.5 + 0.5 * math.sin(t * sp + ph)) * amp
            v = int(200 * tw)
            col = (min(255, int(v * 0.92)), min(255, int(v * 0.86)), min(255, v))
            target.set_at((sx, sy), col)

        # Delicate crescent moon fading in smoothly in upper-right once healed (out_t >= 6.2s)
        moon_alpha = _smoothstep(6.2, 8.6, c) * (1.0 - _smoothstep(OUTPUT_SEC - 0.65, OUTPUT_SEC, c))
        if moon_alpha > 0.02:
            mx, my, mr = 1195, 635, 40
            m_surf = pygame.Surface((mr * 5, mr * 5))
            m_surf.fill((0, 0, 0))
            center = (mr * 5 // 2, mr * 5 // 2)
            # Soft multi-ring radial moonlight aura (zero hard edge)
            for ring_i in range(6, 0, -1):
                rr = int(mr * (1.0 + ring_i * 0.24))
                falloff = ((7 - ring_i) / 6.0) ** 2 * 0.14 * moon_alpha
                pygame.draw.circle(
                    m_surf,
                    (int(255 * falloff), int(215 * falloff), int(148 * falloff)),
                    center,
                    rr,
                )
            disc_c = (
                int(255 * moon_alpha),
                int(236 * moon_alpha),
                int(200 * moon_alpha),
            )
            pygame.draw.circle(m_surf, disc_c, center, mr)
            pygame.draw.circle(m_surf, (0, 0, 0), (center[0] - 15, center[1] - 11), int(mr * 0.90))
            target.blit(m_surf, (mx - center[0], my - center[1]), special_flags=pygame.BLEND_RGB_ADD)

        # Midnight monsoon rain during Phase 1 -> fading out smoothly during plot twist (5.4s..7.0s)
        rain_alpha = (1.0 - _smoothstep(5.4, 7.0, c)) * _smoothstep(0.0, 0.35, c)
        if rain_alpha > 0.02:
            for x0, y0, spd, length, amp in self._rain:
                ry = (y0 + t * spd) % (H + 90) - 45
                rx = (x0 - t * spd * 0.22) % (W + 220) - 70
                dx = -length * 0.22
                dy = length
                bright = amp * rain_alpha * 0.72
                col = (
                    min(255, int(145 * bright)),
                    min(255, int(165 * bright)),
                    min(255, int(235 * bright)),
                )
                pygame.draw.aaline(target, col, (rx, ry), (rx + dx, ry + dy))

    def _draw_stardust(self, target: pygame.Surface, t: float, c: float) -> None:
        d = self._data
        tx, ty = d["tx"], d["ty"]
        sx, sy = d["sx"], d["sy"]

        # Map convergence timeline: out_t in [0.15 .. 5.4]
        swarm_prog = (c - 0.15) / 5.25
        delay = d["delay"]
        local_p = np.clip((swarm_prog - delay * 0.50) / 0.50, 0.0, 1.0)
        # Cubic ease-out per particle
        eased = 1.0 - (1.0 - local_p) ** 3

        # Organic spiral swirl before locking cleanly
        swirl_rad = (1.0 - eased) * np.sin(local_p * math.pi) * 165.0 * d["swirl"]
        vx = tx - sx
        vy = ty - sy
        norm = np.maximum(1.0, np.hypot(vx, vy))
        px = sx + vx * eased - (vy / norm) * swirl_rad
        py = sy + vy * eased + (vx / norm) * swirl_rad

        # Ambient starry drift before arrival + delicate alive breeze on locked petals/leaves
        pre_drift = (1.0 - eased) * 14.0
        px = px + np.sin(t * 0.85 + d["sway_phase"]) * pre_drift
        py = py + np.cos(t * 0.72 + d["sway_phase"]) * pre_drift

        locked_weight = np.clip((eased - 0.85) / 0.15, 0.0, 1.0)
        breeze = locked_weight * np.where(d["role"] == 0, 2.2, np.where(d["role"] == 1, 1.4, 0.5))
        px = px + np.sin(t * 1.45 + d["sway_phase"]) * breeze
        py = py + np.cos(t * 1.15 + d["sway_phase"] * 1.3) * (breeze * 0.65)

        # Twinkle modulation + golden-rose bloom wave during healed smile (out_t >= 6.0s)
        tw = 0.70 + 0.30 * np.sin(t * d["twinkle_speed"] + d["twinkle_phase"])
        bloom_wave = 0.0
        if c >= 6.0:
            dist_from_rose = np.hypot(tx - 720.0, ty - 845.0)
            wave_r = (c - 6.0) * 380.0
            bloom_wave = np.exp(-((dist_from_rose - wave_r) / 115.0) ** 2) * 0.65 * max(0.0, 1.0 - (c - 6.0) / 5.0)

        base_cols = self._theme_colors[self._theme_idx]
        intensity = np.clip(tw + bloom_wave + np.where(eased < 0.99, 0.15 * np.sin(local_p * math.pi), 0.0), 0.15, 1.35)
        cols = np.clip(base_cols * intensity[:, None] * 255.0, 0.0, 255.0).astype(np.uint8)

        # Warm golden tint whisper during plot-twist wave on the rose blossom
        if c >= 6.0 and self._theme_idx == 0:
            warm_blend = _smoothstep(6.0, 8.8, c) * 0.22
            gold_tint = np.array([255.0, 214.0, 150.0], dtype=np.float32)
            blossom_m = d["role"] == 0
            cols_f = cols.astype(np.float32)
            cols_f[blossom_m] = cols_f[blossom_m] * (1.0 - warm_blend) + gold_tint * (warm_blend * d["bright"][blossom_m, None])
            cols = np.clip(cols_f, 0.0, 255.0).astype(np.uint8)

        # Vectorized NumPy splat onto background buffer
        np.copyto(self._buf, self._base_bg)
        ix = np.clip(np.rint(px).astype(np.int32), 2, W - 3)
        iy = np.clip(np.rint(py).astype(np.int32), 2, H - 3)

        # Soft halo cross for bright/star particles, then crisp core on top
        star_m = d["is_star"]
        sub_cols = (cols[star_m].astype(np.uint16) // 2).astype(np.uint8)
        sx_i, sy_i = ix[star_m], iy[star_m]
        self._buf[sy_i - 1, sx_i] = np.maximum(self._buf[sy_i - 1, sx_i], sub_cols)
        self._buf[sy_i + 1, sx_i] = np.maximum(self._buf[sy_i + 1, sx_i], sub_cols)
        self._buf[sy_i, sx_i - 1] = np.maximum(self._buf[sy_i, sx_i - 1], sub_cols)
        self._buf[sy_i, sx_i + 1] = np.maximum(self._buf[sy_i, sx_i + 1], sub_cols)

        self._buf[iy, ix] = cols
        # Micro-dot thickness for bright focal lines so line-art stays luminous at 2K
        bright_m = d["bright"] > 0.54
        bx, by = ix[bright_m], iy[bright_m]
        b_col = (cols[bright_m].astype(np.uint16) * 2 // 3).astype(np.uint8)
        self._buf[by, bx + 1] = np.maximum(self._buf[by, bx + 1], b_col)
        self._buf[by + 1, bx] = np.maximum(self._buf[by + 1, bx], b_col)

        pygame.surfarray.blit_array(self._part_surf, np.transpose(self._buf, (1, 0, 2)))
        target.blit(self._part_surf, (0, 0), special_flags=pygame.BLEND_RGB_MAX)

        # Silky fast stardust aura bloom (downscale -> upscale additive blend)
        pygame.transform.smoothscale(self._part_surf, (W // 4, H // 4), self._bloom_small)
        pygame.transform.smoothscale(self._bloom_small, (W, H), self._bloom_full)
        target.blit(self._bloom_full, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

        # Crisp 4-point star sparkles on brightest rose-petal tips once converged
        glint_vis = _smoothstep(3.2, 5.6, c)
        if glint_vis > 0.05:
            for idx in self._rose_glints:
                gx = int(px[idx])
                gy = int(py[idx])
                pulse = (0.5 + 0.5 * math.sin(t * 2.8 + float(d["twinkle_phase"][idx]))) ** 2
                arm = int(round((3.5 + 9.0 * pulse) * glint_vis))
                if arm >= 2:
                    gcol = (
                        min(255, int(255 * (0.45 + 0.55 * pulse) * glint_vis)),
                        min(255, int(225 * (0.45 + 0.55 * pulse) * glint_vis)),
                        min(255, int(242 * (0.45 + 0.55 * pulse) * glint_vis)),
                    )
                    pygame.draw.line(target, gcol, (gx - arm, gy), (gx + arm, gy), 1)
                    pygame.draw.line(target, gcol, (gx, gy - arm), (gx, gy + arm), 1)

    def _draw_fireflies_and_petals(self, target: pygame.Surface, t: float, c: float) -> None:
        # Healed golden fireflies & drifting petals bloom alive cleanly during plot twist (out_t >= 5.6s)
        warm_vis = _smoothstep(5.6, 8.4, c)
        if warm_vis <= 0.02:
            return

        # Drifting luminous rose petals gently rising from the rose
        for x0, y0, spd, vx, ph, plen in self._petals:
            age = ((t * 0.45 + ph) % 4.5) / 4.5
            px = x0 + vx * age * 3.0 + 20.0 * math.sin(t * 1.1 + ph)
            py = y0 - spd * age * 3.2
            p_alpha = math.sin(age * math.pi) * warm_vis
            if p_alpha < 0.08:
                continue
            psize = int(plen * 2 + 4)
            p_surf = pygame.Surface((psize * 2, psize * 2))
            p_surf.fill((0, 0, 0))
            col = (
                int(255 * p_alpha * 0.85),
                int(165 * p_alpha * 0.85),
                int(190 * p_alpha * 0.85),
            )
            rect = pygame.Rect(psize - int(plen), psize - int(plen * 0.48), int(plen * 2), int(plen * 0.96))
            pygame.draw.ellipse(p_surf, col, rect)
            rot = pygame.transform.rotate(p_surf, (t * 26.0 + ph * 40.0) % 360.0)
            target.blit(rot, (int(px) - rot.get_width() // 2, int(py) - rot.get_height() // 2), special_flags=pygame.BLEND_RGB_ADD)

        # Warm golden fireflies with soft multi-step radial bokeh halos
        for x0, y0, spd, amp_x, ph, p_spd, rad in self._fireflies:
            fy = 260.0 + ((y0 - 260.0 - t * spd * 0.55) % (H - 580.0))
            fx = (x0 + amp_x * math.sin(t * 0.85 + ph)) % W
            pulse = (0.5 + 0.5 * math.sin(t * p_spd + ph)) ** 1.4
            alpha = (0.28 + 0.72 * pulse) * warm_vis
            r_glow = max(5, int(round(rad * (3.2 + 2.2 * pulse))))
            f_surf = pygame.Surface((r_glow * 2 + 2, r_glow * 2 + 2))
            f_surf.fill((0, 0, 0))
            center = (r_glow + 1, r_glow + 1)
            for ring_i in range(4, 0, -1):
                rr = max(1, int(round(r_glow * ring_i / 4.0)))
                ring_w = ((5 - ring_i) / 4.0) ** 2 * 0.14 * alpha
                pygame.draw.circle(
                    f_surf,
                    (min(255, int(255 * ring_w)), min(255, int(195 * ring_w)), min(255, int(72 * ring_w))),
                    center,
                    rr,
                )
            core_col = (
                min(255, int(255 * alpha)),
                min(255, int(235 * alpha)),
                min(255, int(165 * alpha)),
            )
            pygame.draw.circle(f_surf, core_col, center, max(1, int(round(rad * 0.55))))
            target.blit(f_surf, (int(fx) - r_glow - 1, int(fy) - r_glow - 1), special_flags=pygame.BLEND_RGB_ADD)

    def _draw_typewriter_line(
        self,
        target: pygame.Surface,
        font: pygame.font.Font,
        full_text: str,
        start_t: float,
        end_t: float,
        c: float,
        y_pos: int,
        text_col: tuple[int, int, int],
        glow_col: tuple[int, int, int],
        alpha_mult: float = 1.0,
        show_cursor: bool = True,
    ) -> None:
        if c < start_t or alpha_mult <= 0.02:
            return
        prog = min(1.0, max(0.0, (c - start_t) / max(0.1, end_t - start_t)))
        n_chars = int(round(prog * len(full_text)))
        if n_chars <= 0:
            return
        visible = full_text[:n_chars]

        # Measure full string width so centered line never jitters left-right as chars appear
        full_w, full_h = font.size(full_text)
        x_left = (W - full_w) // 2

        q_alpha = round(alpha_mult * 20.0) / 20.0
        t_col = tuple(min(255, int(v * q_alpha)) for v in text_col)
        g_col = tuple(min(255, int(v * q_alpha)) for v in glow_col)

        pad = 16
        key = (id(font), visible, t_col, g_col)
        cached = self._text_cache.get(key)
        if cached is None:
            txt_surf = font.render(visible, True, t_col)
            glow_raw = font.render(visible, True, g_col, (0, 0, 0))
            gw, gh = glow_raw.get_size()
            halo_canvas = Image.new("RGB", (gw + pad * 2, gh + pad * 2), (0, 0, 0))
            glow_pil = Image.frombytes("RGB", (gw, gh), pygame.image.tobytes(glow_raw, "RGB"))
            halo_canvas.paste(glow_pil, (pad, pad))
            halo_blurred = halo_canvas.filter(ImageFilter.GaussianBlur(radius=6.0))
            halo_surf = pygame.image.frombytes(halo_blurred.tobytes(), halo_blurred.size, "RGB")
            if len(self._text_cache) > 256:
                self._text_cache.clear()
            self._text_cache[key] = (halo_surf, txt_surf)
        else:
            halo_surf, txt_surf = cached

        target.blit(halo_surf, (x_left - pad, y_pos - pad), special_flags=pygame.BLEND_RGB_ADD)
        target.blit(txt_surf, (x_left, y_pos))

        if show_cursor and prog < 1.0 and (int(c * 3.0) % 2 == 0):
            cur_x = x_left + txt_surf.get_width() + 5
            pygame.draw.line(target, t_col, (cur_x, y_pos + 10), (cur_x, y_pos + full_h - 10), 2)

    def _draw_quotes(self, target: pygame.Surface, c: float) -> None:
        # Line 1: Midnight sorrow setup
        self._draw_typewriter_line(
            target,
            self._quote_font,
            QUOTE_1,
            start_t=0.6,
            end_t=3.8,
            c=c,
            y_pos=325,
            text_col=(255, 232, 240),
            glow_col=(105, 42, 68),
        )
        # Line 2: Plot twist smile
        self._draw_typewriter_line(
            target,
            self._quote_font,
            QUOTE_2,
            start_t=6.0,
            end_t=10.2,
            c=c,
            y_pos=412,
            text_col=(255, 224, 186),
            glow_col=(115, 75, 32),
        )
        # Bottom Whisper: Shareable healed closure (safely above IG caption area)
        whisper_fade = _smoothstep(11.6, 12.8, c)
        if whisper_fade > 0.02:
            self._draw_typewriter_line(
                target,
                self._whisper_font,
                WHISPER,
                start_t=11.6,
                end_t=14.0,
                c=c,
                y_pos=2050,
                text_col=(242, 198, 214),
                glow_col=(85, 38, 56),
                alpha_mult=whisper_fade,
                show_cursor=False,
            )

    def render(
        self, out_t: float, target: pygame.Surface, fade_end: bool = True
    ) -> None:
        c = (out_t % OUTPUT_SEC) if fade_end else min(out_t, OUTPUT_SEC - 0.70)
        target.fill(BG_COLOR)

        self._draw_background_sky(target, out_t, c)
        self._draw_stardust(target, out_t, c)
        self._draw_fireflies_and_petals(target, out_t, c)
        self._draw_quotes(target, c)

        # Seamless 0.6s fade back to midnight sky at loop end
        if fade_end and c > OUTPUT_SEC - 0.60:
            fade = max(0.0, (OUTPUT_SEC - c) / 0.60)
            veil = pygame.Surface((W, H))
            veil.fill((int(255 * fade), int(255 * fade), int(255 * fade)))
            target.blit(veil, (0, 0), special_flags=pygame.BLEND_RGB_MULT)


def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((450, 800), pygame.RESIZABLE)
    pygame.display.set_caption("I Met Her Again — Fullscreen Stardust")
    canvas = pygame.Surface((W, H))
    scene = MetHerAgainScene()
    clock = pygame.time.Clock()

    t, paused, running = 0.0, False, True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif ev.key == pygame.K_SPACE:
                    paused = not paused
                elif ev.key == pygame.K_r:
                    t = 0.0
                elif ev.key == pygame.K_c:
                    scene.cycle_theme()

        if not paused:
            t += dt
        scene.render(t, canvas)
        win_w, win_h = screen.get_size()
        pygame.transform.smoothscale(canvas, (win_w, win_h), screen)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
