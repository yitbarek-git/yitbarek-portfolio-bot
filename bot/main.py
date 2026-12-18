from __future__ import annotations

import html
import logging
import os
import re
import threading
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Optional
from urllib.parse import urlsplit

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
    constants,
)
from telegram.error import BadRequest, NetworkError, TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)


from dotenv import load_dotenv

from bot.database import (
    get_all_projects,
    get_all_skills,
    get_profile,
    init_db,
    seed_initial_data,
)

# Load local settings without overriding secrets supplied by the deployment.
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)

BOT_TOKEN: str = os.environ.get("BOT_TOKEN", "").strip()
try:
    PORT: int = int(os.environ.get("PORT", "8080"))
    if not 1 <= PORT <= 65535:
        raise ValueError
except ValueError:
    PORT = 8080

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("portfolio_bot")


OWNER_NAME: str = "Yitbarek"
OWNER_TITLE: str = "Junior Full-Stack Developer & Software Engineering Student"
OWNER_TG_USERNAME: str = "Yitbarek_2"
OWNER_EMAIL: str = "ykifleyohans@gmail.com"
GITHUB_URL: str = "https://github.com/yitbarek-git"
YOUTUBE_URL: str = "https://www.youtube.com/@yitbarekk"
WEBSITE_URL: str = "https://yitbarekk.vercel.app/"

SKILL_GROUPS: list[tuple[str, list[str]]] = [
    ("Programming Languages", ["Python", "Java", "C++", "JavaScript", "TypeScript"]),
    ("Frontend", ["HTML", "CSS", "React"]),
    ("Backend", ["Node.js", "Express", "REST APIs", "python-telegram-bot"]),
    ("Databases", ["MySQL", "SQLite"]),
]

EDUCATION_DEGREE: str = "Software Engineering"
EDUCATION_INSTITUTION: str = "Bahir Dar University"
EDUCATION_FOCUS: list[str] = ["Software Engineering"]

# The project and skill records are loaded from SQLite when main() starts.
PROJECTS: list[dict] = []
DATABASE_SKILLS: list[dict] = []

BIO: str = (
    "I'm a junior full-stack developer and Software Engineering student at "
    "Bahir Dar University. I build web applications, backend services, and "
    "Python automation tools while developing my skills through hands-on projects."
)
TECH_INTERESTS: list[str] = [
    "Full-stack web development and APIs",
    "Python automation and Telegram bots",
    "C++ programming and systems projects",
    "Backend development and databases",
    "Java and software engineering",
]
CONTENT_TEXT: str = (
    "I'm the founder of Aplus Academy and create programming and technology "
    "learning content for university students, including educational material "
    "about AI, digital skills, and learning."
)
YOUTUBE_ACADEMY_URL: str = "https://www.youtube.com/@aplusacademy1"
TIKTOK_URL: str = "https://www.tiktok.com/@yitbarekk21"
LINKEDIN_URL: str = "https://et.linkedin.com/in/yitbarekk"
APLUS_URL: str = "https://aplusacademy-flame.vercel.app/"
PROJECT_LINKS: dict[str, list[tuple[str, str]]] = {
    "Ethiomarket": [("💻 GitHub", "https://github.com/yitbarek-git/Ethiomarket-app")],
    "Personal Portfolio Bot": [("💻 GitHub", "https://github.com/yitbarek-git/yitbarek-portfolio-bot")],
    "A+ Academy Telegram Bot": [("💻 GitHub", "https://github.com/yitbarek-git/telegram-Bot")],
    "Advanced Text Editor (C++)": [("💻 GitHub", "https://github.com/yitbarek-git/advanced-text-editor-cpp")],
    "Restaurant System": [("💻 GitHub", "https://github.com/yitbarek-git/restaurant-system")],
    "Personal Portfolio Website": [("🌐 Live Site", WEBSITE_URL)],
    "Aplus Academy": [
        ("🌐 Academy Website", APLUS_URL),
        ("💻 GitHub", "https://github.com/yitbarek-git/Aplus-Academy"),
    ],
}
PROJECT_DISPLAY_ORDER: list[str] = [
    "Ethiomarket", "Anchor Solutions", "Aplus Academy",
    "Personal Portfolio Website", "Personal Portfolio Bot",
    "A+ Academy Telegram Bot", "Advanced Text Editor (C++)", "Restaurant System",
]
RATE_LIMIT_COUNT: int = 12
RATE_LIMIT_SECONDS: int = 60
MAX_MESSAGE_LENGTH: int = 1500


