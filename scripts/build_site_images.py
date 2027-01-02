"""Render the link-preview card, app icons and page-sized images with Playwright's Chromium.

    uv run python scripts/build_site_images.py

Writes, under beara_bones/home/static/home/:
    images/og-card.png             1200x630 preview for links shared on Mastodon, chats, etc.
    images/og-me.png               the same for /about/me: the portrait, without words
    icons/apple-touch-icon.png     180x180, opaque (iOS rounds the corners itself)
    icons/icon-192.png, icon-512.png
    icons/icon-maskable-512.png    full-bleed background, artwork inside the safe zone
    images/tukibill-604.webp       hero mascot at 2x (it shows at ~406 CSS px; 604 is the source)
    images/tukibill-420.webp       hero mascot at 1x, and the error pages' face
    images/tukibill-104.webp       footer avatar (52 CSS px at 2x)
    images/tukibill-64.png         favicon
    images/itsbillw-logo-106.webp  header logo (53x44 CSS px at 2x)

The PNG originals stay in the repo as sources; pages use the sized copies.

Needs the dev dependencies and a browser: ``uv run playwright install chromium``.
Re-run after changing the mascot image or the brand colours.
"""

import base64
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

REPO = Path(__file__).resolve().parent.parent
STATIC = REPO / "beara_bones" / "home" / "static" / "home"
MASCOT = STATIC / "images" / "tukibill-icon.png"
LOGO = STATIC / "images" / "itsbillw-logo.png"

BRAND = "#306263"
ACCENT = "#5ba3a6"
LILAC = "#a78bfa"
CORAL = "#ff7a59"
MINT = "#5ee0b5"
FONT = 'ui-rounded, "Nunito", "Varela Round", system-ui, sans-serif'


def data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


# What both preview cards share: the dark page with its three glows, and the portrait in a ring.
CARD_STYLE = f"""
  * {{ box-sizing: border-box; margin: 0; }}
  body {{ width: 1200px; height: 630px; overflow: hidden; font-family: {FONT};
    background: #10191a; color: #e8eeef; position: relative; }}
  .blob {{ position: absolute; border-radius: 50%; filter: blur(70px); opacity: .55; }}
  .b1 {{ width: 520px; height: 520px; left: -140px; top: -180px; background: {ACCENT}; }}
  .b2 {{ width: 460px; height: 460px; right: -120px; top: -60px; background: {LILAC}; }}
  .b3 {{ width: 380px; height: 380px; left: 420px; bottom: -220px; background: {CORAL}; opacity: .4; }}
  .art {{ justify-self: center; width: 400px; height: 400px; border-radius: 50%;
    background: #fff; border: 10px solid {ACCENT}; overflow: hidden; display: grid;
    place-items: end center; box-shadow: 0 30px 60px rgba(0,0,0,.45); }}
  .art img {{ width: 112%; margin-bottom: -18px; }}
"""
GLOWS = '<div class="blob b1"></div><div class="blob b2"></div><div class="blob b3"></div>'


def og_me_html(mascot: str) -> str:
    return f"""<!doctype html><html><head><style>{CARD_STYLE}
  body {{ display: grid; place-items: center; }}
  /* Above the glows, and as close up as on the page (about_me.css). */
  .art {{ position: relative; width: 500px; height: 500px; }}
  .art img {{ width: 100%; height: 100%; margin: 0; object-fit: cover; transform: scale(1.45) translateY(8%); }}
</style></head><body>
  {GLOWS}
  <div class="art"><img src="{mascot}" alt=""></div>
</body></html>"""


def og_card_html(mascot: str, logo: str) -> str:
    return f"""<!doctype html><html><head><style>{CARD_STYLE}
  /* The left column's floor places the mascot; without it, it would shift with the chips' width. */
  .card {{ position: absolute; inset: 0; display: grid; grid-template-columns: minmax(579.484375px, 1.35fr) 1fr;
    align-items: center; padding: 0 80px; gap: 40px; }}
  .logo {{ height: 132px; margin-bottom: 34px; filter: drop-shadow(0 10px 30px rgba(0,0,0,.35)); }}
  h1 {{ font-size: 64px; line-height: 1.05; font-weight: 800; letter-spacing: -0.03em; }}
  h1 span {{ background: linear-gradient(100deg, {ACCENT}, {LILAC} 55%, {CORAL});
    -webkit-background-clip: text; background-clip: text; color: transparent; }}
  .chips {{ display: flex; gap: 12px; margin-top: 34px; }}
  .chip {{ padding: 10px 20px; border-radius: 999px; font-size: 24px; font-weight: 700; white-space: nowrap;
    background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.16); }}
  .chip i {{ display: inline-block; width: 12px; height: 12px; border-radius: 50%;
    margin-right: 10px; vertical-align: 2px; }}
  .url {{ position: absolute; right: 80px; bottom: 44px; font-size: 26px; font-weight: 700;
    color: rgba(232,238,239,.7); }}
</style></head><body>
  {GLOWS}
  <div class="card">
    <div>
      <img class="logo" src="{logo}" alt="">
      <h1>A Django playground<br>on a <span>Raspberry Pi.</span></h1>
      <div class="chips">
        <span class="chip"><i style="background:{MINT}"></i>Football data</span>
        <span class="chip"><i style="background:{CORAL}"></i>Self-hosted</span>
      </div>
    </div>
    <div class="art"><img src="{mascot}" alt=""></div>
  </div>
  <div class="url">itsbillw.eu</div>
</body></html>"""


