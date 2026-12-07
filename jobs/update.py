#!/usr/bin/env python3
import argparse
import asyncio
import os, re, json, hashlib, datetime, html
import logging
from pathlib import Path
from urllib.parse import urlsplit
import httpx
import requests
from bs4 import BeautifulSoup
from translations import collect_translations

JOBS = Path(__file__).resolve().parent
ROOT = JOBS.parent
VENUES = ROOT / "venues.json"
REPORT = ROOT / "last-update.json"
INSTRUCTIONS = JOBS / "bouzoukia-instructions.md"
GREECE_TAVERNAS = ROOT / "greece-tavernas.json"
SOURCES = [
    "https://outnow.gr/mpouzoukia-evdomadiaio-programma/",
    "https://outnow.gr/mpouzoukia/",
    "https://kleisetrapezi.gr/en/poli/athina/bouzoukia/",
    "https://kleisetrapezi.gr/en/events/",
    "https://kleisetrapezi.gr/en/poli/athina/zontani-mousiki/",
    "https://kleisetrapezi.gr/en/poli/thessaloniki/bouzoukia/",
]
API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
MODEL = os.environ.get("OPENROUTER_MODEL", "openrouter/free")
BASE_URL = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
LOG_PROMPTS = os.environ.get("OPENROUTER_LOG_PROMPTS") == "true"
SYSTEM_PROMPT = "You are a conservative data reconciliation engine. Output valid JSON only."
TAVILY_KEY = os.environ.get("TAVILY_API_KEY", "")
RESEARCH_LIMIT = 8
OPENROUTER_ATTEMPT_TIMEOUT = 240
OPENROUTER_MAX_TOKENS = 4096
SOCIAL_DOMAINS = ("facebook.com", "instagram.com")
GREECE_DISCOVERY_CITIES = ("Αθήνα", "Πειραιάς", "Θεσσαλονίκη")
TAVERNA_TYPE = "Live Taverna"
BOUZOUKIA_TYPES = {"Bouzoukia / Live Stage", "Club / Music Hall", "Live Music / Rebetiko"}
TODAY = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2))).date().isoformat()
logger = logging.getLogger(__name__)

def fetch(url):
    r = requests.get(url, timeout=40, headers={"User-Agent":"GreekMusicDirectory/1.0 (+daily public-data refresh)"})
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    for tag in soup(["script","style","noscript","svg"]): tag.decompose()
    for link in soup.find_all("a", href=True):
        if link.get_text(strip=True):
            continue
        for image in link.find_all("img", alt=True):
            label = image.get("alt")
            if isinstance(label, str) and label.strip():
                link.append(label.strip())
                break
    text = " ".join(soup.get_text(" ", strip=True).split())
    return text[:55000]

def parse_completion(response, sections):
    if not isinstance(response, dict):
        raise ValueError("OpenRouter response is not a JSON object")
    choices = response.get("choices")
    choice = choices[0] if isinstance(choices, list) and choices else None
    if not isinstance(choice, dict):
        choice = {}
    model = response.get("model", MODEL)
    finish = choice.get("finish_reason")
    context = f"model={model}, finish_reason={finish}"
    error = response.get("error") or choice.get("error")
    if error or finish == "error":
        code = error.get("code") if isinstance(error, dict) else None
        raise RuntimeError(f"OpenRouter reported an inference error ({context}, code={code})")
    if finish == "length":
        raise ValueError(f"OpenRouter hit the completion length limit ({context})")
    message = choice.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise ValueError(f"OpenRouter returned no completion text ({context})")
    try:
        result = json.loads(content)
    except json.JSONDecodeError:
        raise ValueError(f"OpenRouter completion is not valid JSON ({context})") from None
    if not isinstance(result, dict) or not (
        all(isinstance(result.get(key), list) and all(isinstance(row, dict) for row in result[key])
            for key in sections)
        and isinstance(result.get("warnings"), list)
        and all(isinstance(warning, str) for warning in result["warnings"])
    ):
        raise ValueError(f"OpenRouter completion has invalid {', '.join((*sections, 'warnings'))} ({context})")
    return result