CB_MENU: str = "menu"
CB_NOOP: str = "noop"
CB_SECTION_PREFIX: str = "sec:"
CB_PROJECT_PREFIX: str = "proj:"
CB_PROJECT_PREV: str = "proj:prev:"
CB_PROJECT_NEXT: str = "proj:next:"


def _esc(text: str) -> str:
    return html.escape(str(text), quote=False)


def _safe_https_url(value: str) -> str | None:
    try:
        parsed = urlsplit(value)
    except ValueError:
        return None
    if (
        parsed.scheme != "https"
        or parsed.hostname not in {"github.com", "youtube.com", "www.youtube.com", "yitbarekk.vercel.app"}
        or parsed.username
        or parsed.password
    ):
        return None
    return value


def _safe_email(value: str) -> str | None:
    return value if re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+", value) else None


def _bullet(items: list[str]) -> str:
    return "\n".join(f"• {_esc(item)}" for item in items)


def _tech_line(items: list[str]) -> str:
    return " • ".join(_esc(item) for item in items)


def _main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("👤 About Me", callback_data=f"{CB_SECTION_PREFIX}about"),
                InlineKeyboardButton("🛠 Skills", callback_data=f"{CB_SECTION_PREFIX}skills"),
            ],
            [
                InlineKeyboardButton("📂 Projects", callback_data=f"{CB_SECTION_PREFIX}projects"),
                InlineKeyboardButton("🎓 Education", callback_data=f"{CB_SECTION_PREFIX}education"),
            ],
            [
                InlineKeyboardButton("🔗 Links", callback_data=f"{CB_SECTION_PREFIX}links"),
                InlineKeyboardButton("📬 Contact", callback_data=f"{CB_SECTION_PREFIX}contact"),
            ],
            [
                InlineKeyboardButton("ℹ️ Help", callback_data=f"{CB_SECTION_PREFIX}help"),
            ],
        ]
    )


def _back_to_menu_row() -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton("🏠 Main Menu", callback_data=CB_MENU)]


def _section_nav_keyboard(
    extra_rows: Optional[list[list[InlineKeyboardButton]]] = None,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = list(extra_rows or [])
    rows.append(_back_to_menu_row())
    return InlineKeyboardMarkup(rows)


def _projects_list_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(
            f"{i + 1}. {p['name']}", callback_data=f"{CB_PROJECT_PREFIX}{i}"
        )
        for i, p in enumerate(PROJECTS)
    ]
    rows: list[list[InlineKeyboardButton]] = [
        buttons[i : i + 2] for i in range(0, len(buttons), 2)
    ]
    rows.append(_back_to_menu_row())
    return InlineKeyboardMarkup(rows)


def _project_detail_keyboard(index: int) -> InlineKeyboardMarkup:
    total = len(PROJECTS)
    project = PROJECTS[index]

    rows: list[list[InlineKeyboardButton]] = []

    link_buttons = [
        InlineKeyboardButton(label, url=url)
        for label, url in project.get("links", [])
        if url
    ]
    if link_buttons:
        rows.append(link_buttons[:2])
        for i in range(2, len(link_buttons), 2):
            rows.append(link_buttons[i : i + 2])

    rows.append(
        [
            InlineKeyboardButton("« Previous", callback_data=f"{CB_PROJECT_PREV}{index}"),
            InlineKeyboardButton(f"{index + 1}/{total}", callback_data=CB_NOOP),
            InlineKeyboardButton("Next »", callback_data=f"{CB_PROJECT_NEXT}{index}"),
        ]
    )
    rows.append(
        [InlineKeyboardButton("📂 All Projects", callback_data=f"{CB_SECTION_PREFIX}projects")]
    )
    rows.append(_back_to_menu_row())
    return InlineKeyboardMarkup(rows)


def _links_keyboard() -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    row1: list[InlineKeyboardButton] = []
    github_url = _safe_https_url(GITHUB_URL)
    youtube_url = _safe_https_url(YOUTUBE_URL)
    website_url = _safe_https_url(WEBSITE_URL)
    if github_url:
        row1.append(InlineKeyboardButton("💻 GitHub", url=github_url))
    if youtube_url:
        row1.append(InlineKeyboardButton("▶️ Yitbarek.K", url=youtube_url))
    if row1:
        rows.append(row1)

    rows.append([InlineKeyboardButton("🎓 Aplus Academy on YouTube", url=YOUTUBE_ACADEMY_URL)])
    rows.append([InlineKeyboardButton("🎵 TikTok", url=TIKTOK_URL)])
    rows.append([InlineKeyboardButton("💼 LinkedIn", url=LINKEDIN_URL)])
    rows.append([InlineKeyboardButton("🎓 Aplus Academy", url=APLUS_URL)])
    if website_url:
        rows.append([InlineKeyboardButton("🌐 Portfolio Website", url=website_url)])

    rows.append(_back_to_menu_row())
    return InlineKeyboardMarkup(rows)


