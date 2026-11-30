"""Merge catalog/src/*.json into the app's bundled catalog, keeping only entries that pass the accuracy rules.

Run:  py build_catalog.py   (from this folder or anywhere)
Writes:
  dist/catalog.json + dist/latest.json        (what the app downloads each quarter)
  build_report.txt                            (what was kept / dropped and why)
  ../app/src/main/assets/catalog/catalog.json (bundled offline copy - only inside the app project)
Rules match app/src/main/java/com/wulser/bigd/catalog/CatalogValidator.kt (the app re-checks too).
"""
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

# Works in the app project (catalog/ folder) and in the public BigD-catalog repo (same files at its root).
HERE = Path(__file__).resolve().parent
SRC = HERE / "src"
APP_ASSETS = HERE.parent / "app" / "src" / "main" / "assets"
ASSET = APP_ASSETS / "catalog" / "catalog.json"  # only written when building inside the app project
DIST = HERE / "dist"  # published: the app downloads dist/latest.json and dist/catalog.json
REPORT = HERE / "build_report.txt"
VERSION_FILE = HERE / "VERSION"
# Brand-level fields removed on purpose after review (source didn't clearly cover these products).
OVERRIDES_FILE = HERE / "overrides.json"

TYPES = {"washer", "dryer", "refrigerator", "freezer", "dishwasher", "range", "microwave",
         "furnace", "air_conditioner", "heat_pump"}
BRAND_ID = re.compile(r"^[a-z0-9_]+$")
ENTRY_ID = re.compile(r"^[a-z0-9_-]+$")


def on_domains(url, domains):
    try:
        u = urlparse(url)
    except ValueError:
        return False
    if u.scheme != "https" or not u.hostname:
        return False
    host = u.hostname.lower()
    for d in domains:
        d = d.lower()
        d = d[4:] if d.startswith("www.") else d
        if host == d or host.endswith("." + d) or host == "www." + d:
            return True
    return False


def date_ok(s, today):
    try:
        return dt.date.fromisoformat(s) <= today + dt.timedelta(days=1)
    except (TypeError, ValueError):
        return False


def sources_ok(sources, domains):
    if not sources:
        return "no sources"
    for s in sources:
        if not str(s.get("title", "")).strip():
            return "source without title"
        if not on_domains(str(s.get("url", "")), domains):
            return f"source not on official domain: {s.get('url')}"
    return None


def check_rule(rule, brand, today):
    if not rule.get("label") or not rule.get("match"):
        return "rule without label/match"
    try:
        re.compile(rule["match"])
    except re.error:
        return "bad regex"
    if not any(rule.get(k) for k in ("month", "year", "week")):
        return "no fields"
    y = rule.get("year")
    if y:
        if y.get("kind") not in ("map", "twoDigit", "oneDigit", "number"):
            return "bad year kind"
        if y.get("kind") == "map":
            for v in (y.get("map") or {}).values():
                vals = v if isinstance(v, list) else [v]
                if not vals or not all(isinstance(i, int) for i in vals):
                    return "year map must be letter -> year(s)"
    m = rule.get("month")
    if m:
        if m.get("kind", "number") not in ("map", "number"):
            return "bad month kind"
        if m.get("kind") == "map" and not all(isinstance(v, int) and 1 <= v <= 12 for v in (m.get("map") or {}).values()):
            return "month map must be letter -> 1..12"
    err = sources_ok(rule.get("sources"), brand["officialDomains"])
    if err:
        return err
    if not date_ok(rule.get("verified"), today):
        return "bad verified date"
    return None


