# Kushindo Auto-Perks

Automatically generates a purple-and-gold PNG showing Kushindo's current faction upgrades and publishes it at a stable GitHub Pages URL.

## What it does

- Reads the faction upgrade tree from Torn API v2.
- Generates `perks.png`.
- Runs every 15 minutes through GitHub Actions.
- Deploys the latest image to GitHub Pages without creating a new Git commit every 15 minutes.

## One-time setup

1. Create a Torn API key with **Minimal Access** and the **Faction → Upgrades** selection enabled. A custom key with only that selection is sufficient.
2. In this GitHub repository, open **Settings → Secrets and variables → Actions**.
3. Select **New repository secret**.
4. Set the name to `TORN_API_KEY` and paste your Torn API key as the value.
5. Open **Settings → Pages** and set **Build and deployment → Source** to **GitHub Actions**.
6. Open **Actions** and enable workflows if GitHub asks.
7. Open **Actions → Update Kushindo faction perks image** and click **Run workflow** for the first update.

The faction ID is set to `16247` (Kushindo).

## Image URL for Torn

Once the first workflow run succeeds, use:

```
https://kushindo514-del.github.io/kushindo-auto-perks/perks.png
```

The URL remains stable while GitHub Pages replaces the published image on each successful run. CDN caching may delay the visible refresh briefly.

## API key and permissions

The Torn API key is stored as a GitHub Actions repository secret. It is not written to the generated image or committed to the repository. The workflow only reads the faction upgrades endpoint and publishes the resulting image.

Use a Torn API key with **Minimal Access** and the **Faction → Upgrades** selection. The Torn API is read-only; this project does not edit your faction description or perform actions inside Torn.

## Schedule

GitHub Actions uses UTC cron scheduling: `*/15 * * * *` (minute 0, 15, 30 and 45 of every hour). GitHub may delay scheduled runs slightly during periods of high load.
