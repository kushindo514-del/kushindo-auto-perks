# Kushindo Auto-Perks

Automatically generates a purple-and-gold PNG showing Kushindo's current faction upgrades and publishes it at a stable GitHub Pages URL.

## Torn API usage and disclosure

This project uses a Torn API key only to read Kushindo's faction upgrade tree and basic faction details (respect and rank), then render those details into a public image. It does not perform actions in Torn, modify faction data, or provide combat automation.

| Torn API disclosure | How this project uses it |
|---|---|
| Data storage | The generated faction image is published persistently on GitHub Pages and replaced after each successful refresh. |
| Data sharing | General public: anyone with the image URL can view the published faction upgrade image. |
| Purpose | Public community information: displaying Kushindo's current faction upgrades, mode, respect and rank. |
| API key storage and sharing | Stored as a GitHub Actions repository secret; used only by the automation. The key is not committed to the repository or included in the image. |
| Key access required | Faction → Basic (public) and Faction → Upgrades (Minimal Access). A custom key limited to these selections is sufficient. |

Keep the API key in the repository's **Settings → Secrets and variables → Actions** as `TORN_API_KEY`. Never paste it into source code, issues, commits, or public messages. Repository administrators and people with appropriate repository permissions may be able to change the automation, so only grant repository access to people you trust.

Torn's API is read-only. The project makes up to two API requests per successful refresh: one for faction upgrades and one optional request for basic faction details.

## What it does

- Reads the faction upgrade tree from Torn API v2.
- Generates a transparent `perks.png`.
- Runs hourly through GitHub Actions.
- Deploys the latest image to GitHub Pages without creating a new Git commit for each scheduled refresh.

## One-time setup

1. Create a Torn API key with **Minimal Access** and the **Faction → Upgrades** selection enabled. The **Faction → Basic** selection is public. A custom key with only these selections is sufficient.
2. In this GitHub repository, open **Settings → Secrets and variables → Actions**.
3. Select **New repository secret**.
4. Set the name to `TORN_API_KEY` and paste your Torn API key as the value.
5. Open **Settings → Pages** and set **Build and deployment → Source** to **GitHub Actions**.
6. Open **Actions** and enable workflows if GitHub asks.

The faction ID is set to `16247` (Kushindo).

## Image URL for Torn

Once the workflow succeeds, use:

```
https://kushindo514-del.github.io/kushindo-auto-perks/perks.png
```

The URL remains stable while GitHub Pages replaces the published image on each successful run. CDN or browser caching may delay the visible refresh briefly.

## Schedule

GitHub Actions uses UTC cron scheduling: `0 * * * *` (once at the start of each hour). GitHub may delay scheduled runs slightly during periods of high load. A push to the main branch or a manual workflow run also triggers an immediate refresh.
