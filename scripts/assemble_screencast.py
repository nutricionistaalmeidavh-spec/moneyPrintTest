"""Monta as gravações (screencast CDP ou captura de janela) em MP4 30fps."""
import json, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

def cdp(name, out):
    d = Path(name); meta = json.loads(next(d.glob("*.json")).read_text())
    st = meta["stamps"]; t0 = meta["t0"]
    lines = []
    for i, (n, ts) in enumerate(st):
        nxt = st[i + 1][1] if i + 1 < len(st) else ts + 0.5
        lines.append(f"file '{n}.jpg'\nduration {max(0.001, nxt - ts):.4f}")
    lines.append(f"file '{st[-1][0]}.jpg'")
    (d / "list.txt").write_text("\n".join(lines) + "\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(d / "list.txt"),
                    "-vf", "fps=30,scale=1600:1000:flags=lanczos,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "16", out], check=True)
    marks = {k: round(v - (st[0][1] - t0), 3) for k, v in meta["marks"].items()}
    print(out, "marks(video s):", marks)

CUR = [(0, 0), (0, 22), (6, 17), (10, 26), (13, 25), (9, 16), (16, 16)]
def cursor(draw, x, y):
    pts = [(x + a, y + b) for a, b in CUR]
    draw.polygon(pts, fill="white", outline="black")

def window(name, out, mask_until=None, mask_boxes=()):
    d = Path(name); rows = [l.split(",") for l in (d / f"{name}.csv").read_text().split("\n") if l.strip()]
    rows = [(r[0], float(r[1]), int(r[2]), int(r[3]), int(r[4])) for r in rows]
    tmp = d / "ov"; tmp.mkdir(exist_ok=True)
    clicks = [t for _, t, _, _, c in rows if c]
    for n, t, x, y, c in rows:
        im = Image.open(d / f"{n}.jpg").convert("RGB")
        if mask_until is not None and t < mask_until:
            for (bx, by, bw, bh) in mask_boxes:
                reg = im.crop((bx, by, bx + bw, by + bh)).filter(ImageFilter.GaussianBlur(9))
                im.paste(reg, (bx, by))
                ImageDraw.Draw(im).rounded_rectangle((bx, by, bx + bw, by + bh), 6, fill=(225, 228, 235))
        dr = ImageDraw.Draw(im, "RGBA")
        for ct in clicks:
            if 0 <= t - ct < 0.45:
                k = (t - ct) / 0.45; r = 10 + 26 * k
                dr.ellipse((x - r, y - r, x + r, y + r), fill=(132, 72, 236, int(110 * (1 - k))))
        cursor(dr, x, y)
        im.save(tmp / f"{n}.jpg", quality=92)
    lines = []
    for i, (n, t, *_ ) in enumerate(rows):
        nxt = rows[i + 1][1] if i + 1 < len(rows) else t + 0.5
        lines.append(f"file 'ov/{n}.jpg'\nduration {max(0.001, nxt - t):.4f}")
    lines.append(f"file 'ov/{rows[-1][0]}.jpg'")
    (d / "list.txt").write_text("\n".join(lines) + "\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(d / "list.txt"),
                    "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "16", out], check=True)
    print(out, "clicks:", [round(c, 2) for c in clicks])

if __name__ == "__main__":
    cdp("frames_ospos_venda", "ospos_real.mp4")
    cdp("frames_traccar_frota", "traccar_real.mp4")
    # tarja no ID e na senha de uso único (só enquanto a tela inicial está visível)
    window("frames_rustdesk", "rustdesk_real.mp4", mask_until=5.75, mask_boxes=[(34, 145, 130, 32), (34, 212, 92, 26)])
