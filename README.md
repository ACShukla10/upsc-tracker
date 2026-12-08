# UPSC Tracker

A personal progress tracker for UPSC Mains: daily answer-writing log, tests, PYQ answer bank (GS 1–4, PSIR 1–2) with Word/PDF export, and a study timer.

## Structure

- `index.html` — the built site (served as-is; no build step needed to host)
- `src/template.html` — page source with a `__BANK__` placeholder
- `src/bank.json` — the PYQ question bank
- `scripts/build.py` — embeds the bank into the template to produce `index.html`

## Editing

Change `src/template.html` or `src/bank.json`, then run:

```
python3 scripts/build.py
```

Data is currently stored in the browser (localStorage + IndexedDB). A hosted database is planned.
