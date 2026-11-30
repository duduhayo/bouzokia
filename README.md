# Greek Live Music daily updater — OpenRouter

1. Sign up at https://openrouter.ai/ with a personal Google/email account. No organization is required.
2. Create a key at https://openrouter.ai/settings/keys.
3. Upload this project to a personal public GitHub repository.
4. Add repository secret `OPENROUTER_API_KEY`.
5. Get a [Tavily free-tier key](https://app.tavily.com/) and add repository secret `TAVILY_API_KEY`. Keep pay-as-you-go disabled to avoid charges.
6. Run Actions > Daily venue update > Run workflow.
7. Review each agent's report for changes, quoted evidence, and warnings.
8. Optional: enable GitHub Pages from main/root.

The daily workflow uses `openrouter/free` in three independent jobs. A single publishing job commits the successful outputs. A failed agent leaves its existing feed untouched and does not block the others.

Each research agent owns one feed:

| Agent instructions | Feed | Run locally | Daily search cap |
|---|---|---|---|
| [Greece Bouzoukia](./bouzoukia-instructions.md) | [venues.json](./venues.json) | `python update.py --research-limit 4` | 4 |
| [Greece Tavernas](./greece-tavernas-instructions.md) | [greece-tavernas.json](./greece-tavernas.json) | `python update.py --greece-tavernas --research-limit 2` | 2 |
| [Israel Tavernas](./israel-tavernas-instructions.md) | [israel-tavernas.json](./israel-tavernas.json) | `python update_israel_tavernas.py` | 2 |

Set both API keys in the environment before running an agent locally.

Both Greece feeds contain `updated` (an ISO date) and `venues` (the array of listing records). **All Venues** combines them; **Live Tavernas** reads just the Greek taverna feed. Israel Tavernas remains separate. For a local preview, run `python server.py` and open <http://localhost:10000>; opening the HTML directly will not load the JSON.

The header language switcher supports English, Hebrew (right to left), and Greek, and remembers the selection in the browser. It translates the interface across all three tabs; listing details stay in the published languages when the feeds do not provide a translation.

The agents write `last-update.json`, `last-greece-tavernas-update.json`, and `last-israel-tavernas-update.json`, respectively. The Israel v3 feed keeps bilingual recurring venue programs and dated Greek live shows in separate arrays. The Israel agent rotates through branches and uses its second search to recheck a stale show or discover shows when none are due. It requires two corroborating sources for researched updates, never guesses current lineups, archives past events for 30 days, and reports conflicts and stale checks for review. The initial v3 data was imported as supplied.

The updater logs each source fetch and the start of OpenRouter inference. If it runs longer than seven minutes, the workflow stops it and skips the commit.

The updater retries once if OpenRouter returns an empty or malformed completion. If the retry is also unusable, or OpenRouter reports an API error, the workflow fails without publishing.

The agents use Tavily for web evidence and OpenRouter to evaluate it. The daily workflow makes at most eight advanced searches total (16 credits), within Tavily's documented free allowance of 1,000 credits per month for a single daily run. Manual runs and other uses of the same key count toward that allowance. Proposals without corroborating citations stay unpublished. No paid OpenRouter search plugin is used.


All jobs use the same starting commit. If someone pushes to the selected branch during a run, Git rejects the publish rather than overwriting their changes. Start a new run to regenerate from the updated branch.
