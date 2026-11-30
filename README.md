# Kushindo Auto-Perks

Automatically generates a purple-and-gold PNG showing Kushindo's current faction upgrades.

## What it does

- Reads the faction upgrade tree from Torn API v2.
- Generates `perks.png`.
- Runs every 15 minutes through GitHub Actions.
- Commits the refreshed image to this repository, keeping the image path stable.

## One-time setup

1. Create a Torn API key with **Minimal Access** and the **Faction → Upgrades** selection enabled. A custom key with only that selection is sufficient.
2. In this GitHub repository, open **Settings → Secrets and variables → Actions**.
3. Select **New repository secret**.
4. Set the name to `TORN_API_KEY` and paste your Torn API key as the value.
5. Open **Actions** and enable workflows if GitHub asks.
6. Open **Update Kushindo faction perks image** and click **Run workflow** for the first update.

The faction ID is currently set to `16247` (Kushindo).

## Image URL for Torn

Use this image URL in the faction description:

```
https://raw.githubusercontent.com/kushindo514-del/kushindo-auto-perks/main/perks.png
```

The URL remains the same while the image file is replaced on each successful run. GitHub's raw-content CDN and Torn's image cache may take a short time to show a newly published version.

## API key and data handling

The Torn API key is stored as a GitHub Actions repository secret. It is not written to the generated image or committed to the repository. The workflow only requests the faction upgrades endpoint and publishes the resulting public image.

The Torn API is read-only. This project does not edit the faction description or perform actions inside Torn.

## Schedule

GitHub Actions uses UTC cron scheduling: `*/15 * * * *` (minute 0, 15, 30 and 45 of every hour). GitHub may delay scheduled runs slightly during periods of high load.
