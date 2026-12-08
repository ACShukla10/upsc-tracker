#!/usr/bin/env python3
"""Build index.html by embedding src/bank.json into src/template.html.

Usage: python3 scripts/build.py
"""
import json
import pathlib

root = pathlib.Path(__file__).resolve().parent.parent
template = (root / "src" / "template.html").read_text(encoding="utf-8")
bank = json.loads((root / "src" / "bank.json").read_text(encoding="utf-8"))

if template.count("__BANK__") != 1:
    raise SystemExit("template.html must contain exactly one __BANK__ placeholder")

bank_json = json.dumps(bank, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
(root / "index.html").write_text(template.replace("__BANK__", bank_json), encoding="utf-8")
print("Built index.html")
