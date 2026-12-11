# Telegram Member Bot (prototype)

A Persian Telegram bot prototype for voluntary group discovery, referral links,
points, and manual admin review.

## GitHub Actions test setup

1. Create a **private** GitHub repository and upload these files.
2. Open Settings → Secrets and variables → Actions → New repository secret.
3. Add `BOT_TOKEN` (from BotFather) and `ADMIN_ID` (your numeric Telegram ID).
4. Open Actions → "Run Telegram bot (test)" → Run workflow.
5. While the workflow is running, open your Telegram bot and send `/start`.

Admin commands:
- `/addgroup Group title | https://t.me/group_link`
- `/stats`

## Important limitations

GitHub Actions is for a short prototype run, not 24/7 hosting. This workflow
runs for about four minutes. The SQLite database is stored on the temporary
runner and is lost when the job ends. Do not use this prototype as a production
points ledger. For persistent data and continuous operation, move to a host
with persistent storage and a managed database.

Membership review is manual: users submit a review request and the admin
approves or rejects it. The bot does not force users to join groups.
