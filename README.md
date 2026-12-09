# UPSC Tracker

A personal progress tracker for UPSC Mains: daily answer-writing log, tests, PYQ answer bank (GS 1–4, PSIR 1–2) with Word/PDF export, and a study timer.

## Structure

- `index.html` — the built site (served as-is; no build step needed to host)
- `src/template.html` — page source with a `__BANK__` placeholder
- `src/bank.json` — the Mains PYQ question bank
- `src/prelims.json` — the Prelims PYQ bank (1,296 questions, 2013–2025, with answers and explanations); copied to `prelims.json` on build and loaded when the Prelims tab opens
- `src/config.json` — Supabase project URL and publishable key (public by design)
- `supabase/schema.sql` — database table, diagram storage and access rules
- `scripts/build.py` — embeds the bank and config into the template to produce `index.html`

## Editing

Change `src/template.html` or `src/bank.json`, then run:

```
python3 scripts/build.py
```

## Data

Signed in, everything syncs to Supabase: one row per account (`tracker_state`) plus diagram files in the private `diagrams` bucket. The browser keeps a full copy, so the site works offline and syncs when back online. Edits from two devices are merged; if both changed the same field, the device saving last wins that field.

Without `src/config.json` the site runs browser-only.
