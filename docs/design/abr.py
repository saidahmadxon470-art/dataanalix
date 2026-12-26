"""Draws the background of the site: silk atlas ("abr" means cloud) seen through frosted glass.

Atlas is woven from threads that were dyed in bundles, so its shapes run at the edges along the
thread. The same is done here: the blur is much stronger downwards than sideways. Being blurred
already, the picture lets cards be plain translucent white: the browser has nothing to blur while
a page is scrolled, which matters on a cheap phone.

    python docs/design/abr.py light > abr-light.svg

Then rendered at 1600 x 1000 with any browser and saved as WebP in apps/web/src/app/.
"""

import sys

THEMES = {
    # base, base at the bottom, then the dyes: turquoise, water lily, saffron, pomegranate, thread
    "light": ("#e6f1f4", "#ecebfa", "#5cc9c6", "#8298f3", "#ffc56b", "#f38a9d", "#ffffff", 0.58),
    "dark": ("#0a1a24", "#10142e", "#0e6466", "#2a3a8e", "#6b4c17", "#6f2640", "#0b1824", 0.55),
}
WIDTH, HEIGHT = 1600, 1000


def almond(x: float, y: float, w: float, h: float, colour: str) -> str:
    """A tall shape with pointed ends, the leaf of the pattern."""
    return (
        f'<path d="M{x} {y - h} C{x + w * 1.25} {y - h * 0.35} {x + w * 1.25} {y + h * 0.35}'
        f" {x} {y + h} C{x - w * 1.25} {y + h * 0.35} {x - w * 1.25} {y - h * 0.35} {x}"
        f' {y - h}z" fill="{colour}"/>'
    )


def draw(theme: str) -> str:
    top, bottom, turquoise, lily, saffron, pomegranate, thread, strength = THEMES[theme]
    # Every column repeats one leaf; its neighbour is moved by half a leaf, as on the loom.
    columns = [
        (turquoise, thread, lily), (saffron, thread, pomegranate), (lily, thread, turquoise),
        (turquoise, thread, saffron), (pomegranate, thread, lily), (lily, thread, turquoise),
        (saffron, thread, turquoise),
    ]  # fmt: skip
    step, shapes = WIDTH / (len(columns) - 1), []
    for number, (outer, middle, core) in enumerate(columns):
        x = number * step
        for leaf in range(-1, 4):
            y = leaf * 430 + (215 if number % 2 else 0) + 60
            shapes += [
                almond(x, y, 104, 236, outer),
                almond(x, y, 62, 158, middle),
                almond(x, y, 34, 92, core),
            ]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}"'
        f' height="{HEIGHT}"><defs><linearGradient id="b" x1="0" y1="0" x2="0.35" y2="1">'
        f'<stop stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>'
        '<filter id="abr" x="-20%" y="-20%" width="140%" height="140%">'
        '<feGaussianBlur stdDeviation="24 62"/></filter></defs>'
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="url(#b)"/>'
        f'<g filter="url(#abr)" opacity="{strength}">{"".join(shapes)}</g></svg>'
    )


if __name__ == "__main__":
    print(draw(sys.argv[1] if len(sys.argv) > 1 else "light"))
