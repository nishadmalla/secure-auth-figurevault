"""Generates self-hosted SVG box-art for each action figure.

Images are written to ``static/products/`` so they are served from the app's own
origin. This keeps them inside the existing ``img-src 'self' data:`` CSP rule —
no security header needs to change to display them.
"""

import os
from xml.sax.saxutils import escape

ART_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "products")

W, H = 800, 600
BANNER_Y = 512


def _fit_font(text: str, max_px: int, base: int) -> int:
    """Shrink the font size so long names still fit inside the banner."""
    est = base * 0.56 * len(text)
    if est <= max_px:
        return base
    return max(14, int(base * max_px / est))


def _cape(secondary: str, accent: str) -> str:
    # The accent outline keeps near-black capes (Batman) readable on the dark backdrop.
    return (
        f'<path d="M348,205 Q236,300 262,486 L400,340 L538,486 Q564,300 452,205 Z" '
        f'fill="{secondary}" fill-opacity="0.85" stroke="{accent}" stroke-width="3" '
        f'stroke-opacity="0.45"/>'
    )


def _coat(secondary: str, accent: str) -> str:
    tail = (f'fill="{secondary}" fill-opacity="0.9" stroke="{accent}" '
            f'stroke-width="3" stroke-opacity="0.45"')
    return (
        f'<path d="M352,206 L300,300 L312,470 L376,470 L376,300 Z" {tail}/>'
        f'<path d="M448,206 L500,300 L488,470 L424,470 L424,300 Z" {tail}/>'
    )


def _sword(accent: str) -> str:
    return (
        f'<path d="M282,116 L272,24 L286,10 L300,24 L300,116 Z" fill="{accent}"/>'
        f'<rect x="258" y="112" width="52" height="12" rx="5" fill="{accent}" opacity="0.8"/>'
    )


def _aura(accent: str) -> str:
    parts = []
    for i, (rx, ry, op) in enumerate(((250, 250, 0.18), (196, 196, 0.14), (140, 140, 0.12))):
        parts.append(
            f'<ellipse cx="400" cy="300" rx="{rx}" ry="{ry}" fill="none" '
            f'stroke="{accent}" stroke-width="{6 - i}" opacity="{op}"/>'
        )
    return "".join(parts)


def render(character: str, franchise: str, primary: str, secondary: str,
           accent: str, emblem: str, pose: str = "plain", scale: str = "1/6") -> str:
    """Return an SVG string for one figure."""
    character = escape(character)
    franchise = escape(franchise)
    emblem = escape(emblem)
    scale_lbl = escape(f"{scale} SCALE")

    backdrop = ""
    if pose == "cape":
        backdrop = _cape(secondary, accent)
    elif pose == "coat":
        backdrop = _coat(secondary, accent)

    overlay = _sword(accent) if pose == "sword" else ""
    name_size = _fit_font(character, 640, 40)
    sub_size = _fit_font(franchise, 620, 20)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{character} collectible figure">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{primary}" stop-opacity="0.32"/>
      <stop offset="50%" stop-color="#12151c"/>
      <stop offset="100%" stop-color="#0b0d12"/>
    </linearGradient>
    <radialGradient id="glow" cx="50%" cy="44%" r="42%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.30"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="vignette" cx="50%" cy="45%" r="70%">
      <stop offset="55%" stop-color="#000" stop-opacity="0"/>
      <stop offset="100%" stop-color="#000" stop-opacity="0.55"/>
    </radialGradient>
    <linearGradient id="body" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{primary}"/>
      <stop offset="100%" stop-color="{secondary}"/>
    </linearGradient>
  </defs>

  <rect width="{W}" height="{H}" fill="url(#bg)"/>
  <rect width="{W}" height="{H}" fill="url(#glow)"/>
  <rect width="{W}" height="{H}" fill="url(#vignette)"/>

  <!-- comic speed lines -->
  <g stroke="{accent}" stroke-width="2" opacity="0.10">
    <path d="M0,90 L800,10"/><path d="M0,170 L800,70"/>
    <path d="M0,470 L800,380"/><path d="M0,540 L800,440"/>
  </g>
  {_aura(accent)}

  {backdrop}

  <!-- figure -->
  <g stroke="url(#body)" stroke-width="30" stroke-linecap="round" fill="none">
    <path d="M355,215 L305,165 L292,112"/>
    <path d="M445,215 L497,262 L508,322"/>
    <path d="M378,316 L350,404 L338,482"/>
    <path d="M422,316 L456,406 L470,482"/>
  </g>
  <path d="M348,202 L452,202 L428,318 L372,318 Z" fill="url(#body)"/>
  <circle cx="400" cy="152" r="42" fill="url(#body)"/>
  <path d="M366,140 L434,140 L428,162 L372,162 Z" fill="{accent}" opacity="0.85"/>
  <rect x="368" y="296" width="64" height="20" rx="4" fill="{accent}"/>
  <g transform="translate(400,244)">
    <circle r="30" fill="{accent}" opacity="0.9"/>
    <text x="0" y="10" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif"
          font-size="30" font-weight="700" fill="#0b0d12">{emblem}</text>
  </g>
  <ellipse cx="345" cy="486" rx="30" ry="11" fill="{secondary}"/>
  <ellipse cx="466" cy="486" rx="30" ry="11" fill="{secondary}"/>
  {overlay}
  <ellipse cx="400" cy="496" rx="140" ry="16" fill="#000" opacity="0.45"/>

  <!-- collector badges -->
  <g font-family="Segoe UI,Arial,sans-serif">
    <rect x="28" y="26" width="150" height="34" rx="17" fill="#0b0d12" opacity="0.72" stroke="{accent}" stroke-width="1.5"/>
    <text x="103" y="49" text-anchor="middle" font-size="15" font-weight="700" fill="{accent}">COLLECTOR</text>
    <rect x="622" y="26" width="150" height="34" rx="17" fill="#0b0d12" opacity="0.72" stroke="{accent}" stroke-width="1.5"/>
    <text x="697" y="49" text-anchor="middle" font-size="15" font-weight="700" fill="{accent}">{scale_lbl}</text>
  </g>

  <!-- name banner -->
  <rect x="0" y="{BANNER_Y}" width="{W}" height="{H - BANNER_Y}" fill="#0b0d12" opacity="0.9"/>
  <rect x="0" y="{BANNER_Y}" width="{W}" height="4" fill="{accent}"/>
  <g font-family="Segoe UI,Arial,sans-serif" text-anchor="middle">
    <text x="400" y="{BANNER_Y + 44}" font-size="{name_size}" font-weight="700" fill="#ffffff">{character}</text>
    <text x="400" y="{BANNER_Y + 72}" font-size="{sub_size}" fill="{accent}" letter-spacing="2">{franchise}</text>
  </g>
</svg>
"""


def write(slug: str, **kwargs) -> str:
    """Render one figure to ``static/products/<slug>.svg`` and return its web path."""
    os.makedirs(ART_DIR, exist_ok=True)
    path = os.path.join(ART_DIR, f"{slug}.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write(render(**kwargs))
    return f"/static/products/{slug}.svg"