def load_instructions(path):
    proposal, separator, verification = path.read_text(encoding="utf-8").partition("\n## Verification\n")
    if not separator or not proposal.strip() or not verification.strip():
        raise RuntimeError(f"{path.name} must contain proposal and verification instructions")
    return proposal.strip(), verification.strip()

def call_llm(existing, source_text, instructions):
    if not API_KEY: raise RuntimeError("OPENROUTER_API_KEY is missing")
    compact = [{k:v for k,v in x.items() if k not in ("image",)} for x in existing]
    prompt = f'''{instructions}

DATE: {TODAY}
EXISTING_DATA:
{json.dumps(compact,ensure_ascii=False)}
SOURCE_TEXT:
{source_text}
'''
    return request_completion(prompt, ("patches", "additions"))

def request_completion(prompt, sections):
    if not API_KEY: raise RuntimeError("OPENROUTER_API_KEY is missing")
    if LOG_PROMPTS:
        logger.info("OpenRouter prompt (model=%s, output=%s)", MODEL, ", ".join((*sections, "warnings")))
        for role, content in (("system", SYSTEM_PROMPT), ("user", prompt)):
            for line in content.splitlines(keepends=True):
                for offset in range(0, len(line), 2000):
                    # Keep untrusted source text from becoming an Actions workflow command.
                    chunk = json.dumps(line[offset:offset + 2000], ensure_ascii=False)
                    chunk = chunk.replace("::", r"\u003a\u003a").replace("##[", r"\u0023#[")
                    logger.info("OpenRouter %s: %s", role, chunk)
    first_failure = None
    for _ in range(2):
        try:
            r = asyncio.run(post_completion(prompt))
            r.raise_for_status()
            return parse_completion(r.json(), sections)
        except (TimeoutError, httpx.TimeoutException):
            failure = f"OpenRouter request timed out (limit {OPENROUTER_ATTEMPT_TIMEOUT}s per attempt)"
        except ValueError as exc:
            failure = str(exc)
        if first_failure is not None:
            raise RuntimeError(f"OpenRouter failed after two attempts: {first_failure}; retry: {failure}")
        first_failure = failure
        logger.warning("%s; retrying once", failure)

