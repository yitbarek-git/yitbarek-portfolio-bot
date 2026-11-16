import logging
import os
from html import escape

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is missing. Add it to your .env file.")

# Edit these portfolio details before publishing.
NAME = "Yitbarek Kifleyohans Mekasha"
TITLE = "Software Engineering Student | Full-stack Developer"
UNIVERSITY = "Bahir Dar University"
BIO = (
    "I build software, explore technology, and create educational content. "
    "I am interested in practical software engineering and useful digital products."
)
SKILLS = ["Python", "Java", "C++", "JavaScript", "TypeScript", "React", "Node.js", "MySQL"]
PROJECTS = [
    ("Aplus Academy", "An educational platform and learning community for Ethiopian university students."),
    ("Telegram Enrollment Bot", "A Telegram bot for handling student registration and payment-review workflows."),
    ("Personal Portfolio", "A place to present my work, skills, and contact links."),
]
LINKS = [
    ("GitHub", "https://github.com/yitbarek-git"),
    ("Aplus Academy YouTube", "https://www.youtube.com/@aplusacademy1"),
]
# Add your own public email, website, or contact username if you want them shown.
TELEGRAM_CONTACT = "@Yitbarek_2"
WEBSITE_URL = ""


logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("portfolio-bot")


def menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("👤 About me", callback_data="about"),
            InlineKeyboardButton("🧰 Skills", callback_data="skills"),
        ],
        [
            InlineKeyboardButton("🚀 Projects", callback_data="projects"),
            InlineKeyboardButton("🎓 Education", callback_data="education"),
        ],
        [
            InlineKeyboardButton("🔗 Links", callback_data="links"),
            InlineKeyboardButton("✉️ Contact", callback_data="contact"),
        ],
    ])


def about_text() -> str:
    return (
        f"<b>{escape(NAME)}</b>\n"
        f"<i>{escape(TITLE)}</i>\n\n"
        f"{escape(BIO)}"
    )


def skills_text() -> str:
    return "<b>Technical skills</b>\n\n" + " • ".join(escape(s) for s in SKILLS)


def projects_text() -> str:
    sections = []
    for title, description in PROJECTS:
        sections.append(f"<b>{escape(title)}</b>\n{escape(description)}")
    return "<b>Selected projects</b>\n\n" + "\n\n".join(sections)


def education_text() -> str:
    return (
        "<b>Education</b>\n\n"
        f"Software Engineering student\n{escape(UNIVERSITY)}"
    )


def links_text() -> str:
    rows = [f'• <a href="{escape(url, quote=True)}">{escape(label)}</a>' for label, url in LINKS]
    if WEBSITE_URL:
        rows.append(f'• <a href="{escape(WEBSITE_URL, quote=True)}">Portfolio website</a>')
    return "<b>Find me online</b>\n\n" + "\n".join(rows)


def contact_text() -> str:
    return (
        "<b>Contact</b>\n\n"
        f"Telegram: {escape(TELEGRAM_CONTACT)}\n\n"
        "For project discussions, collaboration, or professional opportunities, "
        "send me a message on Telegram."
    )


CONTENT = {
    "about": about_text,
    "skills": skills_text,
    "projects": projects_text,
    "education": education_text,
    "links": links_text,
    "contact": contact_text,
}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = (
        f"Hello! I'm <b>{escape(NAME)}</b>'s portfolio bot.\n\n"
        "Explore my background, technical skills, projects, and contact links "
        "using the buttons below."
    )
    await update.effective_message.reply_text(
        message,
        parse_mode=ParseMode.HTML,
        reply_markup=menu_keyboard(),
        disable_web_page_preview=True,
    )


async def show_section(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    section = query.data
    builder = CONTENT.get(section)
    if not builder:
        await query.edit_message_text("That section is not available.", reply_markup=menu_keyboard())
        return
    await query.edit_message_text(
        builder(),
        parse_mode=ParseMode.HTML,
        reply_markup=menu_keyboard(),
        disable_web_page_preview=True,
    )


async def section_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    command = update.effective_message.text.split()[0].split("@")[0].lstrip("/")
    section = command
    builder = CONTENT.get(section)
    if not builder:
        await start(update, context)
        return
    await update.effective_message.reply_text(
        builder(),
        parse_mode=ParseMode.HTML,
        reply_markup=menu_keyboard(),
        disable_web_page_preview=True,
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Use /start to open the portfolio menu.\n"
        "Commands: /about, /skills, /projects, /education, /links, /contact"
    )


async def unknown_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "I’m a portfolio bot, so I can show information about my owner. "
        "Use /start to explore the menu."
    )


def main() -> None:
    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler(
        ["about", "skills", "projects", "education", "links", "contact"],
        section_command,
    ))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(show_section))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, unknown_message))
    application.add_handler(MessageHandler(~filters.TEXT, unknown_message))

    logger.info("Portfolio bot is starting...")
    application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
