"""Monochrome palette (FR-019, FR-021, SC-008): only grays in the UI, readable text."""

import re
from pathlib import Path

WEB = Path(__file__).parents[2] / "src" / "reallyhotcues" / "ui" / "web"
COLOR = re.compile(r"#[0-9a-fA-F]{6}\b|rgba?\([^)]*\)")
TEXT_TOKENS = ("--text", "--text-muted", "--text-faint", "--link")
STATUS_TOKENS = ("--ok", "--warn", "--danger")  # each sits on its own --<status>-bg


def tokens() -> dict[str, str]:
    css = re.sub(r"/\*.*?\*/", "", (WEB / "tokens.css").read_text(), flags=re.DOTALL)
    return dict(re.findall(r"(--[\w-]+):\s*([^;]+);", css))


def rgba(value: str) -> tuple[float, float, float, float]:
    if value.startswith("#"):
        return (*(int(value[i : i + 2], 16) for i in (1, 3, 5)), 1.0)
    parts = [float(p) for p in re.findall(r"[\d.]+", value)]
    return (*parts[:3], parts[3] if len(parts) > 3 else 1.0)


def over(top: str, under: tuple[float, float, float]) -> tuple[float, float, float]:
    r, g, b, a = rgba(top)
    return tuple(a * c + (1 - a) * u for c, u in zip((r, g, b), under))


def luminance(rgb) -> float:
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_every_token_color_is_gray():
    for name, value in tokens().items():
        for color in COLOR.findall(value):
            r, g, b, _ = rgba(color)
            assert r == g == b, f"{name} is not gray: {color}"


def test_styles_use_tokens_only():
    assert not COLOR.findall((WEB / "styles.css").read_text())


def test_text_contrast_on_the_surfaces_it_sits_on():
    t = tokens()
    glass = over(t["--glass-strong"], rgba(t["--bg"])[:3])  # the lightest glass panel
    pairs = [(name, glass) for name in TEXT_TOKENS]
    pairs += [(name, over(t[f"{name}-bg"], glass)) for name in STATUS_TOKENS]
    for name, surface in pairs:
        ratio = contrast(rgba(t[name])[:3], surface)
        assert ratio >= 4.5, f"{name} contrast {ratio:.2f} < 4.5"


def test_grid_lines_read_on_the_background():
    t = tokens()
    for name in ("--grid-phrase", "--grid-bar", "--grid-beat"):
        assert contrast(rgba(t[name])[:3], rgba(t["--bg"])[:3]) >= 3, name  # WCAG 1.4.11
