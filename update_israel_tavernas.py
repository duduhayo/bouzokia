import datetime
import json
import logging
import re

from update import MODEL, ROOT, TODAY, match_citations, request_completion, search_web

VENUES = ROOT / "israel-tavernas.json"
REPORT = ROOT / "last-israel-tavernas-update.json"
INSTRUCTIONS = ROOT / "israel-tavernas-instructions.md"
logger = logging.getLogger(__name__)


def branch_key(name, city):
    return re.sub(r"\W+", "", name.casefold()), city.strip().casefold()


def apply_verified(records, target, result, evidence):
    warnings = result["warnings"].copy()
    published = []
    seen = {branch_key(record[key], record["city"])
            for record in records for key in ("name_en", "name_he", "address")}
    next_id = max(int(record["id"].removeprefix("il-tav-")) for record in records) + 1
    for kind in ("patches", "additions"):
        for row in result[kind]:
            citations = list(match_citations(row.get("citations"), evidence).values())
            schedule = row.get("live_music_schedule")
            label = row.get("id") if kind == "patches" else row.get("name_en")
            if not isinstance(schedule, str) or not schedule.strip() or len(citations) < 2:
                warnings.append(f"{label}: skipped; missing schedule or two corroborating citations.")
                continue
            sources = [citation["url"] for citation in citations]
            if kind == "patches":
                if row.get("id") != target["id"]:
                    warnings.append(f"{label}: skipped; not the branch selected for this run.")
                    continue
                if target["live_music_schedule"] == schedule.strip():
                    continue
                target.update(live_music_schedule=schedule.strip(),
                              source_urls=list(dict.fromkeys([*target["source_urls"], *sources])))
                listing_id = target["id"]
            else:
                fields = ("name_en", "name_he", "city", "address")
                if not all(isinstance(row.get(key), str) and row[key].strip() for key in fields):
                    warnings.append(f"{label}: skipped; incomplete branch identity.")
                    continue
                identity = {key: row[key].strip() for key in fields}
                keys = {branch_key(identity[key], identity["city"]) for key in ("name_en", "name_he", "address")}
                if identity["city"].casefold() != target["city"].casefold() or keys & seen:
                    warnings.append(f"{label}: skipped; duplicate or outside the city selected for this run.")
                    continue
                listing_id = f"il-tav-{next_id:03d}"
                records.append({**identity, "id": listing_id, "phone": "", "category": "Greek taverna",
                                "live_music": True, "live_music_schedule": schedule.strip(),
                                "kosher": "Not confirmed", "status": "open", "source_urls": sources})
                seen.update(keys)
                next_id += 1
            published.append({"id": listing_id, "citations": citations})
            break
    return published, warnings


def main():
    directory = json.loads(VENUES.read_text(encoding="utf-8"))
    records = directory.get("records") if isinstance(directory, dict) else None
    if not isinstance(records, list) or not records:
        raise RuntimeError(f"{VENUES.name} must contain a nonempty records array")
    target = records[datetime.date.fromisoformat(TODAY).toordinal() % len(records)]
    queries = [
        f"{target['name_he']} {target['city']} מוזיקה יוונית חיה הופעות {TODAY[:4]}",
        f"טברנה יוונית {target['city']} הופעה חיה מוזיקה יוונית Greek dinner live shows {TODAY[:4]}",
    ]
    evidence = []
    for query in queries:
        logger.info("Searching Israel show evidence: %s", query)
        evidence.extend(search_web(query))
    published = []
    if len({item["host"] for item in evidence}) < 2:
        warnings = ["Not enough independent web results; the Israel feed was left unchanged."]
    else:
        identities = [{key: row[key] for key in ("name_en", "name_he", "city", "address")} for row in records]
        inputs = {"selected_branch": target, "known_branches": identities, "evidence": evidence}
        prompt = f"{INSTRUCTIONS.read_text(encoding='utf-8')}\n\nDATE: {TODAY}\n{json.dumps(inputs, ensure_ascii=False)}"
        result = request_completion(prompt, ("patches", "additions"))
        published, warnings = apply_verified(records, target, result, evidence)
    if published:
        directory["updated"] = TODAY
        VENUES.write_text(json.dumps(directory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = {"checked": TODAY, "model": MODEL, "searchedBranch": target["id"],
              "published": published, "warnings": warnings}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    logger.info("Published %d Israel taverna changes; %d warnings", len(published), len(warnings))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    main()
