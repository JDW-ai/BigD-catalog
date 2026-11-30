# Big D's Digitool - repair catalog

Offline error-code and troubleshooting catalog used by the **Big D's Digitool** Android app
(appliances: washers, dryers, refrigerators, freezers, dishwashers, ranges, microwaves;
HVAC: furnaces, air conditioners, heat pumps).

## Accuracy rules
- Every entry comes **only from the manufacturer's own official sources**: their websites, support
  pages, owner's manuals, installation/service documents they host. No forums, parts retailers,
  repair blogs or AI-written answers.
- Every entry lists its source link(s) and the date it was checked.
- If something isn't confirmed by an official source it is **left out** - the app then says
  "not in the catalog" instead of guessing.
- Text is written in plain words (facts only); manufacturers' documents are not copied.
  Brand names belong to their owners. This project is not affiliated with any manufacturer.

## Files
| Path | What it is |
|---|---|
| `dist/latest.json` | Version, size and SHA-256 of the current catalog (the app checks this) |
| `dist/catalog.json` | The catalog the app downloads |
| `src/<group>.json` | Research files, one per brand family |
| `SCHEMA.md` | The data format and rules |
| `build_catalog.py` | Merges `src/` into `dist/`, drops anything that breaks the rules |
| `verify_sources.py` | Re-downloads every source and confirms each code is on its cited page |
| `build_report.txt`, `verify_report.txt` | Results of the last build and source check |
| `VERSION` | Catalog version (each quarterly update adds 0.5: 1.0 -> 1.5 -> 2.0) |
| `ROUTINE.md` | Steps for the quarterly update |

## How the app updates
On or after the 1st of January, April, July and October the app downloads `dist/latest.json`.
If the version is newer it downloads `dist/catalog.json`, checks the SHA-256 and the same accuracy
rules, backs up the old catalog, then switches over. Anything that fails a check is quarantined
and not used.
