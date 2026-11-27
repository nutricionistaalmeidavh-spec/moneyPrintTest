"""Short vertical (9:16) de UMA ferramenta open source contra o concorrente pago.

Combina o estilo editorial (fundo claro em grade, Inter + Lora itálico, cartões brancos)
com a gravação de tela feita por ``scripts/screen_record.py``: a tela aparece numa moldura
com zoom animado nos pontos que a narração está citando.

    python -m scripts.tool_short --manifest requests/<x>.tool.json --out outputs/tools

O manifest traz uma narração única (um áudio só) e segmentos ancorados em palavras dela.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import skia

from . import promo_build as P
from .editorial_short import (
    GREEN, INK, MUTED, ORANGE, RED, WHITE, Background, check, clamp, font, in_out,
    out_back, out_cubic, paint, prog, rrect, text, tile, fit_size,
)

W, H, FPS = 1080, 1920, 30
ACCENT = ORANGE


def hex_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

WIN = (40, 520, 1000, 700)         # janela da gravação: x, y, w, h
WIN_AR = WIN[2] / WIN[3]


# ------------------------------------------------------------------ gravação
class Clip:
    """Frames da gravação em disco, servidos por tempo com recorte animado."""

    def __init__(self, src: Path, work: Path):
        self.dir = work / f"frames_{src.parent.name}_{src.stem}"
        if not self.dir.exists():
            self.dir.mkdir(parents=True)
            P.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src,
                   "-vf", f"fps={FPS}", "-q:v", "2", self.dir / "%05d.jpg"])
        self.frames = sorted(self.dir.glob("*.jpg"))
        if not self.frames:
            raise SystemExit(f"sem frames em {self.dir}")
        probe = skia.Image.open(str(self.frames[0]))
        self.w, self.h = probe.width(), probe.height()
        self._cache: tuple[int, skia.Image] | None = None

    def image(self, t: float) -> skia.Image:
        i = min(len(self.frames) - 1, max(0, int(round(t * FPS))))
        if self._cache and self._cache[0] == i:
            return self._cache[1]
        img = skia.Image.open(str(self.frames[i]))
        self._cache = (i, img)
        return img

    def fit(self, rect) -> skia.Rect:
        """Ajusta o recorte pedido à proporção da janela, sem sair da gravação."""
        x, y, w, h = rect
        if w / h > WIN_AR:
            nh = w / WIN_AR
            y -= (nh - h) / 2
            h = nh
        else:
            nw = h * WIN_AR
            x -= (nw - w) / 2
            w = nw
        if w > self.w:
            h *= self.w / w
            w = self.w
        if h > self.h:
            w *= self.h / h
            h = self.h
        x = clamp(x, 0, self.w - w)
        y = clamp(y, 0, self.h - h)
        return skia.Rect.MakeXYWH(x, y, w, h)

    def full(self):
        return [0, 0, self.w, self.h]


def lerp_rect(a, b, k):
    return [a[i] + (b[i] - a[i]) * k for i in range(4)]


def draw_screen(c, clip: Clip, t_clip: float, rect, a=1.0, lift=0.0):
    """Desenha a gravação numa moldura branca arredondada com sombra."""
    x, y, w, h = WIN
    y -= lift
    c.save()
    c.drawRoundRect(skia.Rect.MakeXYWH(x, y + 16, w, h), 34, 34, paint((20, 22, 30), 0.17 * a, blur=40))
    rr = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), 30, 30)
    c.clipRRect(rr, skia.ClipOp.kIntersect, True)
    c.drawRect(skia.Rect.MakeXYWH(x, y, w, h), paint(WHITE, a))
    pnt = skia.Paint(AntiAlias=True)
    pnt.setAlphaf(a)
    c.drawImageRect(clip.image(t_clip), clip.fit(rect), skia.Rect.MakeXYWH(x, y, w, h),
                    skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear), pnt)
    c.restore()
    c.drawRoundRect(skia.Rect.MakeXYWH(x, y, w, h), 30, 30, paint((226, 228, 234), a, "stroke", 3))


def caret(c, x, y, w, h, a=1.0, color=None):
    color = color or ACCENT
    """Cantos de destaque, como uma mira sobre a tela."""
    s, t_ = 34, 6
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        px, py = x + dx * w, y + dy * h
        sx, sy = (-1 if dx else 1), (-1 if dy else 1)
        c.drawLine(px, py, px + sx * s, py, paint(color, a, "stroke", t_))
        c.drawLine(px, py, px, py + sy * s, paint(color, a, "stroke", t_))


# ------------------------------------------------------------------ segmentos
def seg_price(c, t, d, p, clip):
    """Cartão do concorrente pago: preço grande e risco por cima."""
    a = out_cubic(prog(t, 0, 0.3))
    k = out_back(prog(t, 0.05, 0.6))
    cx, cy, cw, ch = 110, 620, 860, 620
    rrect(c, cx, cy, cw, ch, 44, WHITE, a, shadow=True, scale=0.94 + 0.06 * k)
    tile(c, cx + 60, cy + 66, 92, p["villain"][:1].upper(), RED, a, scale=k)
    text(c, p["villain"], cx + 180, cy + 132, "sans", 56, INK, a, align="left")
    text(c, p.get("plan", ""), cx + 180, cy + 182, "sansm", 32, MUTED, a, align="left")

    pa = out_cubic(prog(t, 0.45, 0.45))
    size = fit_size(p["price"], "sans", 140, cw - 120)
    text(c, p["price"], W / 2, cy + 400, "sans", size, RED, pa, dy=(1 - pa) * 22)
    text(c, p["per"], W / 2, cy + 480, "serif", 44, MUTED, out_cubic(prog(t, 0.7, 0.4)))

    sl = out_cubic(prog(t, 1.25, 0.5))
    if sl > 0:
        f = font("sans", size)
        half = f.measureText(p["price"]) / 2
        c.drawLine(W / 2 - half - 16, cy + 352, W / 2 - half - 16 + (2 * half + 32) * sl, cy + 352,
                   paint(RED, 0.9, "stroke", 11))


def seg_screen(c, t, d, p, clip: Clip):
    """Gravação de tela com zoom indo de um recorte a outro."""
    a = out_cubic(prog(t, 0, 0.3))
    z0 = p.get("from") or clip.full()
    z1 = p.get("to") or z0
    k = out_cubic(prog(t, p.get("delay", 0.0), p.get("ramp", 0.45)))
    rect = lerp_rect(z0, z1, k)
    t_clip = p.get("t0", 0) + t * p.get("speed", 1.0)
    lift = (1 - a) * 40

    if p.get("label"):
        la = out_cubic(prog(t, 0.0, 0.15))
        size = fit_size(p["label"], "sans", 62, 820 if p.get("badge") else 920)
        if p.get("badge"):
            tw = font("sans", size).measureText(p["label"])
            bx = W / 2 - (tw + 96) / 2
            tile(c, bx + 40, 452 - 22, 80, str(p["badge"]), ACCENT, la, scale=0.8 + 0.2 * out_back(prog(t, 0, 0.35)))
            text(c, p["label"], bx + 100, 452, "sans", size, INK, la, align="left", dy=(1 - la) * 16)
        else:
            text(c, p["label"], W / 2, 452, "sans", size, INK, la, dy=(1 - la) * 16)
    if p.get("note"):
        text(c, p["note"], W / 2, WIN[1] + WIN[3] + 82, "serif", 46, MUTED, out_cubic(prog(t, 0.5, 0.4)))

    draw_screen(c, clip, t_clip, rect, a, lift)
    if p.get("mark") and k > 0.75:
        caret(c, WIN[0] + 24, WIN[1] + 24 - lift, WIN[2] - 48, WIN[3] - 48, out_cubic(prog(t, p.get("delay", .5) + 1.4, .4)))


def seg_facts(c, t, d, p, clip):
    """Três provas curtas, uma por linha."""
    a = out_cubic(prog(t, 0, 0.3))
    text(c, p.get("label", ""), W / 2, 540, "sans", 64, INK, a)
    y = 780
    for i, ln in enumerate(p["lines"]):
        ka = out_cubic(prog(t, 0.25 + i * 0.35, 0.45))
        rrect(c, 110, y - 58, 860, 128, 30, WHITE, ka, shadow=True, scale=0.96 + 0.04 * ka)
        check(c, 182, y + 6, 30, min(1.0, prog(t, 0.35 + i * 0.35, 0.4)), GREEN, ka)
        text(c, ln, 250, y + 22, "sansb", fit_size(ln, "sansb", 48, 680), INK, ka, align="left")
        y += 168


def seg_cta(c, t, d, p, clip):
    a = out_cubic(prog(t, 0, 0.35))
    k = out_back(prog(t, 0.1, 0.7))
    rrect(c, 120, 640, 840, 520, 48, WHITE, a, shadow=True, scale=0.93 + 0.07 * k)
    for i, ln in enumerate(p["lines"]):
        la = out_cubic(prog(t, 0.2 + i * 0.22, 0.45))
        text(c, ln, W / 2, 790 + i * 104, "sans", fit_size(ln, "sans", 86, 720), INK, la, dy=(1 - la) * 18)
    text(c, p.get("sub", ""), W / 2, 1050, "serif", 48, ACCENT, out_cubic(prog(t, 0.7, 0.4)))


# ------------------------------------------------------------------ engrenagens do hook
def gear_path(cx, cy, teeth, module, angle):
    """Contorno de uma engrenagem (dentes trapezoidais) centrada em cx, cy."""
    r = module * teeth / 2
    ro, rr = r + module * 0.95, r - module * 1.15
    path = skia.Path()
    step = 2 * math.pi / teeth
    for i in range(teeth):
        a0 = angle + i * step
        pts = [(rr, a0 - step * 0.30), (ro, a0 - step * 0.17), (ro, a0 + step * 0.17), (rr, a0 + step * 0.30), (rr, a0 + step * 0.5)]
        for j, (rad, aa) in enumerate(pts):
            x, y = cx + rad * math.cos(aa), cy + rad * math.sin(aa)
            if i == 0 and j == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
    path.close()
    return path


def gear_train(spec, module, x0, y0):
    """Posiciona engrenagens em cadeia: spec = [(dentes, direção_em_graus_a_partir_da_anterior, rótulo, cor)]."""
    out, prev = [], None
    for n, ang, label, col in spec:
        r = module * n / 2
        if prev is None:
            cx, cy = x0, y0
        else:
            th = math.radians(ang)
            d = prev["r"] + r
            cx, cy = prev["cx"] + d * math.cos(th), prev["cy"] + d * math.sin(th)
        g = {"n": n, "r": r, "cx": cx, "cy": cy, "label": label, "col": col, "theta": math.radians(ang) if prev else 0.0}
        out.append(g); prev = g
    return out


def draw_gears(c, t, gears, module, spin0=2.6, spin=0.9, a=1.0, scale=1.0):
    """Gira o trem de engrenagens com fase de encaixe correta; acelera no início e assenta."""
    # ângulo da primeira engrenagem: arranque rápido que desacelera até velocidade de cruzeiro
    phiA = spin * t + (spin0 - spin) * (1 - math.exp(-t * 2.2)) / 2.2 + 0.15
    phis = [phiA]
    for i in range(1, len(gears)):
        A, B = gears[i - 1], gears[i]
        th = B["theta"]
        phis.append(-(A["n"] / B["n"]) * (phis[-1] - th) + th + math.pi + math.pi / B["n"])
    gx = sum(g["cx"] for g in gears) / len(gears); gy = sum(g["cy"] for g in gears) / len(gears)
    c.save(); c.translate(gx, gy); c.scale(scale, scale); c.translate(-gx, -gy)
    for g, ph in zip(gears, phis):
        path = gear_path(g["cx"], g["cy"], g["n"], module, ph)
        sh = skia.Path(path); sh.offset(0, 14)
        c.drawPath(sh, paint((20, 22, 30), 0.16 * a, blur=22))
        c.drawPath(path, paint(WHITE, a))
        c.drawPath(path, paint(g["col"], a, "stroke", 5))
        c.drawCircle(g["cx"], g["cy"], g["r"] * 0.46, paint(g["col"], 0.12 * a))
        c.drawCircle(g["cx"], g["cy"], g["r"] * 0.46, paint(g["col"], a, "stroke", 4))
        # raios girando junto, para o giro ficar evidente
        for k in range(3):
            aa = ph + k * 2 * math.pi / 3
            c.drawLine(g["cx"] + g["r"] * 0.5 * math.cos(aa), g["cy"] + g["r"] * 0.5 * math.sin(aa),
                       g["cx"] + g["r"] * 0.74 * math.cos(aa), g["cy"] + g["r"] * 0.74 * math.sin(aa), paint(g["col"], 0.55 * a, "stroke", 5))
        size = g["r"] * 0.52
        text(c, g["label"], g["cx"], g["cy"] + size * 0.36, "sans", size, g["col"], a)
    c.restore()
    return phis


def draw_coins(c, t, x, y, a=1.0, start=0.9, every=0.32):
    """Moedas de R$ saltando do encaixe das engrenagens (dinheiro que deixa de ser pago)."""
    i = 0
    while start + i * every <= t:
        t0 = start + i * every; lt = t - t0
        if lt < 1.3:
            side = -1 if i % 2 else 1
            vx = side * (150 + 70 * ((i * 37) % 5)); vy = -(820 + 60 * ((i * 53) % 4))
            px = x + vx * lt; py = y + vy * lt + 0.5 * 1500 * lt * lt
            k = out_back(prog(lt, 0, 0.25)); fade = 1 - in_out(prog(lt, 0.9, 0.4))
            rad = 34 * (0.4 + 0.6 * k)
            c.drawCircle(px, py + 6, rad, paint((20, 22, 30), 0.15 * a * fade, blur=10))
            c.drawCircle(px, py, rad, paint(ACCENT, a * fade))
            c.drawCircle(px, py, rad * 0.78, paint(WHITE, 0.25 * a * fade, "stroke", 3))
            text(c, "R$", px, py + rad * 0.3, "sans", rad * 0.78, WHITE, a * fade)
        i += 1


def seg_hook(c, t, d, p, clip):
    """Hook: texto gigante já visível no primeiro frame (sem fade); com "gears", engrenagens girando embaixo."""
    if p.get("gears"):
        ty, step, py = 470, 160, 760
    else:
        ty, step, py = 640, 170, 1066
    pulse = 1 + 0.035 * math.sin(min(t, 0.6) / 0.6 * math.pi)
    c.save(); c.translate(W / 2, ty + 80); c.scale(pulse, pulse); c.translate(-W / 2, -ty - 80)
    for i, ln in enumerate(p["lines"]):
        col = ACCENT if i == len(p["lines"]) - 1 else INK
        size = fit_size(ln, "sans", p.get("size", 150) if i else 104, 960)
        text(c, ln, W / 2, ty + i * step, "sans", size, col, 1.0)
    c.restore()
    if p.get("gears"):
        labels = p.get("gear_labels", ["D", "T", "O", "R"])
        cols = [ACCENT, INK, ACCENT, INK]
        spec = [(18, 0, labels[0], cols[0]), (12, -28, labels[1], cols[1]), (16, 30, labels[2], cols[2]), (11, -34, labels[3], cols[3])]
        module = 18
        gs = gear_train(spec, module, 0, 0)
        minx = min(g["cx"] - g["r"] for g in gs); maxx = max(g["cx"] + g["r"] for g in gs)
        miny = min(g["cy"] - g["r"] for g in gs); maxy = max(g["cy"] + g["r"] for g in gs)
        ox = W / 2 - (minx + maxx) / 2; oy = 1110 - (miny + maxy) / 2
        for g in gs:
            g["cx"] += ox; g["cy"] += oy
        sc = 0.9 + 0.1 * out_back(prog(t, 0, 0.45))
        A, B = gs[0], gs[1]
        mx = A["cx"] + (B["cx"] - A["cx"]) * A["r"] / (A["r"] + B["r"])
        my = A["cy"] + (B["cy"] - A["cy"]) * A["r"] / (A["r"] + B["r"])
        draw_coins(c, t, mx, my - 20)
        draw_gears(c, t, gs, module, scale=sc)
    if p.get("sub"):
        k = out_back(prog(t, 0.35, 0.45))
        if k > 0:
            f = font("sansb", 54); tw = f.measureText(p["sub"])
            rrect(c, W / 2 - tw / 2 - 44, py - 76, tw + 88, 112, 56, WHITE, min(1, k), shadow=True, scale=0.85 + 0.15 * k)
            text(c, p["sub"], W / 2, py, "sansb", 54, ACCENT, min(1, k))


def seg_stat(c, t, d, p, clip):
    """Prova em número grande."""
    k = out_back(prog(t, 0.0, 0.5)); a = min(1.0, out_cubic(prog(t, 0, 0.25)))
    rrect(c, 110, 560, 860, 700, 48, WHITE, a, shadow=True, scale=0.92 + 0.08 * k)
    n = p["number"]
    text(c, n, W / 2, 860, "sans", fit_size(n, "sans", 230, 760), ACCENT, a, dy=(1 - k) * 30)
    text(c, p["label"], W / 2, 980, "sans", fit_size(p["label"], "sans", 62, 760), INK, out_cubic(prog(t, 0.25, 0.35)))
    if p.get("sub"):
        text(c, p["sub"], W / 2, 1090, "serif", 46, MUTED, out_cubic(prog(t, 0.45, 0.35)))


def seg_comment(c, t, d, p, clip):
    """CTA de comentário: a palavra-chave em destaque."""
    a = out_cubic(prog(t, 0, 0.2)); k = out_back(prog(t, 0.12, 0.5))
    text(c, p.get("top", "COMENTA"), W / 2, 700, "sans", 110, INK, a, dy=(1 - a) * 20)
    kw = p["keyword"]; ks = fit_size(kw, "sans", 170, 800); f = font("sans", ks); tw = f.measureText(kw)
    rrect(c, W / 2 - tw / 2 - 60, 770, tw + 120, 230, 60, ACCENT, min(1, k), shadow=True, scale=0.8 + 0.2 * k)
    text(c, kw, W / 2, 885 + ks * 0.36, "sans", ks, WHITE, min(1, k))
    text(c, p.get("sub", ""), W / 2, 1110, "serif", 52, MUTED, out_cubic(prog(t, 0.4, 0.35)))


SEGMENTS = {"price": seg_price, "screen": seg_screen, "facts": seg_facts, "cta": seg_cta,
            "hook": seg_hook, "stat": seg_stat, "comment": seg_comment}


# ------------------------------------------------------------------ cabeçalho e legendas
def header(c, t, tool):
    k = out_cubic(prog(t, 0.05, 0.6))
    text(c, "ferramenta open source", W / 2, 215, "serif", 42, MUTED, k)
    f = font("sans", 62)
    half = f.measureText(tool) / 2
    tile(c, W / 2 - half - 112, 272, 84, tool[:1].upper(), ACCENT, k,
         scale=0.8 + 0.2 * out_back(prog(t, 0.05, 0.5)))
    text(c, tool, W / 2 + 46, 334, "sans", 62, INK, k, dy=(1 - k) * 14)


def captions(c, t, chunks):
    # só uma legenda por vez: a mais recente que já começou
    live_i = max((i for i, ch in enumerate(chunks) if ch[0][1] - 0.08 <= t), default=None)
    for i, ch in enumerate(chunks):
        if i != live_i:
            continue
        a0, b0 = ch[0][1], ch[-1][2]
        nxt = chunks[i + 1][0][1] if i + 1 < len(chunks) else b0 + 0.4
        if t > min(b0 + 0.3, nxt):
            continue
        a = out_cubic(prog(t, a0 - 0.08, 0.1))
        words = [w for w, _, _ in ch]
        size = fit_size(" ".join(words), "sans", 80, 940)
        f = font("sans", size)
        gap = f.measureText(" ")
        total = sum(f.measureText(w) for w in words) + gap * (len(words) - 1)
        x = W / 2 - total / 2
        y = 1430      # acima da faixa que a UI do TikTok/Reels cobre
        c.drawRoundRect(skia.Rect.MakeXYWH(x - 34, y - size * 0.92, total + 68, size * 1.42), 26,
                        26, paint(WHITE, 0.88 * a, blur=0))
        for w, wa, wb in ch:
            live = wa - 0.05 <= t <= wb + 0.05
            text(c, w, x, y, "sans", size, ACCENT if live else INK, a, align="left")
            x += f.measureText(w) + gap


def handle(c, t, who, total):
    a = out_cubic(prog(t, 0.6, 0.6)) * (1 - in_out(prog(t, total - 0.4, 0.3)))
    text(c, who, W / 2, 126, "sansm", 36, MUTED, a * 0.85)


# ------------------------------------------------------------------ render
def render(man, work: Path, out: Path) -> Path:
    work.mkdir(parents=True, exist_ok=True)
    voice = work / "voice.wav"
    total = P.prepare_voice(Path(man["voice"]), voice)
    words = P.word_times(man["narration"], P.speech_intervals(voice, total))
    chunks = P.caption_chunks(words, man.get("caption_words", 3), 20)

    segs = man["segments"]
    starts = anchor(man["narration"], words, segs)
    starts[0] = 0.0
    ends = starts[1:] + [total]
    clips: dict[str, Clip] = {}

    def clip_of(seg):
        path = seg.get("clip") or man.get("clip")
        if not path:
            return None
        if path not in clips:
            clips[path] = Clip(Path(path), work)
        return clips[path]

    global ACCENT
    ACCENT = hex_rgb(man.get("accent", "#E8602C"))
    bg = Background(glow=tuple(int(255 - (255 - ch) * 0.25) for ch in ACCENT))
    surf = skia.Surface(W, H)
    c = surf.getCanvas()
    arr = np.empty((H, W, 4), np.uint8)
    info = skia.ImageInfo.Make(W, H, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType)
    n = int(total * FPS)
    proc = subprocess.Popen(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an",
         "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
         str(work / "video.mp4")], stdin=subprocess.PIPE)

    for i in range(n):
        t = i / FPS
        bg.draw(c, t)
        if man.get("header", True):
            header(c, t, man["tool"])
        k = max((j for j, s in enumerate(starts) if t >= s), default=0)
        lt = t - starts[k]
        pz = 1 + 0.045 * (1 - out_cubic(prog(lt, 0, 0.22))) if k else 1.0
        c.save(); c.translate(W / 2, H / 2); c.scale(pz, pz); c.translate(-W / 2, -H / 2)
        SEGMENTS[segs[k]["kind"]](c, lt, ends[k] - starts[k], segs[k], clip_of(segs[k]))
        c.restore()
        if k and lt < 0.12:
            c.drawRect(skia.Rect.MakeWH(W, H), paint(WHITE, 0.45 * (1 - lt / 0.12)))
        captions(c, t, chunks)
        handle(c, t, man.get("handle", ""), total)
        surf.readPixels(info, arr, W * 4)
        proc.stdin.write(arr.tobytes())
        if i % 120 == 0:
            print(f"  frame {i}/{n}", flush=True)
    proc.stdin.close()
    proc.wait()

    cuts = [s for s in starts[1:]]
    ins, filt, labels = P.whoosh_inputs(cuts)
    ins = [str(x) for x in ins]
    for j in range(len(cuts)):
        filt[j] = filt[j].replace(f"{{n{j}}}", str(j + 2))
    music = None
    if man.get("music", True):
        music = work / "music.wav"
        make_music(music, total + 0.5, man.get("bpm", 104))
        ins += ["-i", str(music)]
    mi = len(cuts) + 2
    if music:
        pre = (f"[1:a]aformat=channel_layouts=stereo,asplit=2[v][sc];"
               f"[{mi}:a]aformat=channel_layouts=stereo,volume=0.32[m0];"
               f"[m0][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=350[m];")
        mix = pre + f"[v][m]{labels}amix=inputs={len(cuts) + 2}:normalize=0,alimiter=limit=0.95[a]"
    else:
        mix = f"[1:a]volume=1.0,aformat=channel_layouts=stereo[v];[v]{labels}amix=inputs={len(cuts) + 1}:normalize=0[a]" \
            if cuts else "[1:a]aformat=channel_layouts=stereo[a]"
    chain = ";".join(filt + [mix]) if filt else mix

    out.mkdir(parents=True, exist_ok=True)
    final = out / f"{man['tool'].lower()}_9x16.mp4"
    P.run(["ffmpeg", "-loglevel", "error", "-y", "-i", work / "video.mp4", "-i", voice, *ins,
           "-filter_complex", chain, "-map", "0:v", "-map", "[a]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", final])
    return final


def make_music(path: Path, seconds: float, bpm: int = 104, sr: int = 44100) -> None:
    """Batida lo-fi discreta (kick, hat, acorde suave) para ficar por baixo da narração."""
    n = int(seconds * sr); t = np.arange(n) / sr
    out = np.zeros(n)
    beat = 60.0 / bpm
    rng = np.random.default_rng(7)
    def env(length, decay):
        x = np.arange(int(length * sr)) / sr
        return np.exp(-x / decay)
    kick_len = 0.35
    kx = np.arange(int(kick_len * sr)) / sr
    kick = np.sin(2 * np.pi * (48 + 90 * np.exp(-kx / 0.035)) * kx) * env(kick_len, 0.11)
    hat = rng.normal(0, 1, int(0.06 * sr)) * env(0.06, 0.012)
    hat = np.diff(hat, prepend=0)
    chords = [[220.0, 261.6, 329.6], [196.0, 246.9, 293.7], [174.6, 220.0, 261.6], [196.0, 246.9, 329.6]]
    b = 0
    while b * beat < seconds:
        i = int(b * beat * sr)
        if b % 2 == 0:
            seg = kick[: max(0, min(len(kick), n - i))]; out[i:i + len(seg)] += 0.9 * seg
        hi = int((b + 0.5) * beat * sr)
        if hi < n:
            seg = hat[: max(0, min(len(hat), n - hi))]; out[hi:hi + len(seg)] += 0.22 * seg
        if b % 4 == 0:
            ch = chords[(b // 4) % len(chords)]
            L = int(4 * beat * sr); seg_t = np.arange(min(L, n - i)) / sr
            pad = sum(np.sin(2 * np.pi * f * seg_t) + 0.3 * np.sin(2 * np.pi * 2 * f * seg_t) for f in ch)
            pad *= np.minimum(1, seg_t / 0.4) * np.exp(-seg_t / 3.0) * 0.07
            out[i:i + len(pad)] += pad
        b += 1
    fade = int(0.6 * sr); out[-fade:] *= np.linspace(1, 0, fade); out[:int(0.05 * sr)] *= np.linspace(0, 1, int(0.05 * sr))
    out /= max(1e-6, np.abs(out).max()) / 0.8
    import wave
    data = (np.stack([out, out], 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(data.tobytes())


def anchor(narration, words, segs):
    from .editorial_short import anchor_times
    return anchor_times(narration, words, segs)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", default="outputs/tools")
    ap.add_argument("--work", default="/tmp/toolshort")
    a = ap.parse_args(argv)
    man = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    print(render(man, Path(a.work), Path(a.out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
