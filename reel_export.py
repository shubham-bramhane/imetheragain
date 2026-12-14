"""1080p / 2K / 4K @ 60 FPS Fullscreen Code -> Run Click -> Stardust Output Reel Studio."""

from __future__ import annotations

import argparse
import ctypes
import math
import os
import re
import subprocess
import time
from pathlib import Path

import pygame

import i_met_her_again as imha

# -------- FULLSCREEN CODE -> RUN -> OUTPUT -> SETUP OUTRO --------
SOURCE_FILE = Path(__file__).resolve().parent / "i_met_her_again.py"
REEL_W, REEL_H = imha.W, imha.H   # 1440 x 2560 native 2K vertical reel
TOTAL_SEC = imha.CYCLE_SEC        # 25.5s total duration
CLICK_AT = 4.95                   # Animated cursor clicks ▶ Run at 4.95s
TRANS_START = 5.25                # Silky IDE -> Output cross-fade starts
TRANS_END = 5.95                  # Pure fullscreen output takes over
OUT_START = 5.35                  # out_t = 0.0 reference inside stardust engine
OUTRO_START = 21.20               # Tools & Extensions Setup Card appears
OUTRO_FULL = 21.85                # Backdrop settled for clean Save/Share pause
FONT_SIZE = 32
TYPE_SPEED = 205.0
INITIAL_LINES = 10                # Start near quotes so poetic Hinglish lines type & stay visible
# ----------------------------------------------------------------

SETUP_ITEMS = (
    ("SOFTWARE / IDE", "VS Code  +  Antigravity AI", (245, 166, 200)),
    ("LANGUAGE", "Python 3.15", (255, 217, 125)),
    ("PYTHON PACKAGES", "pygame-ce  ·  numpy  ·  Pillow", (154, 230, 200)),
    ("VIDEO EXPORT", "FFmpeg (imageio-ffmpeg)  ·  2K 60 FPS", (247, 178, 153)),
    ("VS CODE EXTENSIONS", "Python  ·  Pylance  ·  Error Lens", (196, 181, 253)),
    ("THEME & FONTS", "Obsidian Dark  ·  Cascadia Mono  ·  Georgia", (246, 210, 139)),
)

BG_MIDNIGHT = imha.BG_COLOR       # (7, 5, 13)
CARD_BG = (14, 11, 24)            # #0E0B18 Obsidian Glass
CARD_LINE = (36, 29, 51)
CARD_PILL_BG = (30, 23, 46)
CARD_ACTIVE_BG = (27, 20, 43)
TERM_BG = (9, 7, 17)
BORDER_COL = (92, 60, 82)

COL_PEARL = (234, 228, 242)
COL_COMMENT = (117, 104, 144)
COL_STRING = (247, 178, 153)
COL_CTRL = (245, 166, 200)
COL_KW = (246, 210, 139)
COL_FUNC = (196, 181, 253)
COL_NUM = (154, 230, 200)
COL_LINENO = (75, 65, 96)
COL_LINENO_ACT = (216, 168, 192)
COL_MUTED = (154, 142, 178)

MINT_RUN = (94, 234, 212)         # #5EEAD4 glowing Run accent
ROSE_ACCENT = (245, 166, 200)     # #F5A6C8
GOLD_ACCENT = (255, 217, 125)     # #FFD97D

_TOKEN_RE = re.compile(
    r'(#.*$)'
    r'|(f?(?:"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'))'
    r'|(\b\d+(?:\.\d+)?\b)'
    r'|(\b[A-Za-z_][A-Za-z0-9_]*\b)'
)
_CTRL_WORDS = {
    "import", "from", "def", "return", "if", "elif", "else", "for", "in",
    "while", "try", "finally", "except", "as", "with", "raise", "break", "continue",
}
_KW_WORDS = {
    "True", "False", "None", "and", "or", "not", "is", "lambda", "class",
    "int", "float", "str", "bool", "list", "dict", "tuple", "set",
    "len", "range", "min", "max", "sum", "abs", "sorted", "any", "all",
}


def _lerp_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], u: float) -> tuple[int, int, int]:
    u = max(0.0, min(1.0, u))
    return (
        int(c0[0] + (c1[0] - c0[0]) * u),
        int(c0[1] + (c1[1] - c0[1]) * u),
        int(c0[2] + (c1[2] - c0[2]) * u),
    )


