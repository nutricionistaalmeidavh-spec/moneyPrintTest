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
WIN = (40, 520, 1000, 700)         # janela da gravação: x, y, w, h
WIN_AR = WIN[2] / WIN[3]


# ------------------------------------------------------------------ gravação
class Clip:
    """Frames da gravação em disco, servidos por tempo com recorte animado."""

    def __init__(self, src: Path, work: Path):
        self.dir = work / f"frames_{src.stem}"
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


def caret(c, x, y, w, h, a=1.0, color=ORANGE):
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
    k = in_out(prog(t, p.get("delay", 0.5), p.get("ramp", 1.8)))
    rect = lerp_rect(z0, z1, k)
    t_clip = p.get("t0", 0) + t * p.get("speed", 1.0)
    lift = (1 - a) * 40

    if p.get("label"):
        la = out_cubic(prog(t, 0.1, 0.4))
        text(c, p["label"], W / 2, 452, "sans", fit_size(p["label"], "sans", 62, 920), INK, la, dy=(1 - la) * 16)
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
    text(c, p.get("sub", ""), W / 2, 1050, "serif", 48, ORANGE, out_cubic(prog(t, 0.7, 0.4)))


SEGMENTS = {"price": seg_price, "screen": seg_screen, "facts": seg_facts, "cta": seg_cta}


# ------------------------------------------------------------------ cabeçalho e legendas
def header(c, t, tool):
    k = out_cubic(prog(t, 0.05, 0.6))
    text(c, "ferramenta open source", W / 2, 215, "serif", 42, MUTED, k)
    f = font("sans", 62)
    half = f.measureText(tool) / 2
    tile(c, W / 2 - half - 112, 272, 84, tool[:1].upper(), ORANGE, k,
         scale=0.8 + 0.2 * out_back(prog(t, 0.05, 0.5)))
    text(c, tool, W / 2 + 46, 334, "sans", 62, INK, k, dy=(1 - k) * 14)


def captions(c, t, chunks):
    for ch in chunks:
        a0, b0 = ch[0][1], ch[-1][2]
        if not (a0 - 0.12 <= t <= b0 + 0.18):
            continue
        a = out_cubic(prog(t, a0 - 0.12, 0.18)) * (1 - in_out(prog(t, b0, 0.16)))
        words = [w for w, _, _ in ch]
        size = fit_size(" ".join(words), "sans", 66, 900)
        f = font("sans", size)
        gap = f.measureText(" ")
        total = sum(f.measureText(w) for w in words) + gap * (len(words) - 1)
        x = W / 2 - total / 2
        y = 1430      # acima da faixa que a UI do TikTok/Reels cobre
        c.drawRoundRect(skia.Rect.MakeXYWH(x - 34, y - size * 0.92, total + 68, size * 1.42), 26,
                        26, paint(WHITE, 0.88 * a, blur=0))
        for w, wa, wb in ch:
            live = wa - 0.05 <= t <= wb + 0.05
            text(c, w, x, y, "sans", size, ORANGE if live else INK, a, align="left")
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
    chunks = P.caption_chunks(words, 4, 26)

    segs = man["segments"]
    starts = anchor(man["narration"], words, segs)
    starts[0] = 0.0
    ends = starts[1:] + [total]
    clip = Clip(Path(man["clip"]), work)

    bg = Background()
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
        header(c, t, man["tool"])
        k = max((j for j, s in enumerate(starts) if t >= s), default=0)
        SEGMENTS[segs[k]["kind"]](c, t - starts[k], ends[k] - starts[k], segs[k], clip)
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
    mix = f"[1:a]volume=1.0,aformat=channel_layouts=stereo[v];[v]{labels}amix=inputs={len(cuts) + 1}:normalize=0[a]" \
        if cuts else "[1:a]aformat=channel_layouts=stereo[a]"
    chain = ";".join(filt + [mix]) if filt else mix

    out.mkdir(parents=True, exist_ok=True)
    final = out / f"{man['tool'].lower()}_9x16.mp4"
    P.run(["ffmpeg", "-loglevel", "error", "-y", "-i", work / "video.mp4", "-i", voice, *ins,
           "-filter_complex", chain, "-map", "0:v", "-map", "[a]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", final])
    return final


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
