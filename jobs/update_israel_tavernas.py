import datetime as dt
import json
import logging
import re
import unicodedata
from zoneinfo import ZoneInfo

from update import JOBS, MODEL, ROOT, match_citations, request_completion, search_social, search_web
from translations import collect_translations

VENUES = ROOT / "israel-tavernas.json"
REPORT = ROOT / "last-israel-tavernas-update.json"
INSTRUCTIONS = JOBS / "israel-tavernas-instructions.md"
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
HEBREW_DAYS = ("שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון")
IDENTITY = ("venue_name_en", "venue_name_he", "city_en", "city_he")
SCHEDULE = ("schedule_text_en", "schedule_text_he")
DISPLAY = ("booking_model", "display_text_en", "display_text_he")
EVENT = ("event_name", "date", "time", "venue", "city", "event_type")
logger = logging.getLogger(__name__)


def iso_date(value):
    if not isinstance(value, str):
        return None
    try:
        day = dt.date.fromisoformat(value)
    except ValueError:
        return None
    return day if day.isoformat() == value else None


def text_fields(row, keys):
    return all(isinstance(row.get(key), str) and row[key].strip() for key in keys)


def identity_key(value):
    normalized = unicodedata.normalize("NFKD", value.casefold())
    return "".join(char for char in normalized if char.isalnum())


def contains_date(quote, date):
    month_he = ("ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט",
                "ספטמבר", "אוקטובר", "נובמבר", "דצמבר")[date.month - 1]
    forms = [date.isoformat(), f"{date.day}/{date.month}/{date.year}",
             date.strftime("%d/%m/%Y"), date.strftime("%d.%m.%Y"), f"{date.day}.{date.month}.{date.year}",
             f"{date.day} ב{month_he} {date.year}", f"{date.day} {month_he} {date.year}",
             f"{date.day} {date:%B %Y}", f"{date:%B} {date.day}, {date.year}"]
    return any(re.search(rf"(?<!\w){re.escape(form)}(?!\w)", quote, re.I) for form in forms)


def linked_quote(citation, names, locations):
    quote = citation["quote"].casefold()
    return all(name.casefold() in quote for name in names) and any(
        location.casefold() in quote for location in locations
    )


def contains_day(quote, weekday):
    return any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", quote, re.I)
               for word in (weekday, HEBREW_DAYS[WEEKDAYS.index(weekday)]))


def dated_source(row, citations, today, names, locations, *, event_date=None, weekday=None):
    posted = iso_date(row.get("source_post_date"))
    if not posted or posted > today or (event_date and posted > event_date):
        return None
    for citation in citations:
        quote = citation["quote"]
        if not linked_quote(citation, names, locations) or not contains_date(quote, posted):
            continue
        if event_date and not contains_date(quote, event_date):
            continue
        if weekday and not contains_day(quote, weekday):
            continue
        return citation["url"]
    return None


def valid_schedule(row):
    schedule = row.get("recurring_schedule")
    return text_fields(row, SCHEDULE) and isinstance(schedule, list) and bool(schedule) and all(
        isinstance(slot, dict) and text_fields(slot, ("time_label", "pattern"))
        and isinstance(slot.get("days"), list) and all(day in WEEKDAYS for day in slot["days"])
        for slot in schedule
    )


def expire_listings(directory, today):
    incoming = directory["upcoming_events"]
    expired = [event for event in incoming if dt.date.fromisoformat(event["date"]) < today]
    if expired or "event_history" in directory:
        cutoff = today - dt.timedelta(days=30)
        history = {event["event_id"]: event for event in directory.get("event_history", [])}
        history.update((event["event_id"], event) for event in expired)
        directory["event_history"] = [
            event for event in history.values() if dt.date.fromisoformat(event["date"]) >= cutoff
        ]
    if expired:
        directory["upcoming_events"] = [event for event in incoming if event not in expired]
    for venue in directory["venues"]:
        performers = venue["performers"]
        current = performers["current_names"]
        if not current:
            continue
        remaining = [entry for entry in current if dt.date.fromisoformat(entry["valid_through"]) >= today]
        if remaining != current:
            historical = performers.get("previously_advertised_names", [])
            performers["previously_advertised_names"] = list(dict.fromkeys([
                *historical, *(entry["performer_name"] for entry in current if entry not in remaining)
            ]))
            performers.update(current_names=remaining, names_published=bool(remaining))


