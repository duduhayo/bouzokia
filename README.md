# Greek Live Music daily updater — OpenRouter

1. Sign up at https://openrouter.ai/ with a personal Google/email account. No organization is required.
2. Create a key at https://openrouter.ai/settings/keys.
3. Upload this project to a personal public GitHub repository.
4. Add repository secret `OPENROUTER_API_KEY`.
5. Run Actions > Daily venue update > Run workflow.
6. Review `last-update.json`, especially `warnings`.
7. Optional: enable GitHub Pages from main/root.

The workflow uses `openrouter/free` once daily and keeps the existing site unchanged if fetching or inference fails.

The updater logs each source fetch and the start of OpenRouter inference. If it runs longer than seven minutes, the workflow stops it and skips the commit.

The updater retries once if OpenRouter returns an empty or malformed completion. If the retry is also unusable, or OpenRouter reports an API error, the workflow fails without publishing.

The workflow checks out the latest commit on the selected branch, even on a rerun. If someone pushes to that branch while the updater is running, Git rejects the push rather than overwriting their changes. Start a new run to regenerate from the updated branch.
