#!/usr/bin/env python3
"""webp.py liste.json ziel.webp breite qualität – Einzelbild oder Animation (braucht Pillow)."""
import json
import sys

from PIL import Image

liste, ziel, breite, q = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
bilder = json.load(open(liste))


def laden(datei):
    im = Image.open(datei).convert("RGB")
    return im.resize((breite, round(im.height * breite / im.width)), Image.LANCZOS) if im.width != breite else im


frames = [laden(b["datei"]) for b in bilder]
extra = {}
if len(frames) > 1:
    extra = {"save_all": True, "append_images": frames[1:], "duration": [round(b["dauer"] * 1000) for b in bilder], "loop": 0}
frames[0].save(ziel, "WEBP", quality=q, method=5, **extra)
