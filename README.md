# Greek Live Music daily updater — OpenRouter

1. Sign up at https://openrouter.ai/ with a personal Google/email account. No organization is required.
2. Create a key at https://openrouter.ai/settings/keys.
3. Upload this project to a personal public GitHub repository.
4. Add repository secret `OPENROUTER_API_KEY`.
5. Get a [Tavily free-tier key](https://app.tavily.com/) and add repository secret `TAVILY_API_KEY`. Keep pay-as-you-go disabled to avoid charges.
6. Run Actions > Daily venue update > Run workflow.
7. Review each agent's report for changes, quoted evidence, and warnings.
8. Deploy the website as a Render Static Site using the steps below.

The daily workflow uses `openrouter/free` in three independent jobs. A single publishing job commits the successful outputs. A failed agent leaves its existing feed untouched and does not block the others.

Each research agent owns one feed:

| Agent instructions | Feed | Run locally | Daily search cap |
|---|---|---|---|
| [Greece Bouzoukia](./jobs/bouzoukia-instructions.md) | [venues.json](./venues.json) | `python jobs/update.py --research-limit 6` | 6 |
| [Greece Tavernas](./jobs/greece-tavernas-instructions.md) | [greece-tavernas.json](./greece-tavernas.json) | `python jobs/update.py --greece-tavernas --research-limit 2` | 2 |
| [Israel Tavernas](./jobs/israel-tavernas-instructions.md) | [israel-tavernas.json](./israel-tavernas.json) | `python jobs/update_israel_tavernas.py` | 3 |

From the repository root, install job dependencies with `pip install -r jobs/requirements.txt` and set both API keys before running an agent locally.

The agents request English, Hebrew, and Greek display text for supported fields on verified updates. The website uses the selected language when a translation is available and falls back to the canonical text otherwise. Existing listings are not bulk translated, and research reports and evidence quotes stay unchanged.

Both Greece feeds contain `updated` (an ISO date) and `venues` (the array of listing records). **All Venues** combines them; **Live Tavernas** reads just the Greek taverna feed. Israel Tavernas remains separate.

**Live Tavernas** has an **Atmosphere** filter. Selecting a category shows its recommendations in the list, with unverified places marked **Needs confirmation**. Their time notes are not verified schedules and do not change either feed.

The **Updates** tab shows the last check for each feed and the verified changes published today and in the previous two calendar days (Jerusalem time). The daily publishing job preserves these changes in `recent-updates.json`, so a later check with no changes does not erase them. Proposal notes, unverified leads, and research warnings are not shown on the site.

## Website and Render deployment

The Next.js site renders the three JSON feeds to HTML at build time. English, Hebrew (right to left), and Greek have their own URLs, e.g. `/en/`, `/he/israel/`, and `/el/tavernas/`. The interface is translated; listing details without translations stay in their published languages. For local development, enter `app/`, run `npm ci` and `npm run dev`, then open <http://localhost:3000>. To check the production export, run `npm run build` followed by `npm run test:static` from `app/`.

Next.js routes live in `app/src/app`, UI components in `app/src/components`, and `next-intl` catalogs in `app/src/i18n/messages`. Use `.tsx` for TypeScript files with JSX and `.ts` otherwise. Run `npm run typecheck` from `app/` to check types without a production build. Python research code and prompts live in `jobs/`; the feeds at the repository root are shared. Locale routes are generated at build time; there is no request-time language middleware.

1. Push the changes to `main`. In the [Render Dashboard](https://dashboard.render.com), use **New > Blueprint** and connect the GitHub repository. The root [`render.yaml`](./render.yaml) creates a Static Site. To configure one manually, use branch `main`, leave **Root Directory** blank so the shared feeds are included, set the build command to `npm --prefix app ci --include=dev && npm --prefix app run build`, publish directory to `app/out`, environment variable `SKIP_INSTALL_DEPS=true`, and **Auto-Deploy: On Commit**. There is no start command.
2. Deploy and open the Render URL. The Python API keys stay in GitHub Actions, not in Render. A commit to `main` that changes a venue feed or its latest update report triggers a new Render build when using the Blueprint.
3. If using a custom domain, add it in Render and set the Render build environment variable `SITE_URL` to the canonical origin (for example `https://music.example.com`). Redeploy so canonical links and the sitemap use that domain. Otherwise, the build uses Render's default site URL.

Keep an existing Flask Web Service in place until the new Static Site is verified and any custom domain is moved. If you redeploy Flask from this revision, leave the root directory blank, set the build command to `pip install -r app/legacy/requirements.txt`, and set the start command to `gunicorn --chdir app/legacy server:app`. The Static Site does not use this fallback.

The agents write `last-update.json`, `last-greece-tavernas-update.json`, and `last-israel-tavernas-update.json`, respectively. The Israel v3 feed keeps bilingual recurring venue programs and dated Greek live shows in separate arrays. The Israel agent requires two corroborating sources for researched updates, never guesses current lineups, archives past events for 30 days, and reports conflicts and stale checks for review. The initial v3 data was imported as supplied.

The updater logs each source fetch and the start of OpenRouter inference. The Greece agents also log proposal counts and record a warning when no actionable proposal reaches independent research; that outcome does not mean the listings were independently verified. Each OpenRouter attempt has a four-minute total deadline, including responses that keep sending data; timeouts are retried once. The workflow stops an agent after 23 minutes and skips publishing its output.

To see what the agents send to OpenRouter, enable **Log full OpenRouter prompts** when manually running **Daily venue update** (or set `OPENROUTER_LOG_PROMPTS=true` locally). Each agent logs its system and user messages in **Fetch, reconcile, and rebuild**, labeled by the expected output fields. Retries reuse the same prompt. Prompt logs include listings and fetched public text but not request headers or API keys; leave the option off if you do not want that text in the run logs. The short Tavily search queries are separate from these prompts.

The updater requests up to 4,096 output tokens and asks OpenRouter to disable reasoning so JSON has room in the output budget. It retries once if the completion is empty, malformed, or cut short by a length limit. If both attempts fail, the error reports both causes. An unusable retry or an OpenRouter API error fails the agent without publishing its output.

The agents use Tavily for web evidence and OpenRouter to evaluate it. The daily workflow makes at most eleven advanced searches and eight basic searches (30 credits, at most 930 in a 31-day month), within Tavily's documented free allowance of 1,000 credits per month. Manual runs and other uses of the same key count toward that allowance. Proposals without corroborating citations stay unpublished. No paid OpenRouter search plugin is used.

The Bouzoukia agent checks directory pages and searches public Facebook and Instagram for both Athens and Thessaloniki every run. The Greece Tavernas agent still rotates through Athens, Piraeus, and Thessaloniki. Both use social snippets as discovery leads alongside directory pages; their separate venue checks use open-web results and prefer Greek names and neighborhoods. Public results are not exhaustive, and the daily verification caps still apply. The Israel agent searches in Hebrew: it checks a known branch, rechecks a stale show or rotates through familiar leads, and searches a rotating city for new tavernas or shows, including on both platforms. Its report records the city under `discoveryCity`.

The Bouzoukia report records both cities' queries and returned links under `socialSearches`; taverna reports use `socialSearch` for their single query. Empty results are recorded. These are search snippets, not proof that a post was opened or verified; private posts and stories are not accessible. Dated public posts can count toward verification, but one publisher's posts across platforms count once.


All jobs use the same starting commit. If someone pushes to the selected branch during a run, Git rejects the publish rather than overwriting their changes. Start a new run to regenerate from the updated branch.
