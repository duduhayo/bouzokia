# Greek Live Music daily updater — OpenRouter

1. Sign up at https://openrouter.ai/ with a personal Google/email account. No organization is required.
2. Create a key at https://openrouter.ai/settings/keys.
3. Upload this project to a personal public GitHub repository.
4. Add repository secret `OPENROUTER_API_KEY`.
5. Get a [Tavily free-tier key](https://app.tavily.com/) and add repository secret `TAVILY_API_KEY`. Keep pay-as-you-go disabled to avoid charges.
6. Run Actions > Daily venue update > Run workflow.
7. Review `last-update.json`, especially `warnings` and `research` (source URLs, quoted evidence, and check dates).
8. Optional: enable GitHub Pages from main/root.

The workflow uses `openrouter/free` once daily and keeps the existing site unchanged if fetching or inference fails.

Edit [updater-instructions.md](./updater-instructions.md) to change what the AI proposes and how it verifies evidence. Use the **Live Tavernas** header tab to see tavernas and meze venues with verified live shows. This view shares the directory's search, city, day, and status filters.

The website and updater both use [venues.json](./venues.json). It contains `updated` (an ISO date) and `venues` (the array of listing records). The report's `dataSha256` hashes the exact file bytes. For a local preview, run `python server.py` and open <http://localhost:10000>; opening the HTML directly will not load the JSON.

The updater logs each source fetch and the start of OpenRouter inference. If it runs longer than seven minutes, the workflow stops it and skips the commit.

The updater retries once if OpenRouter returns an empty or malformed completion. If the retry is also unusable, or OpenRouter reports an API error, the workflow fails without publishing.

OpenRouter proposes changes from the directory sources and then evaluates independent web evidence returned by Tavily. Only new, changed, and conflicting listings are researched. The updater makes at most eight advanced searches per run (16 credits), within Tavily's documented free allowance of 1,000 credits per month for a single daily run. Manual runs and other uses of the same key count toward that allowance. Proposals without corroborating citations stay unpublished; unchanged listings are not revalidated. No paid OpenRouter search plugin is used.

Up to three proposed **Live Taverna** updates get first access to that eight-search budget, so a long list of club updates cannot crowd them out. Any unused priority slots are available to other proposals.

The workflow checks out the latest commit on the selected branch, even on a rerun. If someone pushes to that branch while the updater is running, Git rejects the push rather than overwriting their changes. Start a new run to regenerate from the updated branch.