def stale_listings(directory, today):
    limits = directory["updater_configuration"]["stale_thresholds_days"]

    def stale(checked, key):
        return (today - dt.date.fromisoformat(checked)).days >= limits[key]

    seed_date = directory.get("seed_generated_at", directory["generated_at"])[:10]
    return {
        "named_event": [event["event_id"] for event in directory["upcoming_events"]
                        if stale(event.get("checked_at", seed_date), "named_event")],
        "recurring_schedule": [venue["id"] for venue in directory["venues"]
                               if stale(venue["verification"]["checked_at"], "recurring_schedule")],
        "venue_open_status": [
            venue["id"] for venue in directory["venues"]
            if stale(venue["verification"].get("open_checked_at", seed_date), "venue_open_status")
        ],
    }


def apply_verified(directory, target, result, evidence, today, *, discovery_city):
    published = []
    warnings = result["warnings"].copy()
    venues = directory["venues"]
    events = directory["upcoming_events"]
    checked = today.isoformat()
    for kind in ("patches", "additions", "performers", "events"):
        for row in result[kind]:
            label = row.get("event_name") or row.get("performer_name") or row.get("venue_name_en") or row.get("id")
            citations = list(match_citations(row.get("citations"), evidence).values())
            if len(citations) < 2:
                warnings.append(f"{label}: skipped; fewer than two corroborating citations.")
                continue
            sources = [citation["url"] for citation in citations]
            if kind in ("patches", "performers") and row.get("id") != target["id"]:
                warnings.append(f"{label}: skipped; not the selected branch.")
                continue
            if kind in ("patches", "additions"):
                identity = target if kind == "patches" else row
                if not text_fields(identity, IDENTITY) or not valid_schedule(row):
                    warnings.append(f"{label}: skipped; incomplete v3 identity or schedule.")
                    continue
                aliases = [identity[key] for key in IDENTITY[:2]]
                if not dated_source(row, citations, today, [], aliases):
                    warnings.append(f"{label}: skipped; no dated branch citation.")
                    continue
                schedule = {key: row[key] for key in (*SCHEDULE, "recurring_schedule")}
                greek = row.get("schedule_text_el")
                if isinstance(greek, str) and greek.strip():
                    schedule["schedule_text_el"] = greek.strip()
                else:
                    warnings.append(f"{label}: missing Greek schedule; using the English schedule.")
                verification = {
                    "schedule_confidence": "corroborated", "checked_at": checked,
                    "source_updated_at": row["source_post_date"],
                }
                if kind == "patches":
                    if any(target[key] != schedule[key] for key in SCHEDULE):
                        target.pop("schedule_text_el", None)
                    target.update(schedule)
                    target["verification"].update(verification)
                    target["source_urls"] = list(dict.fromkeys([*target["source_urls"], *sources]))
                    listing_id = target["id"]
                else:
                    if identity_key(row["city_he"]) != identity_key(discovery_city):
                        warnings.append(f"{label}: skipped; outside discovery city {discovery_city}.")
                        continue
                    if not all(linked_quote(citation, [], aliases) for citation in citations) or not any(
                        linked_quote(citation, [], (row["city_he"], row["city_en"])) for citation in citations
                    ):
                        warnings.append(f"{label}: skipped; citations do not establish the venue and discovery city.")
                        continue
                    same_city = [
                        venue for venue in venues if any(
                            identity_key(venue[key]) == identity_key(row[key]) for key in ("city_he", "city_en")
                        )
                    ]
                    aliases = {identity_key(alias) for alias in aliases}
                    duplicate = any(aliases.intersection(identity_key(venue[key]) for key in IDENTITY[:2])
                                    for venue in same_city)
                    details = row.get("performers")
                    if duplicate or not isinstance(details, dict) or not text_fields(details, DISPLAY):
                        warnings.append(f"{label}: skipped; duplicate or missing performer display text.")
                        continue
                    next_id = max(int(venue["id"].removeprefix("il-live-tav-")) for venue in venues) + 1
                    listing_id = f"il-live-tav-{next_id:03d}"
                    performer_display = {key: details[key] for key in DISPLAY}
                    greek = details.get("display_text_el")
                    if isinstance(greek, str) and greek.strip():
                        performer_display["display_text_el"] = greek.strip()
                    else:
                        warnings.append(f"{label}: missing Greek performer description; using English.")
                    venues.append({
                        "id": listing_id, **{key: row[key] for key in IDENTITY}, "status": "open", **schedule,
                        "performers": {**performer_display, "current_names": [], "names_published": False},
                        "verification": {**verification, "open_checked_at": checked, "performer_confidence": "unknown"},
                        "source_urls": sources,
                    })
            elif kind == "performers":
                name = row.get("performer_name")
                when = row.get("event_date_or_explicit_recurring_day")
                date = iso_date(when)
                weekday = when if when in WEEKDAYS else None
                aliases = [target[key] for key in IDENTITY[:2]]
                source = None
                if text_fields(row, ("performer_name",)) and ((date and date >= today) or weekday):
                    source = dated_source(row, citations, today, [name], aliases, event_date=date, weekday=weekday)
                if not source or not all(
                    linked_quote(citation, [name], aliases)
                    and (contains_date(citation["quote"], date) if date else contains_day(citation["quote"], weekday))
                    for citation in citations
                ):
                    warnings.append(f"{label}: manual review; no corroborated, dated performer evidence.")
                    continue
                if weekday:
                    days = directory["updater_configuration"]["stale_thresholds_days"]["recurring_schedule"]
                    valid_through = dt.date.fromisoformat(row["source_post_date"]) + dt.timedelta(days=days - 1)
                    if valid_through < today:
                        warnings.append(f"{label}: skipped; recurring performer evidence is stale.")
                        continue
                else:
                    valid_through = date
                performers = target["performers"]
                entry = {key: row[key] for key in ("performer_name", "event_date_or_explicit_recurring_day", "source_post_date")}
                entry.update(source_url=source, valid_through=valid_through.isoformat())
                current = performers["current_names"]
                current[:] = [item for item in current if (identity_key(item["performer_name"]), item["event_date_or_explicit_recurring_day"])
                              != (identity_key(name), when)]
                current.append(entry)
                performers["names_published"] = True
                listing_id = target["id"]
            else:
                date = iso_date(row.get("date"))
                artists = row.get("artists")
                if (not text_fields(row, EVENT) or not date or date < today
                        or not isinstance(artists, list) or not artists
                        or not all(isinstance(name, str) and name.strip() for name in artists)):
                    warnings.append(f"{label}: skipped; incomplete event or date has passed.")
                    continue
                source = dated_source(row, citations, today, artists, [row["venue"]], event_date=date)
                if not source or not all(
                    contains_date(item["quote"], date) and linked_quote(item, [], [row["venue"]])
                    for item in citations
                ):
                    warnings.append(f"{label}: manual review; missing corroborated dated event evidence.")
                    continue
                existing = next((event for event in events if all(
                    identity_key(event[key]) == identity_key(row[key]) for key in ("event_name", "venue", "city", "date")
                )), None)
                if existing:
                    if existing["time"] != row["time"] or set(existing["artists"]) != set(artists):
                        warnings.append(f"{label}: manual review; published time or lineup differs.")
                        continue
                    existing.update(checked_at=checked, source_post_date=row["source_post_date"])
                    translations = collect_translations(row, ("event_name", "time"), label, warnings)
                    if translations:
                        existing.setdefault("translations", {}).update(translations)
                    listing_id = existing["event_id"]
                elif any(identity_key(event["venue"]) == identity_key(row["venue"])
                         and identity_key(event["event_name"]) == identity_key(row["event_name"])
                         for event in events):
                    warnings.append(f"{label}: manual review; possible event date change.")
                    continue
                else:
                    slug = re.sub(r"[^\w]+", "-", f"{row['event_name']}-{row['venue']}-{row['city']}".casefold()).strip("-")
                    listing_id = f"il-gr-evt-{date}-{slug}"
                    translations = collect_translations(row, ("event_name", "time"), label, warnings)
                    event = {**{key: row[key] for key in EVENT}, "event_id": listing_id, "artists": artists,
                             "status": "scheduled", "source_url": source, "checked_at": checked,
                             "source_post_date": row["source_post_date"]}
                    if translations:
                        event["translations"] = translations
                    events.append(event)
            published.append({"id": listing_id, "kind": kind, "citations": citations})
            break
    return published, warnings