def _ease_in_out_cubic(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return 4 * u * u * u if u < 0.5 else 1 - ((-2 * u + 2) ** 3) / 2


def _load_mono_font(size: int, italic: bool = False, bold: bool = False) -> pygame.font.Font:
    for name in ("cascadiamono", "consolas", "dejavusansmono", "monospace"):
        matched = pygame.font.match_font(name, bold=bold, italic=italic)
        if matched:
            return pygame.font.Font(matched, size)
    return pygame.font.SysFont("monospace", size, bold=bold, italic=italic)


def _load_ui_font(size: int, bold: bool = False) -> pygame.font.Font:
    for name in ("segoeui", "arial", "dejavusans", "sans"):
        matched = pygame.font.match_font(name, bold=bold)
        if matched:
            return pygame.font.Font(matched, size)
    return pygame.font.SysFont("segoeui", size, bold=bold)


def _tokenize_line(line: str) -> list[tuple[str, tuple[int, int, int], bool]]:
    tokens: list[tuple[str, tuple[int, int, int], bool]] = []
    pos = 0
    prev_word = ""
    stripped = line.lstrip()
    is_doc = stripped.startswith('"""') or stripped.startswith("'''")
    for m in _TOKEN_RE.finditer(line):
        if m.start() > pos:
            tokens.append((line[pos:m.start()], COL_PEARL, False))
        text = m.group(0)
        is_it = False
        if m.group(1):
            col = COL_COMMENT
            is_it = True
        elif m.group(2):
            col = COL_COMMENT if is_doc else COL_STRING
            is_it = is_doc
        elif m.group(3):
            col = COL_NUM
        else:
            if text in _CTRL_WORDS:
                col = COL_CTRL
            elif text in _KW_WORDS:
                col = COL_KW
            elif prev_word in ("def", "class"):
                col = COL_FUNC
            else:
                col = COL_PEARL
            prev_word = text
        tokens.append((text, col, is_it))
        pos = m.end()
    if pos < len(line):
        tokens.append((line[pos:], COL_PEARL, False))
    return tokens


def _visible_state(lines: list[str], char_budget: int) -> tuple[int, int]:
    rem = max(0, char_budget)
    for idx, line in enumerate(lines):
        step = len(line) + 1
        if rem <= len(line):
            return idx, rem
        rem -= step
    last = max(0, len(lines) - 1)
    return last, len(lines[last]) if lines else 0


def _build_fullscreen_ide_backdrop(card_rect: pygame.Rect) -> pygame.Surface:
    """Pre-bake the full-screen midnight glow backdrop around the floating IDE card."""
    bg = pygame.Surface((REEL_W, REEL_H))
    bg.fill(BG_MIDNIGHT)
    for step, spread in enumerate((34, 22, 10)):
        glow_col = _lerp_rgb(BG_MIDNIGHT, (29, 15, 34), 0.35 + step * 0.25)
        r = card_rect.inflate(spread * 2, spread * 2)
        pygame.draw.rect(bg, glow_col, r, border_radius=36 + spread)
    return bg


def _draw_arrow_cursor(surf: pygame.Surface, cx: int, cy: int, scale: float = 1.0) -> None:
    """Render a crisp 2K vector arrow cursor with subtle dark border + drop shadow."""
    raw_pts = [
        (0, 0),
        (0, 46),
        (11, 35),
        (19, 51),
        (26, 48),
        (18, 32),
        (33, 32),
    ]
    pts = [(int(round(cx + x * scale)), int(round(cy + y * scale))) for x, y in raw_pts]
    sh_pts = [(px + 4, py + 6) for px, py in pts]
    pygame.draw.polygon(surf, (18, 12, 26), sh_pts)
    pygame.draw.polygon(surf, (255, 255, 255), pts)
    pygame.draw.polygon(surf, (28, 22, 40), pts, 3)


def _draw_fullscreen_ide(
    surf: pygame.Surface,
    backdrop: pygame.Surface,
    card_rect: pygame.Rect,
    run_btn_base: pygame.Rect,
    lines: list[str],
    tokenized: list[list[tuple[str, tuple[int, int, int], bool]]],
    code_font: pygame.font.Font,
    code_italic: pygame.font.Font,
    ui_font: pygame.font.Font,
    ui_bold: pygame.font.Font,
    badge_font: pygame.font.Font,
    char_budget: int,
    scroll_y: float,
    t: float,
    theme_name: str,
    res_label: str,
) -> float:
    surf.blit(backdrop, (0, 0))
    pygame.draw.rect(surf, CARD_BG, card_rect, border_radius=34)
    pygame.draw.rect(surf, BORDER_COL, card_rect, width=2, border_radius=34)

    hx, hy, hw, hh = card_rect.x, card_rect.y, card_rect.w, card_rect.h
    header_h = 94
    pygame.draw.line(surf, CARD_LINE, (hx + 30, hy + header_h), (hx + hw - 30, hy + header_h), 1)

    # Header Left: rose diamond + filename + PY 3.15 badge
    dcx, dcy = hx + 52, hy + header_h // 2
    pygame.draw.polygon(surf, ROSE_ACCENT, [(dcx, dcy - 11), (dcx + 11, dcy), (dcx, dcy + 11), (dcx - 11, dcy)])
    fname = ui_bold.render(SOURCE_FILE.name, True, (245, 240, 250))
    surf.blit(fname, (dcx + 24, hy + (header_h - fname.get_height()) // 2 - 1))

    pill_rect = pygame.Rect(dcx + 24 + fname.get_width() + 20, hy + 29, 114, 36)
    pygame.draw.rect(surf, CARD_PILL_BG, pill_rect, border_radius=10)
    pygame.draw.rect(surf, BORDER_COL, pill_rect, width=1, border_radius=10)
    py_lbl = badge_font.render("PY 3.15", True, ROSE_ACCENT)
    surf.blit(
        py_lbl,
        (pill_rect.x + (pill_rect.w - py_lbl.get_width()) // 2, pill_rect.y + (pill_rect.h - py_lbl.get_height()) // 2 - 1),
    )

    # Header Right: Interactive ▶ Run Button
    hover_u = max(0.0, min(1.0, (t - 4.70) / 0.25)) if t < CLICK_AT else 1.0
    clicked = t >= CLICK_AT
    press_dy = 3 if (CLICK_AT <= t < CLICK_AT + 0.16) else 0
    btn_rect = run_btn_base.move(0, press_dy)

    if clicked:
        btn_fill = (36, 25, 52)
        btn_border = ROSE_ACCENT
        btn_text_col = (255, 232, 242)
        btn_label = "Running..."
    else:
        btn_fill = _lerp_rgb((23, 36, 42), (34, 58, 62), hover_u)
        btn_border = _lerp_rgb((72, 168, 162), MINT_RUN, hover_u)
        btn_text_col = _lerp_rgb((220, 248, 244), (255, 255, 255), hover_u)
        btn_label = "Run"

    # Outer glow halo on Run button
    if hover_u > 0.05:
        for s_px in (10, 5):
            gc = _lerp_rgb(CARD_BG, ROSE_ACCENT if clicked else MINT_RUN, 0.20 * hover_u)
            pygame.draw.rect(surf, gc, btn_rect.inflate(s_px * 2, s_px * 2), border_radius=28 + s_px)

    pygame.draw.rect(surf, btn_fill, btn_rect, border_radius=28)
    pygame.draw.rect(surf, btn_border, btn_rect, width=2, border_radius=28)

    lbl_surf = ui_bold.render(btn_label, True, btn_text_col)
    icon_x = btn_rect.x + 28
    icon_cy = btn_rect.y + btn_rect.h // 2
    if clicked:
        pygame.draw.circle(surf, ROSE_ACCENT, (icon_x + 8, icon_cy), 7)
        surf.blit(lbl_surf, (icon_x + 26, icon_cy - lbl_surf.get_height() // 2 - 1))
    else:
        tri = [(icon_x, icon_cy - 10), (icon_x, icon_cy + 10), (icon_x + 17, icon_cy)]
        pygame.draw.polygon(surf, MINT_RUN, tri)
        surf.blit(lbl_surf, (btn_rect.x + 62, icon_cy - lbl_surf.get_height() // 2 - 1))

    # Expanding luminous click ripple rings right at t >= CLICK_AT
    if CLICK_AT <= t < CLICK_AT + 0.55:
        ru = (t - CLICK_AT) / 0.55
        rcx, rcy = run_btn_base.center
        for r_off, mul in ((0.0, 1.0), (0.14, 0.72)):
            if ru > r_off:
                lu = (ru - r_off) / (1.0 - r_off)
                fade = (1.0 - lu) ** 1.8 * mul
                rw = int(run_btn_base.w + lu * 180)
                rh = int(run_btn_base.h + lu * 110)
                rrect = pygame.Rect(rcx - rw // 2, rcy - rh // 2, rw, rh)
                rcol = _lerp_rgb(CARD_BG, ROSE_ACCENT if r_off > 0 else MINT_RUN, fade * 0.85)
                pygame.draw.rect(surf, rcol, rrect, width=3, border_radius=int(28 + lu * 40))

    # -------- CODE BODY INSIDE FULLSCREEN OBSIDIAN IDE --------
    term_h = 152
    view_top = hy + header_h + 24
    view_bottom = hy + hh - term_h - 14
    view_h = view_bottom - view_top
    line_h = code_font.get_linesize() + 12
    cw = code_font.size("M")[0]
    code_x = hx + 126

    active_idx, active_col = _visible_state(lines, char_budget)
    target_scroll = max(0.0, (active_idx + 1) * line_h - view_h * 0.76)
    new_scroll = scroll_y + (target_scroll - scroll_y) * 0.16

    clip_prev = surf.get_clip()
    surf.set_clip(pygame.Rect(hx + 6, hy + header_h + 6, hw - 12, view_h + 18))

    first_row = max(0, int(new_scroll // line_h) - 1)
    max_rows = int(view_h // line_h) + 3
    end_row = min(active_idx + 1, first_row + max_rows)

    for idx in range(first_row, end_row):
        py = int(round(view_top + idx * line_h - new_scroll))
        if idx == active_idx:
            hl_rect = pygame.Rect(hx + 26, py - 2, hw - 52, line_h)
            pygame.draw.rect(surf, CARD_ACTIVE_BG, hl_rect, border_radius=12)
            pygame.draw.rect(surf, ROSE_ACCENT, (hx + 26, py + 4, 4, line_h - 12), border_radius=2)

        lno_col = COL_LINENO_ACT if idx == active_idx else COL_LINENO
        lno_surf = code_font.render(f"{idx + 1:>3}", True, lno_col)
        surf.blit(lno_surf, (hx + 98 - lno_surf.get_width(), py + 3))

        limit = active_col if idx == active_idx else len(lines[idx])
        cx = code_x
        drawn = 0
        for tok_text, tok_col, is_it in tokenized[idx]:
            if drawn >= limit:
                break
            chunk = tok_text[: max(0, limit - drawn)]
            drawn += len(chunk)
            if chunk:
                f_use = code_italic if is_it else code_font
                tok_surf = f_use.render(chunk, True, tok_col)
                surf.blit(tok_surf, (cx, py + 3))
                cx += tok_surf.get_width()

        if idx == active_idx and (int(t * 2.5) % 2 == 0) and t < 4.15:
            cur_x = code_x + active_col * cw
            pygame.draw.rect(surf, ROSE_ACCENT, (cur_x, py + 4, 3, line_h - 10), border_radius=2)

    surf.set_clip(clip_prev)

    # -------- COMPACT TERMINAL OUTPUT TRAY AT BOTTOM OF IDE --------
    ty = hy + hh - term_h
    term_rect = pygame.Rect(hx + 24, ty, hw - 48, term_h - 22)
    pygame.draw.rect(surf, TERM_BG, term_rect, border_radius=20)
    pygame.draw.rect(surf, CARD_LINE, term_rect, width=1, border_radius=20)

    t_badge = badge_font.render("TERMINAL", True, COL_MUTED)
    surf.blit(t_badge, (term_rect.x + 24, term_rect.y + 16))
    meta_r = badge_font.render(f"{theme_name}  ·  {res_label}", True, COL_LINENO_ACT)
    surf.blit(meta_r, (term_rect.right - meta_r.get_width() - 24, term_rect.y + 16))

    if t < CLICK_AT:
        cmd_s = code_font.render(">  Ready  -  click [Run] to execute", True, COL_MUTED)
        surf.blit(cmd_s, (term_rect.x + 24, term_rect.y + 62))
    else:
        cmd_s = code_font.render("$ python i_met_her_again.py", True, COL_NUM)
        surf.blit(cmd_s, (term_rect.x + 24, term_rect.y + 52))
        if t >= CLICK_AT + 0.05:
            pygame.draw.circle(surf, MINT_RUN, (term_rect.x + 32, term_rect.y + 109), 6)
            sub_s = code_italic.render("Launching 15,500 stardust particles...", True, ROSE_ACCENT)
            surf.blit(sub_s, (term_rect.x + 50, term_rect.y + 92))

    # -------- ANIMATED VECTOR MOUSE POINTER (t = 3.95s .. 5.45s) --------
    if 3.95 <= t <= 5.45:
        start_pt = (860.0, 1520.0)
        ctrl_pt = (990.0, 880.0)
        end_pt = (float(run_btn_base.centerx - 8), float(run_btn_base.centery - 6))
        move_u = _ease_in_out_cubic(min(1.0, (t - 3.95) / 0.82))
        inv = 1.0 - move_u
        mx = inv * inv * start_pt[0] + 2 * inv * move_u * ctrl_pt[0] + move_u * move_u * end_pt[0]
        my = inv * inv * start_pt[1] + 2 * inv * move_u * ctrl_pt[1] + move_u * move_u * end_pt[1]
        c_scale = 0.88 if (CLICK_AT <= t < CLICK_AT + 0.16) else 1.05
        _draw_arrow_cursor(surf, int(round(mx)), int(round(my)), scale=c_scale)

    return new_scroll


def _load_serif_italic(size: int) -> pygame.font.Font:
    for name in ("georgia", "timesnewroman", "garamond", "serif"):
        matched = pygame.font.match_font(name, italic=True)
        if matched:
            return pygame.font.Font(matched, size)
    return pygame.font.SysFont("georgia", size, italic=True)


class SetupOutroCard:
    """Pre-baked cached Save & Share Tools/Extensions Floating Obsidian Glass Card."""

    def __init__(
        self,
        serif_title: pygame.font.Font,
        ui_bold: pygame.font.Font,
        ui_font: pygame.font.Font,
        badge_font: pygame.font.Font,
    ) -> None:
        self.card_x, self.card_y = 92, 340
        self.card_w, self.card_h = 1256, 1740
        self.pad = 24
        self._colorkey = (1, 1, 1)

        pw, ph = self.card_w + self.pad * 2, self.card_h + self.pad * 2
        self._card_base = pygame.Surface((pw, ph))
        self._card_base.fill(self._colorkey)
        self._card_base.set_colorkey(self._colorkey)

        base_rect = pygame.Rect(self.pad, self.pad, self.card_w, self.card_h)
        for spread, col in ((10, (44, 24, 38)), (5, (72, 42, 54))):
            pygame.draw.rect(
                self._card_base, col, base_rect.inflate(spread * 2, spread * 2), border_radius=36 + spread
            )
        pygame.draw.rect(self._card_base, CARD_BG, base_rect, border_radius=34)
        pygame.draw.rect(self._card_base, (132, 92, 74), base_rect, width=2, border_radius=34)

        b_lbl = badge_font.render("SAVE & SHARE  ·  CREATOR SETUP", True, ROSE_ACCENT)
        b_w = b_lbl.get_width() + 56
        b_rect = pygame.Rect(self.pad + (self.card_w - b_w) // 2, self.pad + 56, b_w, 48)
        pygame.draw.rect(self._card_base, (29, 21, 48), b_rect, border_radius=24)
        pygame.draw.rect(self._card_base, ROSE_ACCENT, b_rect, width=1, border_radius=24)
        self._card_base.blit(
            b_lbl, (b_rect.x + (b_rect.w - b_lbl.get_width()) // 2, b_rect.y + (b_rect.h - b_lbl.get_height()) // 2 - 1)
        )

        title_lbl = serif_title.render("Tools Behind This Reel", True, (255, 232, 194))
        self._card_base.blit(title_lbl, (self.pad + (self.card_w - title_lbl.get_width()) // 2, self.pad + 132))
        pygame.draw.line(
            self._card_base, CARD_LINE, (self.pad + 68, self.pad + 230), (self.pad + self.card_w - 68, self.pad + 230), 2
        )

        self.row_top = self.pad + 272
        self.row_h = 166
        self.row_gap = 28
        self.row_x = self.pad + 64
        self.row_w = self.card_w - 128

        self._row_surfs: list[pygame.Surface] = []
        for cat, val, accent in SETUP_ITEMS:
            rs = pygame.Surface((self.row_w, self.row_h))
            rs.fill(CARD_BG)
            rrect = pygame.Rect(0, 0, self.row_w, self.row_h)
            pygame.draw.rect(rs, (22, 17, 40), rrect, border_radius=22)
            pygame.draw.rect(rs, (52, 41, 76), rrect, width=2, border_radius=22)
            pygame.draw.rect(rs, accent, (22, 28, 7, self.row_h - 56), border_radius=4)
            rs.blit(badge_font.render(cat, True, accent), (56, 32))
            rs.blit(ui_bold.render(val, True, (244, 240, 250)), (56, 78))
            self._row_surfs.append(rs)

        self._cta_surf = pygame.Surface((self.row_w, 90))
        self._cta_surf.fill(CARD_BG)
        cta_rect = pygame.Rect(0, 0, self.row_w, 90)
        pygame.draw.rect(self._cta_surf, (29, 22, 49), cta_rect, border_radius=22)
        pygame.draw.rect(self._cta_surf, BORDER_COL, cta_rect, width=1, border_radius=22)
        cta_lbl = ui_font.render("Save for your coding setup  ·  Share with a friend", True, (238, 214, 228))
        self._cta_surf.blit(
            cta_lbl, ((self.row_w - cta_lbl.get_width()) // 2, (90 - cta_lbl.get_height()) // 2 - 1)
        )

        self._panel_work = pygame.Surface((pw, ph))
        self._panel_work.set_colorkey(self._colorkey)
        self._veil = pygame.Surface((REEL_W, REEL_H))
        self._frozen_bg = pygame.Surface((REEL_W, REEL_H))
        self._dimmed_bg = pygame.Surface((REEL_W, REEL_H))
        self._bg_theme_idx = -1

    def _ensure_bg(self, scene: imha.MetHerAgainScene) -> None:
        if self._bg_theme_idx == scene._theme_idx:
            return
        scene.render(OUTRO_START - OUT_START, self._frozen_bg, fade_end=False)
        self._dimmed_bg.blit(self._frozen_bg, (0, 0))
        v = int(round(255 * 0.34))
        self._veil.fill((v, v, v))
        self._dimmed_bg.blit(self._veil, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        self._bg_theme_idx = scene._theme_idx

    def render(self, target: pygame.Surface, c: float, scene: imha.MetHerAgainScene) -> None:
        self._ensure_bg(scene)
        u = max(0.0, min(1.0, (c - OUTRO_START) / max(0.1, OUTRO_FULL - OUTRO_START)))
        ease_u = 1.0 - (1.0 - u) ** 3

        if u < 0.999:
            target.blit(self._frozen_bg, (0, 0))
            dim = 1.0 - 0.66 * ease_u
            dv = int(round(255 * dim))
            self._veil.fill((dv, dv, dv))
            target.blit(self._veil, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        else:
            target.blit(self._dimmed_bg, (0, 0))

        self._panel_work.blit(self._card_base, (0, 0))
        for idx, rs in enumerate(self._row_surfs):
            t_start = OUTRO_START + 0.18 + idx * 0.16
            ru = max(0.0, min(1.0, (c - t_start) / 0.36))
            if ru <= 0.01:
                continue
            r_ease = 1.0 - (1.0 - ru) ** 3
            ry = int(round(self.row_top + idx * (self.row_h + self.row_gap) + (1.0 - r_ease) * 26))
            rs.set_alpha(int(255 * r_ease))
            self._panel_work.blit(rs, (self.row_x, ry))

        cta_u = max(0.0, min(1.0, (c - (OUTRO_START + 1.15)) / 0.45))
        if cta_u > 0.02:
            self._cta_surf.set_alpha(int(255 * cta_u))
            self._panel_work.blit(self._cta_surf, (self.row_x, self.pad + self.card_h - 154))

        slide_y = int(round((1.0 - ease_u) * 38))
        self._panel_work.set_alpha(None if u >= 0.999 else int(round(244 * ease_u)))
        target.blit(self._panel_work, (self.card_x - self.pad, self.card_y - self.pad + slide_y))

        if c > TOTAL_SEC - 0.45:
            fade = max(0.0, (TOTAL_SEC - c) / 0.45)
            fv = int(255 * fade)
            self._veil.fill((fv, fv, fv))
            target.blit(self._veil, (0, 0), special_flags=pygame.BLEND_RGB_MULT)


def _screen_window_size() -> tuple[int, int]:
    sw, sh = 1920, 1080
    if os.name == "nt" and os.environ.get("SDL_VIDEODRIVER") != "dummy":
        try:
            ctypes.windll.user32.SetProcessDPIAware()
            sw = int(ctypes.windll.user32.GetSystemMetrics(0)) or 1920
            sh = int(ctypes.windll.user32.GetSystemMetrics(1)) or 1080
        except Exception:
            pass
    win_h = max(640, min(920, int(sh * 0.88)))
    win_w = int(round(win_h * (REEL_W / REEL_H)))
    wx = max(0, (sw - win_w) // 2)
    wy = max(20, (sh - 40 - win_h) // 2)
    os.environ["SDL_VIDEO_WINDOW_POS"] = f"{wx},{wy}"
    return win_w, win_h


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fullscreen Code -> Run Click -> Stardust 2K Reel.")
    parser.add_argument("--res", default="2k", choices=("1080p", "2k", "4k"), help="Output resolution preset.")
    parser.add_argument("--theme", type=int, default=0, choices=(0, 1, 2), help="Theme index (0..2).")
    parser.add_argument("--speed", type=float, default=TYPE_SPEED, help="Typing speed in chars/sec.")
    parser.add_argument("--fps", type=int, default=imha.FPS, help="Video FPS (default: 60).")
    parser.add_argument("--duration", type=float, default=TOTAL_SEC, help="MP4 export duration in seconds.")
    parser.add_argument("--at", type=float, default=None, help="Render exact timestamp in seconds.")
    parser.add_argument("--snapshot", default=None, help="Save PNG snapshot and exit.")
    parser.add_argument("--export", default=None, help="Export single H.264 MP4 to PATH and exit.")
    parser.add_argument("--export-all", default=None, help="Export 1080p, 2K, and 4K MP4s in DIR in one pass.")
    args = parser.parse_args(argv)

    res_dims = {"1080p": (1080, 1920), "2k": (1440, 2560), "4k": (2160, 3840)}
    out_w, out_h = res_dims[args.res]
    res_names = {"1080p": "1080p HD", "2k": "2K QHD+", "4k": "4K UHD"}
    res_label = "60 FPS" if args.export_all else res_names[args.res]

    source_lines = SOURCE_FILE.read_text(encoding="utf-8").splitlines()
    tokenized = [_tokenize_line(line) for line in source_lines]
    total_chars = sum(len(l) + 1 for l in source_lines)
    init_budget = sum(len(l) + 1 for l in source_lines[:INITIAL_LINES])

    headless = bool(args.snapshot or args.export or args.export_all or os.environ.get("SDL_VIDEODRIVER") == "dummy")
    win_w, win_h = (500, 888) if headless else _screen_window_size()

    pygame.init()
    try:
        master = pygame.Surface((REEL_W, REEL_H))
        ide_surf = pygame.Surface((REEL_W, REEL_H))
        out_surf = pygame.Surface((REEL_W, REEL_H))

        card_rect = pygame.Rect(44, 135, REEL_W - 88, REEL_H - 290)
        run_btn_base = pygame.Rect(card_rect.right - 242, card_rect.y + 19, 208, 56)
        backdrop = _build_fullscreen_ide_backdrop(card_rect)

        if headless:
            screen = master
        else:
            screen = pygame.display.set_mode((win_w, win_h))
            pygame.display.set_caption(f"I Met Her Again ({res_label}) — Click ▶ Run or Enter | C: Theme | R: Restart")

        code_font = _load_mono_font(FONT_SIZE)
        code_italic = _load_mono_font(FONT_SIZE, italic=True)
        ui_font = _load_ui_font(24)
        ui_bold = _load_ui_font(25, bold=True)
        badge_font = _load_mono_font(21, bold=True)
        outro_serif = _load_serif_italic(58)
        outro_item_font = _load_ui_font(34, bold=True)
        outro_cta_font = _load_ui_font(29)
        outro_badge_font = _load_mono_font(23, bold=True)
        outro_card = SetupOutroCard(outro_serif, outro_item_font, outro_cta_font, outro_badge_font)

        scene = imha.MetHerAgainScene()
        for _ in range(args.theme % len(imha.THEMES)):
            scene.cycle_theme()

        speed = max(40.0, float(args.speed))
        scroll_y = 0.0

        def render_once(cur_t: float) -> None:
            nonlocal scroll_y
            c = cur_t % TOTAL_SEC

            if c < TRANS_START:
                # 100% Fullscreen Obsidian IDE + animated Run click
                type_t = min(c, 4.0)
                budget = min(total_chars, init_budget + int(type_t * speed))
                if args.snapshot:
                    idx, _ = _visible_state(source_lines, budget)
                    lh = code_font.get_linesize() + 12
                    vh = card_rect.h - 94 - 24 - 166
                    scroll_y = max(0.0, (idx + 1) * lh - vh * 0.76)
                scroll_y = _draw_fullscreen_ide(
                    ide_surf, backdrop, card_rect, run_btn_base,
                    source_lines, tokenized, code_font, code_italic,
                    ui_font, ui_bold, badge_font,
                    budget, scroll_y, c, scene.theme_name, res_label,
                )
                master.blit(ide_surf, (0, 0))
            elif c < TRANS_END:
                # Silky IDE scale-out + Stardust Output fade-in transition
                u = (c - TRANS_START) / (TRANS_END - TRANS_START)
                type_t = 4.0
                budget = min(total_chars, init_budget + int(type_t * speed))
                scroll_y = _draw_fullscreen_ide(
                    ide_surf, backdrop, card_rect, run_btn_base,
                    source_lines, tokenized, code_font, code_italic,
                    ui_font, ui_bold, badge_font,
                    budget, scroll_y, c, scene.theme_name, res_label,
                )
                scene.render(max(0.0, c - OUT_START), out_surf)

                master.fill(BG_MIDNIGHT)
                out_surf.set_alpha(int(255 * u))
                master.blit(out_surf, (0, 0))
                out_surf.set_alpha(None)

                ide_alpha = int(255 * (1.0 - u) ** 1.3)
                if ide_alpha > 4:
                    zoom = 1.0 + 0.03 * u
                    zw, zh = int(round(REEL_W * zoom)), int(round(REEL_H * zoom))
                    scaled = pygame.transform.smoothscale(ide_surf, (zw, zh))
                    scaled.set_alpha(ide_alpha)
                    master.blit(scaled, ((REEL_W - zw) // 2, (REEL_H - zh) // 2))
            elif c < OUTRO_START:
                # 100% Pure Fullscreen Stardust Output
                scene.render(max(0.0, c - OUT_START), master, fade_end=False)
            else:
                # Cached Save & Share Setup Outro Card over dimmed glowing stardust
                outro_card.render(master, c, scene)

        def finalize_frame() -> pygame.Surface:
            if (out_w, out_h) == (REEL_W, REEL_H):
                return master
            return pygame.transform.smoothscale(master, (out_w, out_h))

        if args.snapshot:
            cur_t = args.at if args.at is not None else 19.5
            render_once(cur_t)
            out = Path(args.snapshot)
            out.parent.mkdir(parents=True, exist_ok=True)
            pygame.image.save(finalize_frame(), str(out))
            return 0

        if args.export:
            import imageio_ffmpeg

            out_mp4 = Path(args.export)
            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            fps = max(1, int(args.fps))
            total_frames = max(1, int(round(args.duration * fps)))
            cmd = [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-y",
                "-f", "rawvideo",
                "-pix_fmt", "rgb24",
                "-s", f"{out_w}x{out_h}",
                "-r", str(fps),
                "-i", "-",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-tag:v", "avc1",
                "-crf", "16",
                "-preset", "medium",
                "-movflags", "+faststart",
                str(out_mp4),
            ]
            proc = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            assert proc.stdin is not None
            try:
                for f_idx in range(total_frames):
                    cur_t = f_idx / fps
                    render_once(cur_t)
                    proc.stdin.write(pygame.image.tobytes(finalize_frame(), "RGB"))
                    if (f_idx + 1) % fps == 0:
                        print(f"Exported {(f_idx + 1) // fps}s / {int(args.duration)}s", flush=True)
            finally:
                proc.stdin.close()
                rc = proc.wait()
            if rc != 0:
                raise RuntimeError(f"ffmpeg failed with exit code {rc}")
            print(f"EXPORT_DONE: {out_mp4} ({out_w}x{out_h})", flush=True)
            return 0

        if args.export_all:
            import imageio_ffmpeg

            out_dir = Path(args.export_all)
            out_dir.mkdir(parents=True, exist_ok=True)
            fps = max(1, int(args.fps))
            total_frames = max(1, int(round(args.duration * fps)))
            p_hd = out_dir / "i_met_her_again_1080p.mp4"
            p_2k = out_dir / "i_met_her_again_2k.mp4"
            p_4k = out_dir / "i_met_her_again_4k.mp4"
            fc = (
                "[0:v]split=3[v1][v2][v3];"
                "[v1]scale=1080:1920:flags=lanczos[o1];"
                "[v2]copy[o2];"
                "[v3]scale=2160:3840:flags=lanczos[o3]"
            )
            common_v = [
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-tag:v", "avc1",
                "-preset", "medium", "-movflags", "+faststart",
            ]
            cmd = [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-y",
                "-f", "rawvideo",
                "-pix_fmt", "rgb24",
                "-s", f"{REEL_W}x{REEL_H}",
                "-r", str(fps),
                "-i", "-",
                "-filter_complex", fc,
                "-map", "[o1]", *common_v, "-crf", "16", str(p_hd),
                "-map", "[o2]", *common_v, "-crf", "16", str(p_2k),
                "-map", "[o3]", *common_v, "-crf", "17", str(p_4k),
            ]
            proc = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            assert proc.stdin is not None
            try:
                for f_idx in range(total_frames):
                    cur_t = f_idx / fps
                    render_once(cur_t)
                    proc.stdin.write(pygame.image.tobytes(master, "RGB"))
                    if (f_idx + 1) % fps == 0:
                        print(f"Exported {(f_idx + 1) // fps}s / {int(args.duration)}s", flush=True)
            finally:
                proc.stdin.close()
                rc = proc.wait()
            if rc != 0:
                raise RuntimeError(f"ffmpeg failed with exit code {rc}")
            print(f"EXPORT_ALL_DONE: {p_hd}, {p_2k}, {p_4k}", flush=True)
            return 0

        clock = pygame.time.Clock()
        elapsed, paused = 0.0, False
        last = time.monotonic()
        running = True
        while running:
            now = time.monotonic()
            dt = min(0.08, now - last)
            last = now
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mx_w, my_w = event.pos
                    rx = mx_w * (REEL_W / win_w)
                    ry = my_w * (REEL_H / win_h)
                    if (elapsed % TOTAL_SEC) < CLICK_AT and run_btn_base.inflate(36, 24).collidepoint(rx, ry):
                        elapsed = CLICK_AT - 0.05
                        paused = False
                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_q):
                        running = False
                    elif event.key == pygame.K_r:
                        elapsed = 0.0
                        scroll_y = 0.0
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_RETURN:
                        if (elapsed % TOTAL_SEC) < CLICK_AT:
                            elapsed = CLICK_AT - 0.05
                            paused = False
                    elif event.key == pygame.K_c:
                        scene.cycle_theme()
                    elif event.key == pygame.K_1:
                        elapsed = 2.2
                    elif event.key == pygame.K_2:
                        elapsed = 4.98
                    elif event.key == pygame.K_3:
                        elapsed = 10.2
                    elif event.key == pygame.K_4:
                        elapsed = 19.5
                    elif event.key == pygame.K_5:
                        elapsed = 23.5
            if not paused:
                prev_c = elapsed % TOTAL_SEC
                elapsed += dt
                if (elapsed % TOTAL_SEC) < prev_c:
                    scroll_y = 0.0
            render_once(elapsed)
            screen.blit(pygame.transform.smoothscale(master, (win_w, win_h)), (0, 0))
            pygame.display.flip()
            clock.tick(args.fps)
    finally:
        pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
