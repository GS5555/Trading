"""Rebuilds frontend/index.html from the parts in dev_src (edit a part, then run: python build_frontend.py)."""
import pathlib
root = pathlib.Path(__file__).parent; src = root / "dev_src"
parts = ["part1.html", "part2.js", "part3a.js", "part3b.js", "part3c.js", "part3d.js"]
(root / "frontend" / "index.html").write_text("".join((src / p).read_text(encoding="utf-8") for p in parts), encoding="utf-8")
print("frontend/index.html rebuilt from", len(parts), "parts")
