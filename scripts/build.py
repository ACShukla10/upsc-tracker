#!/usr/bin/env python3
"""Build index.html from src/template.html.

- embeds src/bank.json (the PYQ bank) and src/sfg.js (the SFG paper reader)
- fills in the Supabase project URL and publishable key from src/config.json
  (both are public by design; your data is protected by the row-level
  security rules in supabase/schema.sql). Without a config the site runs
  in browser-only mode.

Usage: python3 scripts/build.py            -> index.html
       python3 scripts/build.py --local OUT  -> OUT, browser-only (no sync), for testing
"""
import base64
import json
import pathlib
import sys

root = pathlib.Path(__file__).resolve().parent.parent
template = (root / "src" / "template.html").read_text(encoding="utf-8")
bank = json.loads((root / "src" / "bank.json").read_text(encoding="utf-8"))
cfg_path = root / "src" / "config.json"
cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}

for ph in ("__BANK__", "__SB_URL__", "__SB_KEY__", "/*__SFG_JS__*/"):
    if template.count(ph) != 1:
        raise SystemExit(f"template.html must contain exactly one {ph}")

url = str(cfg.get("supabaseUrl", "")).strip().rstrip("/")
key = str(cfg.get("supabasePublishableKey", "")).strip()
def is_secret(k):
    if k.startswith("sb_secret_"):
        return True
    parts = k.split(".")
    if len(parts) == 3:  # legacy JWT keys: refuse the service_role one
        try:
            pad = "=" * (-len(parts[1]) % 4)
            return json.loads(base64.urlsafe_b64decode(parts[1] + pad)).get("role") == "service_role"
        except Exception:
            return False
    return False

if is_secret(key):
    raise SystemExit("That is a secret key. Use the publishable (anon) key only.")
for v in (url, key):
    if any(c in v for c in "'\"\\<>\n"):
        raise SystemExit("config.json values contain invalid characters")

sfg_js = (root / "src" / "sfg.js").read_text(encoding="utf-8")
if "</script" in sfg_js.lower():
    raise SystemExit("src/sfg.js must not contain </script>")
local = "--local" in sys.argv
if local:
    url = key = ""
bank_json = json.dumps(bank, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
out = template.replace("/*__SFG_JS__*/", sfg_js).replace("__SB_URL__", url).replace("__SB_KEY__", key).replace("__BANK__", bank_json)
dest = pathlib.Path(sys.argv[sys.argv.index("--local") + 1]).resolve() if local else root / "index.html"
dest.write_text(out, encoding="utf-8")
if local:
    print("Built", dest, "(browser-only)")
    raise SystemExit(0)
pre = root / "src" / "prelims.json"
if pre.exists():
    bankp = json.loads(pre.read_text(encoding="utf-8"))
    assert len(bankp["q"]) > 1000 and len({q["id"] for q in bankp["q"]}) == len(bankp["q"])
    (root / "prelims.json").write_text(json.dumps(bankp, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("Built index.html" + (" (sync on)" if url and key else " (browser-only)"))