def icon_html(mascot: str, size: int, *, radius: str, inset: float) -> str:
    """Mascot on a brand gradient. `inset` is the share of the canvas the artwork may use."""
    art = round(size * inset)
    # The figure spans ~46% of the image's width; the top of the hair is ~13.5% down.
    img = f"width: {round(art * 1.55)}px; margin-top: {round(art * -0.08)}px;"
    return f"""<!doctype html><html><head><style>
  * {{ margin: 0; box-sizing: border-box; }}
  html, body {{ width: {size}px; height: {size}px; background: transparent; overflow: hidden; }}
  .bg {{ width: {size}px; height: {size}px; border-radius: {radius}; display: grid; place-items: center;
    background: radial-gradient(circle at 30% 20%, {ACCENT}, {BRAND} 70%); }}
  .disc {{ width: {art}px; height: {art}px; border-radius: 50%; background: #fff;
    overflow: hidden; display: flex; justify-content: center; align-items: flex-start; }}
  .disc img {{ flex-shrink: 0; }}
  img {{ {img} }}
</style></head><body><div class="bg"><div class="disc"><img src="{mascot}" alt=""></div></div></body></html>"""


# Each resized copy: (source, width, output name, MIME type, quality).
RESIZED = [
    (MASCOT, 604, "tukibill-604.webp", "image/webp", 0.86),
    (MASCOT, 420, "tukibill-420.webp", "image/webp", 0.86),
    (MASCOT, 104, "tukibill-104.webp", "image/webp", 0.9),
    (MASCOT, 64, "tukibill-64.png", "image/png", 1.0),
    (LOGO, 106, "itsbillw-logo-106.webp", "image/webp", 0.9),
]

# Halve until within 2x of the target, then draw at size: one big jump looks soft and jagged.
RESIZE_JS = """async ({src, width, type, quality}) => {
  const img = new Image();
  img.src = src;
  await img.decode();
  const height = Math.round(width * img.naturalHeight / img.naturalWidth);
  let source = img, w = img.naturalWidth, h = img.naturalHeight;
  const draw = (cw, ch) => {
    const c = document.createElement('canvas');
    c.width = cw; c.height = ch;
    const ctx = c.getContext('2d');
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(source, 0, 0, cw, ch);
    return c;
  };
  while (w / 2 >= width * 2) {
    w = Math.round(w / 2); h = Math.round(h / 2);
    source = draw(w, h);
  }
  return draw(width, height).toDataURL(type, quality);
}"""


def resize(page: Page, src: Path, width: int, out: Path, mime: str, quality: float) -> None:
    url = page.evaluate(RESIZE_JS, {"src": data_uri(src), "width": width, "type": mime, "quality": quality})
    out.write_bytes(base64.b64decode(url.split(",", 1)[1]))
    print(f"Wrote {out.relative_to(REPO)} ({width}px wide, {out.stat().st_size // 1024} KB)")


def render(page: Page, html: str, size: tuple[int, int], out: Path, *, transparent: bool) -> None:
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.set_content(html, wait_until="load")
    out.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(out), omit_background=transparent)
    print(f"Wrote {out.relative_to(REPO)} ({size[0]}x{size[1]})")


def main() -> None:
    mascot, logo = data_uri(MASCOT), data_uri(LOGO)
    icons = STATIC / "icons"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(device_scale_factor=1)
        card = og_card_html(mascot, logo)
        render(page, card, (1200, 630), STATIC / "images" / "og-card.png", transparent=False)
        render(page, og_me_html(mascot), (1200, 630), STATIC / "images" / "og-me.png", transparent=False)
        # iOS draws its own rounded corners and turns transparency black, so this one is square and opaque.
        apple = icon_html(mascot, 180, radius="0", inset=0.78)
        render(page, apple, (180, 180), icons / "apple-touch-icon.png", transparent=False)
        for size in (192, 512):
            icon = icon_html(mascot, size, radius="22%", inset=0.78)
            render(page, icon, (size, size), icons / f"icon-{size}.png", transparent=True)
        # Maskable: the launcher may crop to any shape inside the central 80% circle.
        maskable = icon_html(mascot, 512, radius="0", inset=0.62)
        render(page, maskable, (512, 512), icons / "icon-maskable-512.png", transparent=False)
        page.set_content("<!doctype html><title>resize</title>")
        for src, width, name, mime, quality in RESIZED:
            resize(page, src, width, STATIC / "images" / name, mime, quality)
        browser.close()


if __name__ == "__main__":
    main()