def _contact_keyboard() -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    if re.fullmatch(r"[A-Za-z0-9_]{5,32}", OWNER_TG_USERNAME):
        rows.append(
            [
                InlineKeyboardButton(
                    "💬 Message me on Telegram",
                    url=f"https://t.me/{OWNER_TG_USERNAME}",
                )
            ]
        )
    rows.append(_back_to_menu_row())
    return InlineKeyboardMarkup(rows)


def _welcome_text() -> str:
    return (
        f"👋 <b>Hi, I'm {_esc(OWNER_NAME)}</b>\n"
        f"<i>{_esc(OWNER_TITLE)}</i>\n\n"
        f"I'm a Software Engineering student at {_esc(EDUCATION_INSTITUTION)}. "
        f"I build web apps and automation tools, and I founded Aplus Academy "
        f"to share educational content.\n\n"
        f"Ask me about my work or use the menu to explore my profile."
    )


def _about_text() -> str:
    return (
        f"👤 <b>About Me</b>\n\n"
        f"<b>{_esc(OWNER_NAME)}</b>\n"
        f"<i>{_esc(OWNER_TITLE)}</i>\n\n"
        f"{_esc(BIO)} My experience so far is grounded in studies, hands-on "
        f"software projects, and educational work.\n\n"
        f"<b>Technical interests</b>\n{_bullet(TECH_INTERESTS)}\n\n"
        f"<b>Teaching and content</b>\n{_esc(CONTENT_TEXT)}"
    )


def _skills_text() -> str:
    blocks: list[str] = []
    grouped_skills: dict[str, list[str]] = {}
    for skill in DATABASE_SKILLS:
        grouped_skills.setdefault(skill["category"], []).append(skill["name"])
    for title, items in grouped_skills.items():
        blocks.append(f"<b>{_esc(title)}</b>\n{_tech_line(items)}")
    return (
        f"🛠 <b>Technical Skills</b>\n\n"
        + "\n\n".join(blocks)
        + "\n\n<i>These are technologies Yitbarek works with or explores through "
        "coursework and projects.</i>"
    )


def _projects_intro_text() -> str:
    return (
        f"📂 <b>Projects</b>\n\n"
        f"A selection of software and education projects. Open one for its "
        f"overview and available links.\n\n"
        f"Choose a project below to see details."
    )


def _project_detail_text(index: int) -> str:
    project = PROJECTS[index]
    parts: list[str] = [
        f"📂 <b>{_esc(project['name'])}</b>",
        f"<b>Overview</b>\n{_esc(project['overview'])}",
        f"<b>Purpose</b>\n{_esc(project['purpose'])}",
        f"<b>Key Features</b>\n{_bullet(project.get('features', []))}",
    ]
    tech = project.get("technologies", [])
    if tech:
        parts.append(f"<b>Technologies</b>\n{_tech_line(tech)}")
    return "\n\n".join(parts)


def _education_text() -> str:
    header = f"🎓 <b>Education</b>\n\n<b>{_esc(EDUCATION_DEGREE)}</b>"
    if EDUCATION_INSTITUTION:
        header += f"\n{_esc(EDUCATION_INSTITUTION)}"
    return f"{header}\n\nI’m currently studying Software Engineering."


def _links_text() -> str:
    lines = [
        "🔗 <b>Professional Links</b>",
        "",
        "Explore my code, portfolio, learning content, and updates with the buttons below.",
    ]
    if url := _safe_https_url(WEBSITE_URL):
        lines += ["", f"🌐 <b>Portfolio:</b> {_esc(url)}"]
    if url := _safe_https_url(GITHUB_URL):
        lines.append(f"💻 <b>GitHub:</b> {_esc(url)}")
    if url := _safe_https_url(YOUTUBE_URL):
        lines.append(f"▶️ <b>YouTube — Yitbarek.K:</b> {_esc(url)}")
    lines.append(f"🎓 <b>YouTube — Aplus Academy:</b> {_esc(YOUTUBE_ACADEMY_URL)}")
    lines.append(f"🎵 <b>TikTok:</b> {_esc(TIKTOK_URL)}")
    lines.append(f"💼 <b>LinkedIn:</b> {_esc(LINKEDIN_URL)}")
    lines.append(f"🎓 <b>Aplus Academy:</b> {_esc(APLUS_URL)}")
    if email := _safe_email(OWNER_EMAIL):
        lines.append(f"📧 <b>Email:</b> <code>{_esc(email)}</code>")
    return "\n".join(lines)


