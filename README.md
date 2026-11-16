# Yitbarek Portfolio Telegram Bot

A small Telegram portfolio bot with an inline menu for About, Skills, Projects,
Education, Links, and Contact.

## 1. Requirements

- Python 3.10 or newer
- A bot token from @BotFather

## 2. Install and configure

```bash
# Windows PowerShell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env` and replace the example value with your BotFather token:

```env
BOT_TOKEN=123456:your_real_token
```

Do not share the token or commit `.env` to GitHub.

## 3. Customize your portfolio

Open `bot/main.py` and edit the configuration near the top:

- `NAME`, `TITLE`, `BIO`
- `SKILLS`
- `PROJECTS`
- `LINKS`
- `TELEGRAM_CONTACT`
- `WEBSITE_URL`

Only publish details and links you want to make public.

## 4. Run locally

```bash
python -m bot.main
```

Open your bot in Telegram and send `/start`.

## 5. Put it in your Telegram bio

After deploying the bot, open its public Telegram link:

`https://t.me/Yitbarekkbot`

Add that link to your Telegram bio. Your username comes from the bot you created
with BotFather; it is not the token.

## 6. Deploying

For continuous operation, deploy the project to a Python hosting service that
supports long-running processes. Set the environment variable `BOT_TOKEN` in
the host's dashboard, install `requirements.txt`, and use this start command:

```bash
python -m bot.main
```

Do not run two polling instances with the same token at the same time.

## BotFather setup (optional)

In @BotFather, use `/setcommands` and select your bot, then paste:

```text
start - Open the portfolio
about - About me
skills - Technical skills
projects - Selected projects
education - Education
links - Find me online
contact - Contact
help - Help
```