def instruction_list(instructions, title):
    _, heading, section = instructions.partition(f"\n## {title}\n")
    leads = [line[2:].strip() for line in section.split("\n## ", 1)[0].splitlines()
             if line.startswith("- ") and line[2:].strip()]
    if not heading or not leads:
        raise RuntimeError(f"{INSTRUCTIONS.name} must contain {title}")
    return leads


def hebrew_search_text(*parts):
    return " ".join(
        word for part in parts for word in part.split()
        if re.search(r"[\u05d0-\u05ea]", word) and not re.search(r"[a-zA-Z]", word)
    )


def select_discovery_city(cities, records, today):
    names = {identity_key(city): city for city in cities}
    for row in records:
        city = row["city_he"]
        names.setdefault(identity_key(city), city)
    rotation = list(names.values())
    return rotation[today.toordinal() % len(rotation)]


def show_search_queries(target, due, records, leads, today, discovery_city):
    branch = hebrew_search_text(target["venue_name_he"], target["city_he"])
    if not branch:
        raise RuntimeError(f"Selected branch has no Hebrew search name or city: {target['id']}")
    if due:
        aliases = {
            identity_key(record[english]): record[hebrew]
            for record in records for english, hebrew in (IDENTITY[:2], IDENTITY[2:])
        }
        title = due.get("translations", {}).get("event_name", {}).get("he", due["event_name"])
        venue, city = (aliases.get(identity_key(due[key]), due[key]) for key in ("venue", "city"))
        lead = hebrew_search_text(title, venue, city)
        date = dt.date.fromisoformat(due["date"]).strftime("%d/%m/%Y")
        event_query = f"{lead} הופעה יוונית {date}".strip()
    else:
        discovery = [lead for lead in leads if identity_key(lead) != identity_key(branch)]
        if not discovery:
            raise RuntimeError("No familiar show leads beyond the selected branch")
        lead = discovery[today.toordinal() % len(discovery)]
        event_query = f"{lead} הופעות {today.year}"
    return [f"{branch} הופעות {today.year}", event_query,
            f"{discovery_city} טברנה יוונית מוזיקה חיה הופעות קרובות"]


