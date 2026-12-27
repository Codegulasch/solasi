#!/usr/bin/env python3
"""Baut die Vorschau aus der echten Oberfläche: docs/demo/index.html = App-Seite + Aufzeichnung + demo.js.

Daten neu aufzeichnen (braucht aiohttp):  python3 tools/vorschau/aufnehmen.py . docs/demo/daten.js
Seite neu bauen:                          python3 tools/vorschau/bauen.py
"""
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
html = open(os.path.join(ROOT, "solasi/app/static/index.html"), encoding="utf-8").read()
kopf = '<script src="daten.js"></script><script src="demo.js"></script>\n'
assert "<script>" in html
html = html.replace("<script>", kopf + "<script>", 1)
open(os.path.join(ROOT, "docs/demo/index.html"), "w", encoding="utf-8").write(html)
open(os.path.join(ROOT, "docs/.nojekyll"), "w").close()
print("docs/demo/index.html geschrieben")
