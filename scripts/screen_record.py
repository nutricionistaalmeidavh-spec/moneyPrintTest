"""Grava a tela de uma UI HTML local com Playwright (cursor, cliques e drag visíveis).

Cada UI vive em screencaps/<nome>/ com um index.html e um take.py que define
run(page, cur, box) — o roteiro de cliques daquela tela.

Uso:
    python3 scripts/screen_record.py screencaps/docuseal /tmp/rec

Gera <out>/<nome>.webm e <out>/<nome>.mp4.
"""
import importlib.util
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


def load_take(folder: Path):
    """Carrega o roteiro take.py da pasta da UI."""
    spec = importlib.util.spec_from_file_location(f"take_{folder.name}", folder / "take.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.run


def main(folder: str, outdir: str):
    folder_path = Path(folder).resolve()
    if folder_path.is_file():
        folder_path = folder_path.parent
    html_path = folder_path / "index.html"
    take = load_take(folder_path)
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    name = folder_path.name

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
        take(page, Cursor(page), lambda sel: box(page, sel))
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