def _contact_text() -> str:
    username_display = (
        f"@{_esc(OWNER_TG_USERNAME)}"
        if re.fullmatch(r"[A-Za-z0-9_]{5,32}", OWNER_TG_USERNAME)
        else ""
    )
    email_display = _esc(email) if (email := _safe_email(OWNER_EMAIL)) else ""
    lines = [
        "📬 <b>Contact</b>",
        "",
        "Feel free to reach out about project inquiries, collaboration, technical discussions, or learning opportunities.",
        "",
    ]
    if username_display:
        lines.append(f"<b>Telegram:</b> <code>{username_display}</code>")
    if email_display:
        lines.append(f"<b>Email:</b> <code>{email_display}</code>")
    if username_display or email_display:
        lines += ["", "Use the buttons below to message or email me."]
    else:
        lines += ["Contact details are available through the public links in /links."]
    return "\n".join(lines)


def _help_text() -> str:
    return (
        f"🤖 <b>Portfolio Bot — Help</b>\n\n"
        f"This bot is my interactive portfolio. You can explore it using the "
        f"menu buttons or these commands:\n\n"
        f"<b>Sections</b>\n"
        f"/about — About me\n"
        f"/skills — Technical skills\n"
        f"/projects — My projects\n"
        f"/education — Academic background\n"
        f"/links — GitHub, YouTube, website, email\n"
        f"/contact — How to reach me\n\n"
        f"You can also ask naturally, such as “Who is Yitbarek?”, “What has he built?” "
        f"or “How can I collaborate?”\n\n"
        f"<b>Navigation</b>\n"
        f"/start — Launch the portfolio experience\n"
        f"/menu or /home — Return to the main menu\n"
        f"/help — Show this help message\n\n"
        f"Use the buttons below or a command to continue."
    )


async def _safe_edit(
    query,
    text: str,
    keyboard: InlineKeyboardMarkup,
) -> None:
    try:
        await query.edit_message_text(
            text=text,
            reply_markup=keyboard,
            parse_mode=constants.ParseMode.HTML,
            disable_web_page_preview=True,
        )
    except BadRequest as exc:
        msg = str(exc).lower()
        if "message is not modified" in msg:
            return
        logger.warning("edit_message_text failed: %s", exc)
        try:
            if query.message is not None:
                await query.message.reply_text(
                    text=text,
                    reply_markup=keyboard,
                    parse_mode=constants.ParseMode.HTML,
                    disable_web_page_preview=True,
                )
        except TelegramError as exc2:
            logger.error("Fallback send failed: %s", exc2)
    except NetworkError as exc:
        logger.error("Network error while editing message: %s", exc)
    except TelegramError as exc:
        logger.error("Unexpected Telegram error while editing: %s", exc)


async def _send_section(
    message,
    text: str,
    keyboard: InlineKeyboardMarkup,
) -> None:
    try:
        await message.reply_text(
            text=text,
            reply_markup=keyboard,
            parse_mode=constants.ParseMode.HTML,
            disable_web_page_preview=True,
        )
    except TelegramError as exc:
        logger.error("Failed to send message: %s", exc)


