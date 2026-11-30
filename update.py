#!/usr/bin/env python3
import os, re, json, hashlib, datetime, html
import logging
from pathlib import Path
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).parent
INDEX = ROOT / "index.html"
REPORT = ROOT / "last-update.json"
SOURCES = [
    "https://outnow.gr/mpouzoukia-evdomadiaio-programma/",
    "https://outnow.gr/mpouzoukia/",
    "https://kleisetrapezi.gr/en/poli/athina/bouzoukia/",
    "https://kleisetrapezi.gr/en/events/",
]
API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
MODEL = os.environ.get("OPENROUTER_MODEL", "openrouter/free")
BASE_URL = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
TODAY = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2))).date().isoformat()
logger = logging.getLogger(__name__)

def fetch(url):
    r = requests.get(url, timeout=40, headers={"User-Agent":"GreekMusicDirectory/1.0 (+daily public-data refresh)"})
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    for tag in soup(["script","style","noscript","svg"]): tag.decompose()
    text = " ".join(soup.get_text(" ", strip=True).split())
    return text[:55000]

def current_data(page):
    m = re.search(r"const DATA=(\[.*?\]);let day=", page, re.S)
    if not m: raise RuntimeError("Could not find const DATA in index.html")
    return json.loads(m.group(1)), m

def parse_completion(response):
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
            for key in ("patches", "additions"))
        and isinstance(result.get("warnings"), list)
        and all(isinstance(warning, str) for warning in result["warnings"])
    ):
        raise ValueError(f"OpenRouter completion has invalid patches, additions, or warnings ({context})")
    return result

def call_llm(existing, source_text):
    if not API_KEY: raise RuntimeError("OPENROUTER_API_KEY is missing")
    compact = [{k:v for k,v in x.items() if k not in ("image",)} for x in existing]
    prompt = f'''You maintain an English directory of Greek live-music venues.
Today is {TODAY}. Compare EXISTING_DATA with the supplied SOURCE_TEXT from OutNow and Kleise Trapezi.
Return JSON only, as an object with keys "patches", "additions", "warnings".
- patches: array of objects containing id plus only fields that must change.
- additions: genuinely new venues, with venue, city, area, artists, days, price, status, note, confidence, type, sourceName, sourceUrl, checked.
- warnings: short strings for conflicts that require human review.
Rules:
1. Never invent artists, dates, days, prices, addresses, photos or statuses.
2. Prefer the weekly OutNow page for operating day/status; prefer Kleise Trapezi for venue detail/price/map.
3. If sources conflict, do not silently choose. Set confidence to "Conflicting sources" and explain in note.
4. A stale event page must not override a newer closure/change report.
5. Translate Greek content into concise English. Days must use Mon,Tue,Wed,Thu,Fri,Sat,Sun,TBA.
6. Preserve an existing listing unless a source explicitly marks it closed; closed listings remain in the data with status Closed.
7. Do not output an addition if the venue already exists under a spelling variant.
EXISTING_DATA:
{json.dumps(compact,ensure_ascii=False)}
SOURCE_TEXT:
{source_text}
'''
    for attempt in (1, 2):
        r = requests.post(f"{BASE_URL}/chat/completions", timeout=120,
          headers={"Authorization":f"Bearer {API_KEY}","Content-Type":"application/json"},
          json={"model":MODEL,"temperature":0,"response_format":{"type":"json_object"},
                "messages":[{"role":"system","content":"You are a conservative data reconciliation engine. Output valid JSON only."},{"role":"user","content":prompt}]})
        r.raise_for_status()
        try:
            return parse_completion(r.json())
        except ValueError as exc:
            if attempt == 2:
                raise RuntimeError(f"OpenRouter returned no usable completion after two attempts: {exc}") from None
            logger.warning("%s; retrying once", exc)

def valid_days(days):
    return isinstance(days,list) and all(x in {"Mon","Tue","Wed","Thu","Fri","Sat","Sun","TBA"} for x in days)

def reconcile(existing, result):
    allowed={"venue","city","area","artists","days","price","status","note","confidence","type","sourceName","sourceUrl","checked","image"}
    by_id={x["id"]:x for x in existing}
    changed=[]
    for p in result.get("patches",[]):
        i=p.get("id")
        if i not in by_id: continue
        clean={k:v for k,v in p.items() if k in allowed}
        if "days" in clean and not valid_days(clean["days"]): continue
        if clean:
            clean["checked"]=TODAY
            by_id[i].update(clean); changed.append(i)
    names={re.sub(r"\W+","",x["venue"].lower()) for x in existing}
    next_id=max(by_id)+1 if by_id else 1
    added=[]
    for a in result.get("additions",[]):
        if not a.get("venue") or not valid_days(a.get("days",[])): continue
        key=re.sub(r"\W+","",a["venue"].lower())
        if key in names: continue
        row={k:a.get(k,"") for k in allowed}
        row.update(id=next_id,checked=TODAY,image="")
        existing.append(row); names.add(key); added.append(next_id); next_id+=1
    return existing,changed,added

def main():
    page=INDEX.read_text(encoding="utf-8")
    existing, match=current_data(page)
    fetched=[]
    failures=[]
    for url in SOURCES:
        logger.info("Fetching source: %s", url)
        try:
            fetched.append(f"\nSOURCE {url}\n{fetch(url)}")
        except requests.RequestException as e:
            failures.append(f"{url}: {e}")
            logger.warning("Source fetch failed: %s", failures[-1])
    if len(fetched)<2: raise RuntimeError("Too few sources fetched: "+"; ".join(failures))
    source_text="\n".join(fetched)
    logger.info("Calling OpenRouter model %s with %d sources", MODEL, len(fetched))
    result=call_llm(existing, source_text)
    logger.info("Reconciling listings and writing update")
    updated,changed,added=reconcile(existing,result)
    new_json=json.dumps(updated,ensure_ascii=False,separators=(",",":"))
    page=page[:match.start(1)]+new_json+page[match.end(1):]
    page=re.sub(r"FULL SOURCE SCAN · UPDATED [^<]+",f"AUTO UPDATED · {TODAY} · {len(updated)} LISTINGS",page, count=1)
    INDEX.write_text(page,encoding="utf-8")
    report={"updated":TODAY,"model":MODEL,"sources":SOURCES,"sourceFailures":failures,
            "changedIds":changed,"addedIds":added,"warnings":result.get("warnings",[]),
            "dataSha256":hashlib.sha256(new_json.encode()).hexdigest()}
    REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    main()
