# UPSC Tracker

A personal progress tracker for UPSC Mains: daily answer-writing log, tests, PYQ answer bank (GS 1–4, PSIR 1–2) with Word/PDF export, and a study timer.

## Structure

- `index.html` — the built site (served as-is; no build step needed to host)
- `src/template.html` — page source with a `__BANK__` placeholder
- `src/bank.json` — the Mains PYQ question bank
- `src/prelims.json` — the Prelims PYQ bank (1,296 questions, 2013–2025, with answers and explanations); copied to `prelims.json` on build and loaded when the Prelims tab opens
- `src/sfg.js` — the SFG paper reader: turns a ForumIAS "Question based analysis" PDF into questions, your answers, the key and solutions (inlined into the page on build)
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

## SFG analysis (Prelims → SFG analysis)

Upload the ForumIAS "Question based analysis" page saved as a PDF. The page reads it in the browser with pdf.js (no upload to any server): question text, options, the key (the option marked "Got it right"), your answer (the option marked "marked this" when wrong; otherwise the key, until you mark it as not attempted on the check screen), difficulty, the share of candidates who got it right, your surety and the solution. A check screen shows the totals before anything is saved.

The analysis PDF prints a skipped question exactly like a right one, so the check screen shows every question number and you tap the ones you left blank.

Scores, reasons and notes sync in `tracker_state`. The question text of each test is kept in IndexedDB and in the `sfg_papers` table (run `supabase/schema.sql` once to create it).

The reader is one "engine" in `src/sfg.js`. To use an AI model instead, put a small server function in front of the model (it holds the API key), set `AI.endpoint` to its address, and have it return the same JSON shape described at the top of `src/sfg.js`. Nothing else changes.