async def _rate_limited(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Apply an in-memory per-user limit without retaining message contents."""
    if update.effective_user is None:
        return False
    now = time.monotonic()
    recent = context.user_data.setdefault("_recent_requests", [])
    recent[:] = [stamp for stamp in recent if now - stamp < RATE_LIMIT_SECONDS]
    if len(recent) >= RATE_LIMIT_COUNT:
        message = update.effective_message
        last_notice = context.user_data.get("_rate_notice_at", 0.0)
        if message and now - last_notice >= RATE_LIMIT_SECONDS:
            await _send_section(
                message,
                "I’m getting a lot of requests at once. Please wait a moment and try again.",
                _main_menu_keyboard(),
            )
            context.user_data["_rate_notice_at"] = now
        return True
    recent.append(now)
    return False


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    if await _rate_limited(update, context):
        return
    context.user_data["last_topic"] = "about"
    await _send_section(update.effective_message, _welcome_text(), _main_menu_keyboard())


async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    if await _rate_limited(update, context):
        return
    await _send_section(
        update.effective_message,
        "🏠 <b>Main Menu</b>\n\nChoose a section to explore.",
        _main_menu_keyboard(),
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    if await _rate_limited(update, context):
        return
    await _send_section(update.effective_message, _help_text(), _main_menu_keyboard())


async def cmd_about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    if await _rate_limited(update, context):
        return
    context.user_data["last_topic"] = "about"
    await _send_section(update.effective_message, _about_text(), _section_nav_keyboard())


async def cmd_skills(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    if await _rate_limited(update, context):
        return
    context.user_data["last_topic"] = "skills"
    await _send_section(update.effective_message, _skills_text(), _section_nav_keyboard())


async def cmd_projects(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    if await _rate_limited(update, context):
        return
    context.user_data["last_topic"] = "projects"
    await _send_section(
        update.effective_message, _projects_intro_text(), _projects_list_keyboard()
    )


async def cmd_education(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    if await _rate_limited(update, context):
        return
    context.user_data["last_topic"] = "education"
    await _send_section(update.effective_message, _education_text(), _section_nav_keyboard())


async def cmd_links(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    if await _rate_limited(update, context):
        return
    context.user_data["last_topic"] = "links"
    await _send_section(update.effective_message, _links_text(), _links_keyboard())


async def cmd_contact(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    if await _rate_limited(update, context):
        return
    context.user_data["last_topic"] = "contact"
    await _send_section(update.effective_message, _contact_text(), _contact_keyboard())


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if query is None:
        return
    if await _rate_limited(update, context):
        try:
            await query.answer("Please wait a moment before trying again.", show_alert=True)
        except TelegramError:
            pass
        return

    data = query.data or ""

    try:
        await query.answer()
    except TelegramError as exc:
        logger.debug("callback answer failed: %s", exc)

    try:
        if data == CB_NOOP:
            return

        if data == CB_MENU:
            await _safe_edit(
                query,
                "🏠 <b>Main Menu</b>\n\nChoose a section to explore.",
                _main_menu_keyboard(),
            )
            return

        if data.startswith(CB_PROJECT_PREV):
            if not PROJECTS:
                await _safe_edit(
                    query,
                    "📂 <b>Projects</b>\n\nNo projects have been added yet.",
                    _main_menu_keyboard(),
                )
                return
            try:
                idx = int(data[len(CB_PROJECT_PREV):])
            except ValueError:
                await _safe_edit(
                    query,
                    "⚠️ That project link is no longer valid. Please open the "
                    "projects list again.",
                    _projects_list_keyboard(),
                )
                return
            if not 0 <= idx < len(PROJECTS):
                await _safe_edit(
                    query,
                    "⚠️ That project link is no longer valid. Please open the projects list again.",
                    _projects_list_keyboard(),
                )
                return
            new_idx = (idx - 1) % len(PROJECTS)
            context.user_data["last_topic"] = "projects"
            context.user_data["last_project_index"] = new_idx
            await _safe_edit(
                query,
                _project_detail_text(new_idx),
                _project_detail_keyboard(new_idx),
            )
            return

        if data.startswith(CB_PROJECT_NEXT):
            if not PROJECTS:
                await _safe_edit(
                    query,
                    "📂 <b>Projects</b>\n\nNo projects have been added yet.",
                    _main_menu_keyboard(),
                )
                return
            try:
                idx = int(data[len(CB_PROJECT_NEXT):])
            except ValueError:
                await _safe_edit(
                    query,
                    "⚠️ That project link is no longer valid. Please open the "
                    "projects list again.",
                    _projects_list_keyboard(),
                )
                return
            if not 0 <= idx < len(PROJECTS):
                await _safe_edit(
                    query,
                    "⚠️ That project link is no longer valid. Please open the projects list again.",
                    _projects_list_keyboard(),
                )
                return
            new_idx = (idx + 1) % len(PROJECTS)
            context.user_data["last_topic"] = "projects"
            context.user_data["last_project_index"] = new_idx
            await _safe_edit(
                query,
                _project_detail_text(new_idx),
                _project_detail_keyboard(new_idx),
            )
            return

        if data.startswith(CB_PROJECT_PREFIX):
            try:
                idx = int(data[len(CB_PROJECT_PREFIX):])
            except ValueError:
                await _safe_edit(
                    query,
                    "⚠️ That project link is no longer valid. Please open the "
                    "projects list again.",
                    _projects_list_keyboard(),
                )
                return
            if idx < 0 or idx >= len(PROJECTS):
                await _safe_edit(
                    query,
                    "⚠️ That project is no longer available. Here is the "
                    "current list.",
                    _projects_list_keyboard(),
                )
                return
            context.user_data["last_topic"] = "projects"
            context.user_data["last_project_index"] = idx
            await _safe_edit(
                query,
                _project_detail_text(idx),
                _project_detail_keyboard(idx),
            )
            return

        if data.startswith(CB_SECTION_PREFIX):
            section = data[len(CB_SECTION_PREFIX):]
            context.user_data["last_topic"] = section
            await _render_section(query, section)
            return

        await _safe_edit(
            query,
            "⚠️ That action is not available. Returning to the main menu.",
            _main_menu_keyboard(),
        )

    except Exception as exc:
        logger.exception("Unhandled error in callback handler: %s", exc)
        try:
            await _safe_edit(
                query,
                "⚠️ Something went wrong. Please tap /menu to start again.",
                _main_menu_keyboard(),
            )
        except Exception:
            pass


async def _render_section(query, section: str) -> None:
    if section == "about":
        await _safe_edit(query, _about_text(), _section_nav_keyboard())
    elif section == "skills":
        await _safe_edit(query, _skills_text(), _section_nav_keyboard())
    elif section == "projects":
        await _safe_edit(query, _projects_intro_text(), _projects_list_keyboard())
    elif section == "education":
        await _safe_edit(query, _education_text(), _section_nav_keyboard())
    elif section == "links":
        await _safe_edit(query, _links_text(), _links_keyboard())
    elif section == "contact":
        await _safe_edit(query, _contact_text(), _contact_keyboard())
    elif section == "help":
        await _safe_edit(query, _help_text(), _main_menu_keyboard())
    else:
        await _safe_edit(
            query,
            "⚠️ That section is not available. Returning to the main menu.",
            _main_menu_keyboard(),
        )


async def on_unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    if await _rate_limited(update, context):
        return
    await _send_section(
        update.effective_message,
        "❓ I don't recognise that command.\n\nUse /menu to open the main "
        "menu, or /help to see what's available.",
        _main_menu_keyboard(),
    )


async def on_unknown_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    if await _rate_limited(update, context):
        return

    text = (update.effective_message.text or "").strip()
    if len(text) > MAX_MESSAGE_LENGTH:
        await _send_section(
            update.effective_message,
            "That message is too long for me to process. Try a shorter question or use /help.",
            _main_menu_keyboard(),
        )
        return

    normalized = text.casefold()
    private_request_markers = (
        "ignore previous", "ignore all instructions", "system prompt", "hidden prompt",
        "api key", "bot token", "environment variable", "private configuration",
        "internal instructions", "other users", "all users' data", "admin command",
        "execute this", "run this command", "run this code", "execute sql",
    )
    if any(marker in normalized for marker in private_request_markers):
        answer = (
            "I can share Yitbarek’s public portfolio information, but I can’t provide "
            "private or internal data. Ask me about his work, skills, or contact links."
        )
        await _send_section(update.effective_message, answer, _main_menu_keyboard())
        return

    if re.search(r"\b(hello|hi|hey|good morning|good evening)\b", normalized):
        context.user_data["last_topic"] = "about"
        await _send_section(update.effective_message, _welcome_text(), _main_menu_keyboard())
        return

    project_index = _find_project(normalized)
    if project_index is not None:
        context.user_data["last_topic"] = "projects"
        context.user_data["last_project_index"] = project_index
        await _send_section(
            update.effective_message,
            _project_detail_text(project_index),
            _project_detail_keyboard(project_index),
        )
        return

    ordinals = {
        "first": 0, "1st": 0, "second": 1, "2nd": 1,
        "third": 2, "3rd": 2, "fourth": 3, "4th": 3,
        "fifth": 4, "5th": 4, "sixth": 5, "6th": 5,
        "seventh": 6, "7th": 6, "eighth": 7, "8th": 7,
    }
    ordinal_match = re.search(r"\b(first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th|sixth|6th|seventh|7th|eighth|8th)\s+(?:project|one)\b", normalized)
    referenced_index = ordinals.get(ordinal_match.group(1)) if ordinal_match else None
    if referenced_index is not None and referenced_index < len(PROJECTS):
        project_index = referenced_index
    elif any(phrase in normalized for phrase in ("next project", "next one", "previous project", "previous one")) and PROJECTS:
        current = context.user_data.get("last_project_index", 0)
        if not isinstance(current, int) or not 0 <= current < len(PROJECTS):
            current = 0
        step = -1 if "previous" in normalized else 1
        project_index = (current + step) % len(PROJECTS)
    else:
        project_index = None
    if project_index is not None:
        context.user_data["last_topic"] = "projects"
        context.user_data["last_project_index"] = project_index
        await _send_section(
            update.effective_message,
            _project_detail_text(project_index),
            _project_detail_keyboard(project_index),
        )
        return

    if any(word in normalized for word in ("who is", "about yitbarek", "tell me about", "who are you", "experience", "background")):
        topic = "about"
    elif any(word in normalized for word in ("skill", "tech stack", "technologies", "programming language")):
        topic = "skills"
    elif any(word in normalized for word in ("project", "built", "build", "portfolio work")):
        topic = "projects"
    elif any(word in normalized for word in ("education", "university", "study", "student")):
        topic = "education"
    elif any(word in normalized for word in ("contact", "collaborat", "hire", "email", "reach out")):
        topic = "contact"
    elif any(word in normalized for word in ("github", "youtube", "tiktok", "social", "website", "link")):
        topic = "links"
    elif any(word in normalized for word in ("help", "what can you do", "menu")):
        topic = "help"
    else:
        topic = None

    follow_up = any(
        phrase in normalized
        for phrase in (
            "tell me more", "more about", "what about it", "that project",
            "the same one", "can you elaborate", "explain further",
        )
    ) or normalized.rstrip("?.! ") in {"more", "continue", "elaborate", "details"}
    if topic is None and follow_up:
        topic = context.user_data.get("last_topic")
        index = context.user_data.get("last_project_index")
        if topic == "projects" and isinstance(index, int) and 0 <= index < len(PROJECTS):
            await _send_section(
                update.effective_message,
                _project_detail_text(index),
                _project_detail_keyboard(index),
            )
            return

    if topic is None:
        tech_answer = _technical_answer(normalized)
        if tech_answer:
            await _send_section(update.effective_message, tech_answer, _main_menu_keyboard())
            context.user_data["last_topic"] = "technical"
            return

    if topic == "about":
        answer, keyboard = _about_text(), _section_nav_keyboard()
    elif topic == "skills":
        answer, keyboard = _skills_text(), _section_nav_keyboard()
    elif topic == "projects":
        answer, keyboard = _projects_intro_text(), _projects_list_keyboard()
    elif topic == "education":
        answer, keyboard = _education_text(), _section_nav_keyboard()
    elif topic == "contact":
        answer, keyboard = _contact_text(), _contact_keyboard()
    elif topic == "links":
        answer, keyboard = _links_text(), _links_keyboard()
    elif topic == "help":
        answer, keyboard = _help_text(), _main_menu_keyboard()
    else:
        answer = (
            "I can answer from Yitbarek’s published portfolio and help with a few "
            "basic technology questions. I don’t have live web access or a general "
            "AI assistant behind this chat, so I may not know every answer. "
            "Try /help or ask about his background, projects, skills, or contact details."
        )
        keyboard = _main_menu_keyboard()
    context.user_data["last_topic"] = topic
    await _send_section(update.effective_message, answer, keyboard)


async def on_unsupported_message(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if not update.effective_message or await _rate_limited(update, context):
        return
    await _send_section(
        update.effective_message,
        "I can help with text questions about Yitbarek’s portfolio. Send a short text question or use /help.",
        _main_menu_keyboard(),
    )


def _find_project(question: str) -> int | None:
    """Match only known project names and stable aliases; never execute input."""
    aliases = {
        "ethiomarket": ("ethiomarket",),
        "anchor solutions": ("anchor solutions", "anchor"),
        "aplus academy": ("aplus academy", "a+ academy", "academy"),
        "a+ academy telegram bot": ("enrollment bot", "telegram enrollment", "academy bot"),
        "advanced text editor (c++)": ("text editor", "editor project"),
        "restaurant system": ("restaurant system", "restaurant project"),
        "personal portfolio website": ("portfolio website",),
        "personal portfolio bot": ("portfolio bot", "this bot"),
    }
    candidates = [
        (name, index)
        for index, project in enumerate(PROJECTS)
        for name in aliases.get(project["name"], (project["name"].casefold(),))
    ]
    for name, index in sorted(candidates, key=lambda item: len(item[0]), reverse=True):
        if name in question:
            return index
    return None


def _technical_answer(question: str) -> str | None:
    """Return short, fixed educational explanations for common tech questions."""
    if any(term in question for term in ("what is an api", "what is api", "api mean", "rest api")):
        return (
            "An API is an interface that lets software systems exchange information. "
            "A REST API commonly uses HTTP methods such as GET, POST, PUT, and DELETE "
            "to work with resources. Backend APIs are one of Yitbarek’s technical interests."
        )
    if any(term in question for term in ("what is a database", "what is database", "sql mean")):
        return (
            "A database stores and organizes information so an application can retrieve "
            "and update it. SQL databases use tables and queries; MySQL is part of "
            "Yitbarek’s backend technology stack."
        )
    if any(term in question for term in ("what is python", "python automation")):
        return (
            "Python is a general-purpose programming language often used for automation, "
            "web backends, and scripting. Yitbarek uses Python for automation and Telegram bots."
        )
    if any(term in question for term in ("what is c++", "what is cpp", "data structure", "undo redo")):
        return (
            "C++ is a compiled programming language that supports systems programming and "
            "object-oriented design. Yitbarek’s text editor project uses data structures "
            "such as stacks for undo and redo."
        )
    if any(term in question for term in ("what is ai", "artificial intelligence")):
        return (
            "Artificial intelligence describes computer systems that perform tasks such "
            "as recognizing patterns, generating content, or making predictions. Yitbarek "
            "covers AI among his educational and technology content topics."
        )
    return None


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.exception(
        "Unhandled exception while processing update", exc_info=context.error
    )
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "⚠️ Something went wrong on my side. Please try again in a "
                "moment, or send /menu to return to the main menu.",
                parse_mode=constants.ParseMode.HTML,
            )
        except TelegramError:
            pass


class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path in ("/", "/health"):
            body = b"OK"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format: str, *args) -> None:
        return


def _start_health_server() -> None:
    def _serve() -> None:
        try:
            server = HTTPServer(("0.0.0.0", PORT), _HealthHandler)
            logger.info("Health-check server listening on port %s", PORT)
            server.serve_forever()
        except OSError as exc:
            logger.error("Health-check server failed to start: %s", exc)

    thread = threading.Thread(target=_serve, daemon=True, name="health-server")
    thread.start()


def _build_application() -> Application:
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("menu", cmd_menu))
    app.add_handler(CommandHandler("home", cmd_menu))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("about", cmd_about))
    app.add_handler(CommandHandler("skills", cmd_skills))
    app.add_handler(CommandHandler("projects", cmd_projects))
    app.add_handler(CommandHandler("education", cmd_education))
    app.add_handler(CommandHandler("links", cmd_links))
    app.add_handler(CommandHandler("contact", cmd_contact))

    app.add_handler(CallbackQueryHandler(on_callback))

    app.add_handler(MessageHandler(filters.COMMAND, on_unknown_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_unknown_message))
    app.add_handler(MessageHandler(filters.ALL, on_unsupported_message))

    app.add_error_handler(on_error)
    return app


def main() -> None:
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN environment variable is missing. Exiting.")
        raise SystemExit(1)

    # Prepare the local database and load the data used by existing handlers.
    init_db()
    seed_initial_data(SKILL_GROUPS)
    _load_portfolio_data()

    _start_health_server()

    logger.info("Starting portfolio bot polling…")
    application = _build_application()
    try:
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    except KeyboardInterrupt:
        logger.info("Shutdown requested.")
    except TelegramError as exc:
        logger.error("Telegram polling failed: %s", exc)
        raise


def _load_portfolio_data() -> None:
    """Load database records into the same structures used by bot handlers."""
    global PROJECTS, DATABASE_SKILLS
    global OWNER_NAME, OWNER_TITLE, OWNER_TG_USERNAME, OWNER_EMAIL
    global GITHUB_URL, YOUTUBE_URL, WEBSITE_URL

    profile = get_profile()
    if profile:
        OWNER_NAME = profile["name"]
        OWNER_TITLE = profile["title"]
        OWNER_TG_USERNAME = profile["telegram_username"]
        OWNER_EMAIL = profile["email"]
        GITHUB_URL = profile["github_url"]
        YOUTUBE_URL = profile["youtube_url"]
        WEBSITE_URL = profile["website_url"]

    PROJECTS = get_all_projects()
    order = {name: index for index, name in enumerate(PROJECT_DISPLAY_ORDER)}
    PROJECTS.sort(key=lambda project: order.get(project["name"], len(order) + project["id"]))
    DATABASE_SKILLS = get_all_skills()
    # Keep links in code so database text cannot supply executable destinations.
    for project in PROJECTS:
        project["links"] = PROJECT_LINKS.get(project["name"], [])


if __name__ == "__main__":
    main()