async def post_completion(prompt):
    async with httpx.AsyncClient(timeout=120) as client:
        return await asyncio.wait_for(
            client.post(
                f"{BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
                json={"model": MODEL, "temperature": 0, "max_tokens": OPENROUTER_MAX_TOKENS,
                      "reasoning": {"enabled": False}, "response_format": {"type": "json_object"},
                      "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                                   {"role": "user", "content": prompt}]},
            ),
            timeout=OPENROUTER_ATTEMPT_TIMEOUT,
        )

def search_venue(venue, city, proposal):
    def greek_hint(key, fallback):
        value = proposal.get(key)
        return value.strip() if isinstance(value, str) and re.search(r"[\u0370-\u03ff\u1f00-\u1fff]", value) else fallback

    name = greek_hint("search_name_el", venue)
    location = greek_hint("search_location_el", city)
    return search_web(f"{name} {location} ζωντανή μουσική πρόγραμμα εμφανίσεις {TODAY[:4]}",
                      ("outnow.gr", "kleisetrapezi.gr"))

def search_web(query, excluded=(), *, included=(), depth="advanced"):
    if not TAVILY_KEY: raise RuntimeError("TAVILY_API_KEY is missing; web verification is required")
    response = requests.post(
        "https://api.tavily.com/search", timeout=12,
        headers={"Authorization": f"Bearer {TAVILY_KEY}"},
        json={"query": query,
              "search_depth": depth, "auto_parameters": False, "max_results": 5,
              "include_domains": list(included),
              "exclude_domains": list(excluded)},
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise RuntimeError("Tavily returned no search results array")
    evidence = []
    for row in payload["results"]:
        if not isinstance(row, dict):
            continue
        url, text = row.get("url"), row.get("content")
        if not isinstance(url, str) or not isinstance(text, str) or not text.strip():
            continue
        try:
            parts = urlsplit(url)
            host = (parts.hostname or "").removeprefix("www.")
        except ValueError:
            continue
        if parts.scheme not in ("https", "http") or not host:
            continue
        if any(host == domain or host.endswith("." + domain) for domain in excluded):
            continue
        if included and not any(host == domain or host.endswith("." + domain) for domain in included):
            continue
        platform = next(
            (domain for domain in SOCIAL_DOMAINS if host == domain or host.endswith("." + domain)), host
        )
        evidence.append({"url": url, "host": platform, "text": text[:1800]})
    return evidence

def search_social(query):
    evidence = []
    results = {}
    for domain in SOCIAL_DOMAINS:
        logger.info("Searching public %s evidence: %s", domain, query)
        matches = search_web(query, included=(domain,), depth="basic")
        results[domain] = [item["url"] for item in matches]
        evidence.extend(matches)
        logger.info("Public %s search returned %d results with snippets", domain, len(matches))
    return evidence, {"query": query, "results": results}

def match_citations(citations, evidence):
    matched = {}
    for citation in citations if isinstance(citations, list) else []:
        if not isinstance(citation, dict):
            continue
        source, quote = citation.get("source"), citation.get("quote")
        if type(source) is int and 0 <= source < len(evidence) and isinstance(quote, str):
            item = evidence[source]
            if 15 <= len(quote.strip()) <= 350 and quote in item["text"]:
                matched[item["host"]] = {"url": item["url"], "quote": quote}
    return matched

def research_changes(existing, proposed, instructions, research_limit=RESEARCH_LIMIT):
    verified = {"patches": [], "additions": [], "warnings": proposed["warnings"].copy()}
    records = {row["id"]: row for row in existing}
    checks = []
    candidates = []
    remaining = []
    listing_fields = {"venue", "city", "area", "artists", "days", "price", "status", "type"}
    for kind in ("patches", "additions"):
        for row in proposed[kind]:
            listing_id = row.get("id")
            if kind == "patches" and (type(listing_id) is not int or listing_id not in records):
                verified["warnings"].append("Skipped research for a patch with no matching listing ID.")
                continue
            listing = records[listing_id] if kind == "patches" else {}
            changes = {key: value for key, value in row.items()
                       if key in listing_fields and value != listing.get(key)}
            if not changes and row.get("confidence") != "Conflicting sources":
                continue
            venue = row.get("venue") or listing.get("venue")
            if not isinstance(venue, str) or not venue.strip():
                verified["warnings"].append("Skipped research for a proposal with no matching venue.")
                continue
            city = row.get("city") or listing.get("city", "")
            remaining.append((kind, row, changes, venue, city))
    if not remaining:
        warning = "No actionable proposals; no independent venue checks were run."
        logger.warning("%s", warning)
        verified["warnings"].append(warning)
        return verified, checks
    for kind, row, changes, venue, city in remaining:
        if len(checks) >= research_limit:
            verified["warnings"].append(f"{venue}: not researched; daily search limit reached.")
            continue
        check = {"venue": venue, "checked": TODAY, "citations": []}
        checks.append(check)
        logger.info("Searching for independent evidence: %s", venue)
        evidence = search_venue(venue, city, row)
        if len({item["host"] for item in evidence}) < 2:
            verified["warnings"].append(f"{venue}: not enough independent search results; left unchanged.")
            continue
        candidates.append((kind, row, check, changes, evidence))
    if not candidates:
        return verified, checks

    research = [{"id": i, "venue": check["venue"], "previous": {
        key: value for key, value in records.get(row.get("id"), {}).items() if key in listing_fields
    } if kind == "patches" else {}, "proposed_changes": changes, "evidence": evidence}
        for i, (kind, row, check, changes, evidence) in enumerate(candidates)]
    prompt = f"{instructions}\n\nDATE: {TODAY}\nRESEARCH_DATA:\n{json.dumps(research, ensure_ascii=False)}"
    logger.info("Validating %d proposals with OpenRouter", len(candidates))
    result = request_completion(prompt, ("confirmed",))
    verified["warnings"].extend(result["warnings"])
    for i, (kind, row, check, changes, evidence) in enumerate(candidates):
        verdict = next((item for item in result["confirmed"]
                        if type(item.get("id")) is int and item["id"] == i), {})
        citations = verdict.get("citations")
        matched = match_citations(citations, evidence)
        if changes and len(matched) >= 2:
            check["citations"] = list(matched.values())
            published = {**changes, "sourceUrl": check["citations"][0]["url"],
                         "sourceName": next(iter(matched))}
            fields = [key for key in ("area", "artists", "price") if key in changes]
            published["translations"] = collect_translations(verdict, fields, check["venue"], verified["warnings"])
            if kind == "patches":
                published["id"] = row["id"]
            verified[kind].append(published)
        else:
            verified["warnings"].append(f"{check['venue']}: proposal not corroborated; left unchanged.")
    return verified, checks

def valid_days(days):
    return isinstance(days,list) and all(x in {"Mon","Tue","Wed","Thu","Fri","Sat","Sun","TBA"} for x in days)

def reconcile(existing, result, other_venues, *, taverna_ids=False):
    allowed={"venue","city","area","artists","days","price","status","note","confidence","type","sourceName","sourceUrl","checked","image"}
    by_id={x["id"]:x for x in existing}
    changed=[]
    for p in result.get("patches",[]):
        i=p.get("id")
        if i not in by_id: continue
        clean={k:v for k,v in p.items() if k in allowed}
        if "days" in clean and not valid_days(clean["days"]): continue
        if clean:
            translations = by_id[i].get("translations", {}).copy()
            for key in clean:
                translations.pop(key, None)
            translations.update(p.get("translations", {}))
            if translations:
                clean["translations"] = translations
            else:
                by_id[i].pop("translations", None)
            clean["checked"]=TODAY
            by_id[i].update(clean); changed.append(i)
    names={re.sub(r"\W+","",x["venue"].lower()) for x in existing + other_venues}
    next_id=max([*by_id, *(row["id"] for row in other_venues)], default=0)+1
    # The feeds can allocate IDs from the same snapshot in parallel.
    if next_id % 2 != int(taverna_ids):
        next_id += 1
    added=[]
    for a in result.get("additions",[]):
        if not a.get("venue") or not valid_days(a.get("days",[])): continue
        key=re.sub(r"\W+","",a["venue"].lower())
        if key in names: continue
        row={k:a.get(k,"") for k in allowed}
        if a.get("translations"):
            row["translations"] = a["translations"]
        row.update(id=next_id,checked=TODAY,image="")
        existing.append(row); names.add(key); added.append(next_id); next_id+=2
    return existing,changed,added

def scope_proposals(proposed, allowed_types):
    scoped = {"patches": [], "additions": [], "warnings": proposed["warnings"].copy()}
    for kind in ("patches", "additions"):
        for row in proposed[kind]:
            if kind == "patches" and "type" not in row:
                scoped[kind].append(row)
            elif isinstance(row.get("type"), str) and row["type"] in allowed_types:
                scoped[kind].append(row)
            else:
                scoped["warnings"].append(f"{row.get('venue') or row.get('id')}: skipped proposal outside this feed's venue types.")
    return scoped

def load_directory(path):
    directory = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(directory, dict) or not isinstance(directory.get("venues"), list):
        raise RuntimeError(f"{path.name} must contain a venues array")
    return directory["venues"]

def main(greece_tavernas=False, research_limit=RESEARCH_LIMIT):
    if not TAVILY_KEY:
        raise RuntimeError("TAVILY_API_KEY is missing; web verification is required")
    if greece_tavernas:
        venue_file = GREECE_TAVERNAS
        report_file = ROOT / "last-greece-tavernas-update.json"
        instructions = JOBS / "greece-tavernas-instructions.md"
        sources = [
            "https://outnow.gr/athina/mezedopoleia/",
            "https://kleisetrapezi.gr/rempetadika-athina/",
            "https://kleisetrapezi.gr/en/poli/athina/zontani-mousiki/",
        ]
        allowed_types = {TAVERNA_TYPE}
    else:
        venue_file, report_file, instructions = VENUES, REPORT, INSTRUCTIONS
        sources, allowed_types = SOURCES, BOUZOUKIA_TYPES
    proposal_instructions, verification_instructions = load_instructions(instructions)
    existing = load_directory(venue_file)
    other_venues = load_directory(VENUES if greece_tavernas else GREECE_TAVERNAS)
    fetched=[]
    failures=[]
    for url in sources:
        logger.info("Fetching source: %s", url)
        try:
            fetched.append(f"\nSOURCE {url}\n{fetch(url)}")
        except requests.RequestException as e:
            failures.append(f"{url}: {e}")
            logger.warning("Source fetch failed: %s", failures[-1])
    if len(fetched)<2: raise RuntimeError("Too few sources fetched: "+"; ".join(failures))
    if greece_tavernas:
        rotation = datetime.date.fromisoformat(TODAY).toordinal() % len(GREECE_DISCOVERY_CITIES)
        cities = (GREECE_DISCOVERY_CITIES[rotation],)
        category = "μουσικά μεζεδοπωλεία ρεμπετάδικα"
    else:
        cities = ("Αθήνα", "Θεσσαλονίκη")
        category = "μπουζούκια λαϊκές πίστες"
    social = []
    social_searches = []
    for city in cities:
        matches, search = search_social(f"{city} {category} ζωντανή μουσική πρόγραμμα {TODAY[:7]}")
        social.extend(matches)
        social_searches.append(search)
    logger.info("Calling OpenRouter model %s with %d directory pages and %d public social results",
                MODEL, len(fetched), len(social))
    fetched.extend(f"\nSOURCE {item['url']}\n{item['text']}" for item in social)
    source_text = "\n".join(fetched)
    proposed=call_llm(existing, source_text, proposal_instructions)
    logger.info("OpenRouter proposed %d patches and %d additions (%d warnings)",
                len(proposed["patches"]), len(proposed["additions"]), len(proposed["warnings"]))
    result,research=research_changes(existing, scope_proposals(proposed, allowed_types), verification_instructions, research_limit)
    logger.info("Reconciling listings and writing update")
    updated,changed,added=reconcile(existing,result,other_venues,taverna_ids=greece_tavernas)
    venue_bytes = (json.dumps({"updated": TODAY, "venues": updated}, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    venue_file.write_bytes(venue_bytes)
    report={"updated":TODAY,"model":MODEL,"sources":sources,"sourceFailures":failures,
            "changedIds":changed,"addedIds":added,"warnings":result.get("warnings",[]),"research":research,
            "dataSha256":hashlib.sha256(venue_bytes).hexdigest()}
    if greece_tavernas:
        report["socialSearch"] = social_searches[0]
    else:
        report["socialSearches"] = social_searches
    report_file.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description="Refresh a Greek live-music feed.")
    parser.add_argument("--greece-tavernas", action="store_true", help="Refresh live tavernas instead of bouzoukia.")
    parser.add_argument("--research-limit", type=int, choices=range(1, RESEARCH_LIMIT + 1), default=RESEARCH_LIMIT)
    args = parser.parse_args()
    main(args.greece_tavernas, args.research_limit)