def main():
    directory = json.loads(VENUES.read_text(encoding="utf-8"))
    if directory["schema_version"] != "3.0" or not directory["venues"]:
        raise RuntimeError(f"{VENUES.name} must be a nonempty Israel v3 directory")
    instructions = INSTRUCTIONS.read_text(encoding="utf-8")
    leads = instruction_list(instructions, "Familiar show leads")
    cities = instruction_list(instructions, "Discovery cities")
    config = directory["updater_configuration"]
    now = dt.datetime.now(ZoneInfo(config["timezone"]))
    today = now.date()
    before = json.dumps(directory)
    expire_listings(directory, today)
    records = directory["venues"]
    target = records[today.toordinal() % len(records)]
    stale = stale_listings(directory, today)
    events = directory["upcoming_events"]
    due_events = [event for event in events if event["event_id"] in stale["named_event"]]
    due = due_events[today.toordinal() % len(due_events)] if due_events else None
    discovery_city = select_discovery_city(cities, records, today)
    queries = show_search_queries(target, due, records, leads, today, discovery_city)
    evidence = []
    for query in queries:
        logger.info("Searching Israel show evidence: %s", query)
        evidence.extend(search_web(query))
    social, social_search = search_social(queries[-1])
    seen_urls = {item["url"] for item in evidence}
    evidence.extend(item for item in social if item["url"] not in seen_urls)
    published = []
    if len({item["host"] for item in evidence}) < 2:
        warnings = ["Not enough independent web results; no research proposals published."]
    else:
        inputs = {
            "updater_configuration": config, "selected_branch": target, "event_recheck": due,
            "discovery_city_he": discovery_city,
            "known_branches": [{key: row[key] for key in IDENTITY} for row in records],
            "known_upcoming_events": events, "stale": stale, "evidence": evidence,
        }
        prompt = f"{instructions}\n\nDATE: {today}\n{json.dumps(inputs, ensure_ascii=False)}"
        result = request_completion(prompt, ("patches", "additions", "performers", "events"))
        published, warnings = apply_verified(directory, target, result, evidence, today, discovery_city=discovery_city)
    if json.dumps(directory) != before:
        directory.setdefault("seed_generated_at", directory["generated_at"])
        events.sort(key=lambda event: (event["date"], event["time"]))
        directory.update(generated_at=now.isoformat(timespec="seconds"), venue_count=len(records),
                         upcoming_event_count=len(events))
        VENUES.write_text(json.dumps(directory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = {"checked": str(today), "model": MODEL, "searchedBranch": target["id"],
              "searchedEvent": due["event_id"] if due else None, "discoveryCity": discovery_city, "published": published,
              "socialSearch": social_search, "stale": stale_listings(directory, today), "warnings": warnings}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    logger.info("Published %d Israel changes; %d warnings", len(published), len(warnings))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    main()
