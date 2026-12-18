# Yitbarek Portfolio Telegram Bot

A Python Telegram bot that introduces Yitbarek, shares his verified portfolio
projects and technical interests, and points visitors to public contact and
social links. The bot uses `python-telegram-bot` and a local SQLite database.

## Run locally

Requirements: Python 3.10 or newer and a Telegram bot token from BotFather.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a `.env` file in the project root with the token:

```env
BOT_TOKEN=your-token-from-botfather
```

Keep `.env` private and out of version control. A deployment-provided
`BOT_TOKEN` takes precedence over the local `.env` value.

Start the bot with:

```powershell
python -m bot.main
```

Open the bot in Telegram and send `/start`.

## Commands

- `/start` — introduction and main menu
- `/menu` or `/home` — open the main menu
- `/about` — biography and educational activities
- `/skills` — technologies and tools
- `/projects` — project list and details
- `/education` — education
- `/links` — portfolio, code, video, and social links
- `/contact` — public contact channels
- `/help` — command guide

Visitors can also ask common portfolio questions in natural language. Answers
come from the local profile and a small set of fixed technology explanations;
the bot does not use an external AI service or browse the web.

## Portfolio data

`bot/database.py` defines the verified initial profile, projects, and skills.
At startup, the bot creates the SQLite tables and synchronizes those records.
The profile values and selected projects have explicit upgrade handling so an
older database receives the corrected details and loses known sample records.

## Deployment

Use a Python host that supports a long-running process. Install
`requirements.txt`, set `BOT_TOKEN` in the host's environment, and run
`python -m bot.main`. The process also starts a small HTTP health endpoint on
the configured `PORT` (default `8080`). Run only one long-polling instance per
bot token.
