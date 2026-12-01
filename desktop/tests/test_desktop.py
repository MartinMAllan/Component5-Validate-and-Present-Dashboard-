import os

import numpy as np
import pytest
from PIL import Image

import glass
from theme import THEME, contrast


def card_colours(size=(1920, 1080)):
    bg = glass.make_background(size)
    colours = []
    for x in range(0, size[0] - 400, 160):
        for y in range(0, size[1] - 300, 120):
            img = glass.glass_card(bg, (x, y, x + 400, y + 300), 28).crop((12, 12, 388, 288))
            arr = np.asarray(img.convert("RGB"), dtype=float).reshape(-1, 3)
            light = np.percentile(arr.mean(axis=1), 95)
            colours.append("#%02x%02x%02x" % tuple(int(v) for v in arr[np.argmin(abs(arr.mean(axis=1) - light))]))
    return colours


def test_background_and_card_shapes():
    bg = glass.make_background((1920, 1080))
    card = glass.glass_card(bg, (100, 100, 500, 400), 28)
    assert card.size == (400, 300) and card.mode == "RGBA"
    assert card.getpixel((0, 0))[3] == 0 and card.getpixel((200, 150))[3] == 255


def test_text_contrast_on_glass():
    worst = min(min(contrast(c, THEME["colors"]["text"]), contrast(c, THEME["colors"]["muted"])) for c in card_colours())
    assert worst >= 4.5, worst


def test_text_contrast_on_highlight_cards():
    for bg in (THEME["glass"]["highlight_top"], THEME["glass"]["highlight_bottom"]):
        assert contrast(bg, THEME["colors"]["highlight_text"]) >= 4.5
        assert contrast(bg, THEME["colors"]["highlight_muted"]) >= 4.5
    assert contrast(THEME["colors"]["accent"], THEME["colors"]["accent_text"]) >= 4.5


def test_gauges_render_at_requested_size():
    for img in (glass.arc_gauge(200, 0.6), glass.dial(240, 0.4), glass.arc_gauge(180, 1.0, start=-90, sweep=360, knob=False)):
        assert img.mode == "RGBA" and img.width in (180, 200, 240)


def test_line_chart_is_transparent():
    img = glass.line_chart(400, 200, ["a", "b", "c"], [("x", [0.1, 0.2, 0.15], 0, False)])
    assert img.size == (400, 200) and img.getpixel((2, 2))[3] == 0


def test_scaling():
    from main_scale import scale_for
    assert scale_for(3840, 2160) == 2.0 and scale_for(1920, 1080) == 1.0


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="needs a display")
def test_app_renders_every_screen():
    import main
    app = main.App()
    app.root.geometry("1920x1080+0+0")
    done = []

    def step(keys):
        if not keys:
            done.append(True)
            app.root.destroy()
            return
        app.navigate(keys[0])
        app.root.after(1500, lambda: step(keys[1:]))
    app.root.after(1500, lambda: step(list(main.NAV)))
    app.run()
    assert done
