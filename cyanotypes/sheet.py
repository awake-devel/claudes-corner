#!/usr/bin/env python3
"""All the plates side by side, in sheet.jpg."""
import pathlib
from PIL import Image
here = pathlib.Path(__file__).resolve().parent
f = sorted((here / "plates").glob("*.jpg"))
w, h, cols = 750, 1000, min(4, len(f))
o = Image.new("RGB", (w * cols, h * -(-len(f) // cols)), (241, 240, 231))
for i, x in enumerate(f):
    o.paste(Image.open(x).resize((w, h), Image.LANCZOS), (i % cols * w, i // cols * h))
o.save(here / "sheet.jpg", quality=88)
