# Quarterly catalog update (runs on the 1st of Jan, Apr, Jul, Oct)

Work in this repository only. Follow `SCHEMA.md` exactly.

1. **Re-check sources.** Run `py -I build_catalog.py` then `py -I verify_sources.py`.
   For every line `NOT FOUND ON SOURCE:` in `verify_report.txt`, open that entry's source page yourself.
   If the code is really not there any more (page changed or removed), remove the entry from `src/`.
   Never "fix" an entry from memory.
2. **Add new information** - at most ~40 new entries per run, spread across groups. Look for codes and
   official troubleshooting articles that are missing from `src/<group>.json` (new model lines, error
   codes added to manufacturer support pages, brands' newly published manuals). Same rules:
   - only the manufacturer's own sites/documents that you actually opened;
   - plain words, facts only; part numbers only when the official source prints them;
   - `appliesTo` whenever the source limits the code to certain models/boards;
   - `verified` = today's date.
   Skip rules for fetching: no connection in 30 s or no data in 60 s -> skip; 404/410/401/403 -> skip;
   429 -> wait 60 s and retry once; 5xx -> retry twice; never download files over 1 GB.
3. **Bump the version** in `VERSION` by 0.5 (e.g. 1.0 -> 1.5, 1.5 -> 2.0).
4. Run `py -I build_catalog.py`. It must finish; read `build_report.txt` - entries it dropped stay
   out unless you fix them from an official source.
5. Commit everything (src/, dist/, VERSION, reports) with a message like
   `Catalog 1.5: +N entries, -M removed (quarterly update YYYY-MM-DD)` and push to `main`.
   Never force-push.
6. If anything blocks the run (sites down, nothing new), still do step 1 and commit the reports
   without bumping the version, and say why in the commit message.
