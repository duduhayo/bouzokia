# Greek Live Music — daily auto-update

This repository refreshes `index.html` once per day from:

- OutNow weekly schedule: https://outnow.gr/mpouzoukia-evdomadiaio-programma/
- OutNow Athens listings: https://outnow.gr/mpouzoukia/
- Kleise Trapezi Athens map/list: https://kleisetrapezi.gr/en/poli/athina/bouzoukia/
- Kleise Trapezi events: https://kleisetrapezi.gr/en/events/

## Setup (about 10 minutes)

1. Create a GitHub repository and upload all files, including `.github/workflows/daily-update.yml`.
2. Create a free Groq API key at https://console.groq.com/keys.
3. In the GitHub repository, open **Settings → Secrets and variables → Actions → New repository secret**.
4. Name it `GROQ_API_KEY` and paste the key.
5. Open **Actions → Daily venue update → Run workflow** once to test.
6. Optional: enable **Settings → Pages → Deploy from branch → main / root** to publish the website free.

The workflow runs daily at 04:17 UTC, which is 06:17 in Israel during winter time. GitHub scheduled jobs can start a little late.

## Safety model

- Source pages are fetched directly and stripped to text.
- The LLM returns patches, not a fully invented replacement directory.
- Existing entries are preserved.
- Closures stay visible and are marked `Closed`.
- Conflicting sources are labelled for review.
- Invalid weekday values and duplicate additions are rejected.
- If fetching or the API fails, the workflow fails and the last good website remains unchanged.
- Every run writes `last-update.json` with changed IDs, added IDs, warnings, failures and a SHA-256 hash.

## Important limitation

An LLM can still misunderstand a source. For travel-critical information, keep the page warning users to call the venue before paying. Review `last-update.json` after each run, especially its `warnings` field.

## Optional stronger production setup

For higher reliability, split `index.html` into a stable UI plus `data.json`, and publish only after a human approval when `warnings` is non-empty. The included version modifies the existing embedded data so it works with the current site immediately.
