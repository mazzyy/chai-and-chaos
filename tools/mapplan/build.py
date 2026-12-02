"""Inline plan.js and build/mapplan/karachi.json into the page -> build/mapplan/mini-pakistan.html"""
from pathlib import Path
R = Path(__file__).resolve().parents[2]; H = Path(__file__).parent
page = (H / "template.html").read_text().replace("/*PLAN*/", (H / "plan.js").read_text()).replace("/*GEO*/", (H / "geo.js").read_text()).replace("/*KARACHI*/", (R / "build/mapplan/karachi.json").read_text())
(R / "build/mapplan/mini-pakistan.html").write_text(page); print(len(page) // 1024, "KB")
