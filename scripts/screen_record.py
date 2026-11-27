"""Grava a tela de uma UI HTML local com Playwright (cursor, cliques e drag visíveis).

Uso:
    python3 scripts/screen_record.py screencaps/docuseal/index.html /tmp/rec

Gera <out>/<nome>.webm e, se o ffmpeg existir, <out>/<nome>.mp4.
"""
import math
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

W, H = 1600, 1000


def ease(t: float) -> float:
    return 3 * t * t - 2 * t * t * t


class Cursor:
    """Move o ponteiro em curva suave para que a gravação pareça uso humano."""

    def __init__(self, page, x=W // 2, y=H + 60):
        self.page = page
        self.x, self.y = x, y

    def to(self, x, y, duration=0.75, steps=None):
        steps = steps or max(12, int(duration * 60))
        x0, y0 = self.x, self.y
        for i in range(1, steps + 1):
            t = ease(i / steps)
            self.page.mouse.move(x0 + (x - x0) * t, y0 + (y - y0) * t)
            time.sleep(duration / steps)
        self.x, self.y = x, y

    def click(self, x, y, duration=0.75, settle=0.45):
        self.to(x, y, duration)
        self.page.mouse.down()
        time.sleep(0.09)
        self.page.mouse.up()
        time.sleep(settle)


def box(page, selector):
    b = page.locator(selector).bounding_box()
    return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2


def script(page, cur: Cursor):
    """Roteiro da gravação do DocuSeal."""
    time.sleep(1.1)

    # 1. olhar a lista de documentos
    cur.to(760, 520, 1.0)
    time.sleep(0.5)
    cur.to(640, 690, 0.7)
    time.sleep(0.8)

    # 2. abrir um documento novo
    cur.click(*box(page, "#newdoc"), duration=0.9, settle=0.3)
    page.evaluate("showEditor()")
    time.sleep(1.3)

    # 3. arrastar o campo de assinatura para o documento
    fx, fy = box(page, "#fsig")
    cur.to(fx, fy, 0.8)
    time.sleep(0.35)
    page.mouse.down()
    page.evaluate("startDrag()")
    time.sleep(0.25)
    dx, dy = box(page, "#drop")
    cur.to(dx + 120, dy - 60, 0.6)
    cur.to(dx, dy, 0.75)
    time.sleep(0.5)
    page.evaluate("endDrag()")
    page.mouse.up()
    time.sleep(1.5)

    # 4. voltar e ver o status virar assinado
    page.evaluate("showList()")
    time.sleep(0.9)
    cur.to(1050, 430, 0.8)
    time.sleep(0.6)
    page.evaluate("markSigned('st2')")
    time.sleep(0.9)
    page.evaluate("markSigned('st4')")
    time.sleep(1.6)


def main(html: str, outdir: str):
    html_path = Path(html).resolve()
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    name = html_path.parent.name

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", args=["--force-device-scale-factor=1"])
        ctx = browser.new_context(
            viewport={"width": W, "height": H},
            device_scale_factor=1,
            record_video_dir=str(out),
            record_video_size={"width": W, "height": H},
        )
        page = ctx.new_page()
        page.goto(html_path.as_uri())
        page.wait_for_timeout(700)
        script(page, Cursor(page))
        video = page.video
        ctx.close()
        browser.close()
        src = Path(video.path())

    webm = out / f"{name}.webm"
    if src != webm:
        src.replace(webm)
    mp4 = out / f"{name}.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(webm),
         "-r", "30", "-c:v", "libx264", "-preset", "slow", "-crf", "17",
         "-pix_fmt", "yuv420p", str(mp4)],
        check=True,
    )
    print(webm)
    print(mp4)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "/tmp/rec")