def main():
    today = dt.date.today()
    version = VERSION_FILE.read_text().strip() if VERSION_FILE.exists() else "1.0"
    overrides = json.loads(OVERRIDES_FILE.read_text(encoding="utf-8")) if OVERRIDES_FILE.exists() else {}
    report, brands, entries = [], {}, []
    files = sorted(p for p in SRC.glob("*.json"))
    raw_entries = []
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            report.append(f"{f.name}: NOT READABLE ({e}) - whole file skipped")
            continue
        for b in data.get("brands", []):
            bid = b.get("id", "")
            for field in overrides.get("dropBrandFields", {}).get(bid, []):
                if b.get(field) is not None:
                    report.append(f"brand {bid}: {field} removed by overrides.json")
                    b[field] = None
            problem = None
            if not BRAND_ID.match(bid):
                problem = "bad id"
            elif bid in brands:
                problem = "duplicate id"
            elif b.get("category") not in ("appliance", "hvac"):
                problem = "bad category"
            elif not b.get("officialDomains"):
                problem = "no officialDomains"
            if problem:
                report.append(f"{f.name}: brand {bid} DROPPED: {problem}")
                continue
            for key in ("manualsUrl", "partsUrl"):
                if b.get(key) and not on_domains(b[key], b["officialDomains"]):
                    report.append(f"brand {bid}: {key} not official, removed")
                    b[key] = None
            for key in ("manualsUrlTemplate", "partsUrlTemplate"):
                t = b.get(key)
                if t and ("{model}" not in t or not on_domains(t.replace("{model}", "X"), b["officialDomains"])):
                    report.append(f"brand {bid}: {key} invalid, removed")
                    b[key] = None
            sd = b.get("serialDecode")
            if sd:
                kept = []
                for r in sd.get("rules", []):
                    err = check_rule(r, b, today)
                    if err:
                        report.append(f"brand {bid}: serial rule '{r.get('label')}' DROPPED: {err}")
                    else:
                        kept.append(r)
                b["serialDecode"] = {"rules": kept} if kept else None
            b.setdefault("family", data.get("group", bid))
            brands[bid] = b
        raw_entries += [(f.name, e) for e in data.get("entries", [])]

    seen = set()
    drop = dict(overrides.get("dropEntries", {}))
    # Results of the manual source check (verify_sources.py flags -> human/agent review).
    manual = HERE / "manual_check.json"
    if manual.exists():
        for k, v in json.loads(manual.read_text(encoding="utf-8")).items():
            if str(v).lower().startswith("drop"):
                drop[k] = "manual source check: " + str(v)
    for fname, e in raw_entries:
        eid = e.get("id", "")
        where = f"{fname}: entry {eid}"
        if eid in drop:
            report.append(f"{where} DROPPED by overrides.json: {drop[eid]}")
            continue
        bl = [brands.get(b) for b in e.get("brands", [])]
        domains = [d for b in bl if b for d in b["officialDomains"]]
        problem = None
        if not ENTRY_ID.match(eid):
            problem = "bad id"
        elif eid in seen:
            problem = "duplicate id"
        elif not e.get("brands") or None in bl:
            problem = f"unknown brand {e.get('brands')}"
        elif not e.get("types") or not set(e["types"]) <= TYPES:
            problem = f"bad types {e.get('types')}"
        elif e.get("kind") not in ("code", "symptom"):
            problem = "bad kind"
        elif e["kind"] == "code" and not str(e.get("code") or "").strip():
            problem = "code entry without code"
        elif not str(e.get("title", "")).strip() or not str(e.get("meaning", "")).strip():
            problem = "missing title or meaning"
        elif not e.get("checks") and not e.get("steps"):
            problem = "no checks or steps"
        elif any(not str(x).strip() for x in (e.get("checks", []) + e.get("steps", []) + e.get("safety", []))):
            problem = "blank line in checks/steps/safety"
        elif any(not str(p.get("name", "")).strip() for p in e.get("parts", [])):
            problem = "part without name"
        else:
            problem = sources_ok(e.get("sources"), domains)
            if not problem and not date_ok(e.get("verified"), today):
                problem = "bad verified date"
        if problem:
            report.append(f"{where} DROPPED: {problem}")
            continue
        if e["kind"] == "symptom":
            e["code"] = None
        seen.add(eid)
        entries.append(e)

    catalog = {
        "catalogVersion": version,
        "generated": today.isoformat(),
        "brands": sorted(brands.values(), key=lambda b: b["id"]),
        "entries": entries,
    }
    text = json.dumps(catalog, ensure_ascii=False, separators=(",", ":"))
    data = text.encode("utf-8")
    sha = hashlib.sha256(data).hexdigest()
    if APP_ASSETS.exists():
        ASSET.parent.mkdir(parents=True, exist_ok=True)
        ASSET.write_bytes(data)
    DIST.mkdir(parents=True, exist_ok=True)
    (DIST / "catalog.json").write_bytes(data)
    (DIST / "latest.json").write_text(json.dumps(
        {"catalogVersion": version, "sha256": sha, "bytes": len(data), "file": "catalog.json"}, indent=2) + "\n",
        encoding="utf-8")
    by_type = {}
    for e in entries:
        for t in e["types"]:
            by_type[t] = by_type.get(t, 0) + 1
    summary = [f"Catalog {version} built {today}: {len(brands)} brands, {len(entries)} entries, sha256 {sha}",
               "By type: " + ", ".join(f"{k} {v}" for k, v in sorted(by_type.items())),
               f"Dropped/changed: {len(report)}"]
    REPORT.write_text("\n".join(summary + [""] + report) + "\n", encoding="utf-8")
    print("\n".join(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
