# Big D catalog format (v1)

Source files: `catalog/src/<group>.json` (one per brand group). `catalog/build_catalog.py` merges and
validates them into `app/src/main/assets/catalog/catalog.json` (+ `catalog.sha256`).

## Hard rules (accuracy)
- Every fact must come from an **official manufacturer source you actually opened** (brand's own site,
  a PDF manual/tech sheet the brand hosts, or a file the brand's own site links to on its CDN).
  No forums, parts retailers, repair blogs, YouTube, Wikipedia, AI answers, or memory.
- If a source can't be opened or doesn't clearly say it → leave it out. Never fill gaps.
- Write in your own plain words (facts only, no copied paragraphs). No images.
- `number` in parts only when the official source prints that part number.

## Group file
```json
{
  "group": "ge",
  "brands": [ Brand, ... ],
  "entries": [ Entry, ... ]
}
```

## Brand
```json
{
  "id": "ge",                       // lowercase, a-z0-9_ ; unique across ALL groups
  "name": "GE",                     // shown to user
  "family": "ge",                   // = group id
  "aliases": ["GE Appliances", "General Electric"],   // other names a user might type
  "category": "appliance",          // "appliance" or "hvac"
  "officialDomains": ["geappliances.com", "products.geappliances.com"],  // registrable domains/hosts sources may use
  "manualsUrl": "https://...",      // official page where an owner looks up manuals/literature by model
  "manualsUrlTemplate": null,       // ONLY if you confirmed a URL with the model # in it works: "https://...{model}..."
  "partsUrl": "https://...",        // official parts page (or null)
  "partsUrlTemplate": null,         // same rule as manualsUrlTemplate
  "serialDecode": null              // or SerialDecode (only if an official source explains it)
}
```

## SerialDecode
```json
{
  "rules": [
    {
      "label": "GE 2-letter date code",
      "match": "^[A-Z]{2}[0-9]{6}[A-Z]?$",        // Java regex on serial uppercased, spaces/dashes removed
      "month": {"start": 0, "length": 1, "kind": "map", "map": {"A": 1, "D": 2}},   // or kind "number"; 0-based start
      "year":  {"start": 1, "length": 1, "kind": "map", "map": {"A": [2013, 2001, 1989]}},
                                                      // kind "map" (char -> list of possible years),
                                                      // "twoDigit" (00-99 -> 2000+n), "oneDigit" (last digit of year)
      "week":  null,                                  // or {"start": 0, "length": 2} (week 1-53)
      "note": "Year letters repeat every 12 years.",
      "sources": [ Source ],
      "verified": "2026-11-29"
    }
  ]
}
```

## Entry
```json
{
  "id": "ge-washer-e22",            // unique: <group>-<type>-<code or short-slug>, a-z0-9-
  "brands": ["ge", "hotpoint"],     // brand ids it applies to (must exist)
  "types": ["washer"],              // washer dryer refrigerator freezer dishwasher range microwave
                                    // furnace air_conditioner heat_pump
  "kind": "code",                   // "code" (error/fault/blink code) or "symptom" (no code, e.g. "won't drain")
  "code": "E22",                    // exactly as the appliance shows it; null for symptom
  "altCodes": ["E 22"],             // other ways the same code is shown/typed (e.g. "3 flashes" for "3")
  "title": "Drain problem",         // short headline
  "appliesTo": "Front-load washers (model series per source)",  // or null; REQUIRED when the source limits it
  "meaning": "What the code/symptom means, 1-3 sentences.",
  "checks": ["Things to verify, in order (from the source)"],
  "steps": ["Step-by-step fix (from the source)"],
  "parts": [{"name": "Drain pump", "number": null}],
  "safety": ["Unplug the washer before removing panels."],
  "keywords": ["drain", "water", "standing"],   // lowercase words for matching a typed description
  "sources": [{"title": "GE front load washer owner's manual 49-2000xx", "url": "https://..."}],
  "verified": "2026-11-29"          // date you opened the source (YYYY-MM-DD)
}
```
`meaning` + at least one of `checks`/`steps` must be non-empty. `sources` must be non-empty, https,
and on the brand's `officialDomains`.
