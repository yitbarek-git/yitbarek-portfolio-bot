from __future__ import annotations

import html
import logging
import os
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
    constants,
)
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from .database import (
    PROJECT_ROOT,
    get_all_projects,
    get_all_skills,
    get_profile,
    init_db,
    seed_initial_data,
)


load_dotenv()
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "").strip()
PORT: int = int(os.environ.get("PORT", "8080"))

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("portfolio_bot")


OWNER_NAME: str = "Yitbarek"
OWNER_TITLE: str = "Software Engineering Student & Developer"
OWNER_TG_USERNAME: str = "Yitbarek_2"
OWNER_EMAIL: str = "yitbarekcontact@gmail.com"
GITHUB_URL: str = "https://github.com/yitbarek-git"
YOUTUBE_URL: str = "https://www.youtube.com/@yitbarekk"
WEBSITE_URL: str = "https://yitbarekk.vercel.app/"

SKILL_GROUPS: list[tuple[str, list[str]]] = [
    ("Programming Languages", ["Python", "Java", "C++", "JavaScript", "TypeScript"]),
    ("Frontend", ["React"]),
    ("Backend", ["Node.js"]),
    ("Databases", ["MySQL"]),
]
PROFILE_IMAGE_PATH: str = ""

EDUCATION_DEGREE: str = "Software Engineering"
EDUCATION_INSTITUTION: str = ""
EDUCATION_FOCUS: list[str] = [
    "Data structures and algorithms",
    "Object-oriented programming",
    "Database systems",
    "Web development",
    "Software engineering principles",
]

# Loaded from SQLite during startup. Keeping a list preserves the existing
# index-based project callback navigation and previous/next buttons.
PROJECTS: list[dict] = []


def _load_projects_from_db() -> list[dict]:
    projects = []
    for row in get_all_projects():
        projects.append(
            {
                "id": row["id"],
                "name": row["name"],
                "overview": row["overview"],
                "purpose": row["purpose"],
                "features": row["features"],
                "tech": row["technologies"],
                "image_path": row["image_path"],
                # Project links are not part of the requested SQL schema. Keep
                # the existing website button attached to its website project.
                "links": [("\U0001F310 Live Site", WEBSITE_URL)]
                if row["name"] == "Personal Portfolio Website"
                else [],
            }
        )
    return projects


def _load_profile_from_db() -> bool:
    """Refresh the profile values used by the existing message and link text."""
    global OWNER_NAME, OWNER_TITLE, OWNER_TG_USERNAME, OWNER_EMAIL
    global GITHUB_URL, YOUTUBE_URL, WEBSITE_URL, PROFILE_IMAGE_PATH

    profile = get_profile()
    if profile is None:
        logger.warning("No profile row exists in the database")
        return False

    OWNER_NAME = profile["name"]
    OWNER_TITLE = profile["title"]
    OWNER_TG_USERNAME = profile["telegram_username"]
    OWNER_EMAIL = profile["email"]
    GITHUB_URL = profile["github_url"]
    YOUTUBE_URL = profile["youtube_url"]
    WEBSITE_URL = profile["website_url"]
    PROFILE_IMAGE_PATH = profile["image_path"]
    return True


def _load_skills_from_db() -> None:
    """Group SQL skill rows into the shape already used by the skills message."""
    global SKILL_GROUPS
    groups: dict[str, list[str]] = {}
    for skill in get_all_skills():
        groups.setdefault(skill["category"], []).append(skill["name"])
    SKILL_GROUPS = list(groups.items())


def _refresh_projects_from_db() -> bool:
    """Reload project data so removed or edited rows are reflected in buttons."""
    global PROJECTS
    PROJECTS = _load_projects_from_db()
    return bool(PROJECTS)


def _resolve_image_path(image_path: str | None) -> Path | None:
    """Resolve a stored relative path and ensure it points inside this project."""
    if not image_path:
        return None
    try:
        image_file = (PROJECT_ROOT / image_path).resolve()
        image_file.relative_to(PROJECT_ROOT.resolve())
    except (OSError, ValueError, TypeError):
        logger.warning("Ignoring invalid portfolio image path")
        return None
    if not image_file.is_file():
        logger.info("Portfolio image is missing: %s", image_file.name)
        return None
    return image_file


CB_MENU: str = "menu"
CB_NOOP: str = "noop"  # Keep older project position buttons harmless after upgrade.
CB_SECTION_PREFIX: str = "sec:"
CB_PROJECT_PREFIX: str = "proj:"
CB_PROJECT_PREV: str = "proj:prev:"
CB_PROJECT_NEXT: str = "proj:next:"
CB_PROJECT_POSITION: str = "proj:position:"


def _esc(text: str) -> str:
    return html.escape(str(text), quote=False)


def _esc_limited(text: str, max_length: int) -> str:
    """HTML-escape text without splitting an entity or exceeding max_length."""
    result: list[str] = []
    used = 0
    for character in str(text):
        escaped = html.escape(character, quote=False)
        if used + len(escaped) > max_length:
            if used < max_length:
                result.append("…")
            break
        result.append(escaped)
        used += len(escaped)
    return "".join(result)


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
            f"{i + 1}. {p['name']}", callback_data=f"{CB_PROJECT_PREFIX}{p['id']}"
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
    project_id = project["id"]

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
            InlineKeyboardButton("« Previous", callback_data=f"{CB_PROJECT_PREV}{project_id}"),
            InlineKeyboardButton(
                f"{index + 1}/{total}",
                callback_data=f"{CB_PROJECT_POSITION}{project_id}",
            ),
            InlineKeyboardButton("Next »", callback_data=f"{CB_PROJECT_NEXT}{project_id}"),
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
    if GITHUB_URL:
        row1.append(InlineKeyboardButton("💻 GitHub", url=GITHUB_URL))
    if YOUTUBE_URL:
        row1.append(InlineKeyboardButton("▶️ YouTube", url=YOUTUBE_URL))
    if row1:
        rows.append(row1)

    if WEBSITE_URL:
        rows.append([InlineKeyboardButton("🌐 Portfolio Website", url=WEBSITE_URL)])

    rows.append(_back_to_menu_row())
    return InlineKeyboardMarkup(rows)


def _contact_keyboard() -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    if OWNER_TG_USERNAME:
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
        f"I build web apps, APIs, and tools — and this bot is my interactive "
        f"portfolio.\n\n"
        f"Use the menu below to explore my background, technical skills, "
        f"projects, education, and how to reach me."
    )


def _about_text() -> str:
    return (
        f"👤 <b>About Me</b>\n\n"
        f"<b>{_esc(OWNER_NAME)}</b>\n"
        f"<i>{_esc(OWNER_TITLE)}</i>\n\n"
        f"I'm a Software Engineering student with a strong interest in "
        f"full-stack development, databases, and building tools that solve "
        f"practical problems.\n\n"
        f"<b>Areas of interest</b>\n"
        f"• Full-stack web development\n"
        f"• Backend APIs and database design\n"
        f"• Writing clean, maintainable code\n"
        f"• Continuous learning through real projects\n\n"
        f"<b>What I build</b>\n"
        f"Web applications, REST APIs, and small automation tools — always with "
        f"an emphasis on clarity, structure, and usability.\n\n"
        f"<b>Where I'm heading</b>\n"
        f"Growing into a professional software engineer by shipping real "
        f"projects and collaborating with other developers."
    )


def _skills_text() -> str:
    if not SKILL_GROUPS:
        return "🛠 <b>Technical Skills</b>\n\nNo skills have been added yet."
    blocks: list[str] = []
    for title, items in SKILL_GROUPS:
        blocks.append(f"<b>{_esc(title)}</b>\n{_tech_line(items)}")
    return (
        f"🛠 <b>Technical Skills</b>\n\n"
        + "\n\n".join(blocks)
        + "\n\n<i>Consistently expanding this stack through coursework and "
        "personal projects.</i>"
    )


def _projects_intro_text() -> str:
    if not PROJECTS:
        return "📂 <b>Projects</b>\n\nNo projects have been added yet."
    return (
        f"📂 <b>Projects</b>\n\n"
        f"A selection of projects I've built while learning and developing as "
        f"a software engineer.\n\n"
        f"Choose a project below to see details."
    )


def _project_detail_text(project: dict) -> str:
    parts: list[str] = [
        f"📂 <b>{_esc(project['name'])}</b>",
        f"<b>Overview</b>\n{_esc(project['overview'])}",
        f"<b>Purpose</b>\n{_esc(project['purpose'])}",
        f"<b>Key Features</b>\n{_bullet(project.get('features', []))}",
    ]
    tech = project.get("tech", [])
    if tech:
        parts.append(f"<b>Technologies</b>\n{_tech_line(tech)}")
    return "\n\n".join(parts)


def _short_project_caption(project: dict) -> str:
    """Build a title and overview caption that always fits Telegram's limit."""
    name_budget = 240
    title = _esc_limited(project["name"], name_budget)
    wrapper_length = len("📂 <b></b>\n\n<i></i>")
    overview_budget = max(0, 1024 - wrapper_length - len(title))
    overview = _esc_limited(project["overview"], overview_budget)
    return f"📂 <b>{title}</b>\n\n<i>{overview}</i>"


def _education_text() -> str:
    header = f"🎓 <b>Education</b>\n\n<b>{_esc(EDUCATION_DEGREE)}</b>"
    if EDUCATION_INSTITUTION:
        header += f"\n{_esc(EDUCATION_INSTITUTION)}"
    return (
        f"{header}\n\n"
        f"<b>Relevant areas of study</b>\n"
        f"{_bullet(EDUCATION_FOCUS)}"
    )


def _links_text() -> str:
    lines = [
        "🔗 <b>Professional Links</b>",
        "",
        "Find my work and updates online. Use the buttons below to open "
        "each link directly.",
    ]
    if WEBSITE_URL:
        lines += ["", f"🌐 <b>Portfolio:</b> {_esc(WEBSITE_URL)}"]
    if GITHUB_URL:
        lines.append(f"💻 <b>GitHub:</b> {_esc(GITHUB_URL)}")
    if YOUTUBE_URL:
        lines.append(f"▶️ <b>YouTube:</b> {_esc(YOUTUBE_URL)}")
    if OWNER_EMAIL:
        lines.append(f"📧 <b>Email:</b> <code>{_esc(OWNER_EMAIL)}</code>")
    return "\n".join(lines)


def _contact_text() -> str:
    username_display = f"@{_esc(OWNER_TG_USERNAME)}" if OWNER_TG_USERNAME else "—"
    email_display = _esc(OWNER_EMAIL) if OWNER_EMAIL else "—"
    return (
        f"📬 <b>Contact</b>\n\n"
        f"Feel free to reach out about:\n"
        f"• Project inquiries\n"
        f"• Collaboration on development work\n"
        f"• Technical discussions\n"
        f"• Learning opportunities\n\n"
        f"<b>Telegram:</b> <code>{username_display}</code>\n"
        f"<b>Email:</b> <code>{email_display}</code>\n\n"
        f"Tap the Telegram button below to start a conversation. "
        f"To email me, tap the address above to copy it."
    )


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
        f"<b>Navigation</b>\n"
        f"/start — Launch the portfolio experience\n"
        f"/menu or /home — Return to the main menu\n"
        f"/help — Show this help message\n\n"
        f"Use the buttons below or a command to continue."
    )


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
        logger.error("Failed to send a text message: %s", exc)


async def _send_start(message) -> None:
    """Send the profile photo when possible, otherwise send the same text."""
    try:
        _load_profile_from_db()
    except (sqlite3.Error, ValueError):
        logger.exception("Could not refresh profile from SQLite")
    image_file = _resolve_image_path(PROFILE_IMAGE_PATH)
    if image_file is not None:
        try:
            with image_file.open("rb") as photo:
                await message.reply_photo(
                    photo=photo,
                    caption=_welcome_text(),
                    reply_markup=_main_menu_keyboard(),
                    parse_mode=constants.ParseMode.HTML,
                )
            return
        except (OSError, TelegramError, ValueError) as exc:
            logger.warning("Profile photo could not be sent (%s)", type(exc).__name__)
    await _send_section(message, _welcome_text(), _main_menu_keyboard())


async def _send_project(
    message,
    project: dict,
    index: int,
) -> None:
    """Send project details as a new message, attaching its SQL image if present."""
    details = _project_detail_text(project)
    keyboard = _project_detail_keyboard(index)
    image_file = _resolve_image_path(project.get("image_path"))

    if image_file is not None:
        caption = details
        extra_details = False
        if len(caption) > 1024:
            # Telegram photo captions have a 1,024-character limit. Keep the
            # photo caption short and send the full description separately.
            caption = _short_project_caption(project)
            extra_details = True
        try:
            with image_file.open("rb") as photo:
                await message.reply_photo(
                    photo=photo,
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode=constants.ParseMode.HTML,
                )
            if extra_details:
                await _send_section(message, details, _section_nav_keyboard())
            return
        except (OSError, TelegramError, ValueError) as exc:
            logger.warning("Project photo could not be sent (%s)", type(exc).__name__)

    await _send_section(message, details, keyboard)


async def _send_projects_list(message) -> None:
    try:
        _refresh_projects_from_db()
    except (sqlite3.Error, ValueError):
        logger.exception("Could not refresh projects from SQLite")
        await _send_section(
            message,
            "⚠️ I couldn't load the projects right now. Please try again shortly.",
            _main_menu_keyboard(),
        )
        return
    await _send_section(message, _projects_intro_text(), _projects_list_keyboard())


async def _send_callback_text(query, text: str, keyboard: InlineKeyboardMarkup) -> None:
    """Answer a button with a new chat message; never edit the old message."""
    if query.message is not None:
        await _send_section(query.message, text, keyboard)


def _callback_project_id(data: str, prefix: str) -> int | None:
    suffix = data[len(prefix):]
    if not suffix.isascii() or not suffix.isdecimal():
        return None
    project_id = int(suffix)
    return project_id if project_id > 0 else None


async def _send_project_callback(query, data: str, prefix: str) -> None:
    """Resolve a project id against fresh SQL rows before navigating."""
    project_id = _callback_project_id(data, prefix)
    if project_id is None:
        await _send_callback_text(
            query,
            "⚠️ That project button is no longer valid. Open the project list again.",
            _projects_list_keyboard(),
        )
        return
    try:
        _refresh_projects_from_db()
    except (sqlite3.Error, ValueError):
        logger.exception("Could not load a project from SQLite")
        await _send_callback_text(
            query,
            "⚠️ I couldn't load the projects right now. Please try again shortly.",
            _main_menu_keyboard(),
        )
        return

    index = next(
        (i for i, project in enumerate(PROJECTS) if project["id"] == project_id),
        None,
    )
    if index is None:
        await _send_callback_text(
            query,
            "⚠️ That project is no longer available. Here is the current list.",
            _projects_list_keyboard(),
        )
        return
    if prefix == CB_PROJECT_PREV:
        index = (index - 1) % len(PROJECTS)
    elif prefix == CB_PROJECT_NEXT:
        index = (index + 1) % len(PROJECTS)
    elif prefix == CB_PROJECT_POSITION:
        project = PROJECTS[index]
        await _send_callback_text(
            query,
            f"📂 You are viewing <b>{_esc(project['name'])}</b>, "
            f"project {index + 1} of {len(PROJECTS)}.",
            _project_detail_keyboard(index),
        )
        return
    if query.message is not None:
        await _send_project(query.message, PROJECTS[index], index)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await _send_start(update.effective_message)


async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await _send_section(
            update.effective_message,
            "🏠 <b>Main Menu</b>\n\nChoose a section to explore.",
            _main_menu_keyboard(),
        )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await _send_section(update.effective_message, _help_text(), _main_menu_keyboard())


async def cmd_about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await _send_section(update.effective_message, _about_text(), _section_nav_keyboard())


async def cmd_skills(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    try:
        _load_skills_from_db()
    except (sqlite3.Error, ValueError):
        logger.exception("Could not load skills from SQLite")
        await _send_section(
            update.effective_message,
            "⚠️ I couldn't load the skills right now. Please try again shortly.",
            _main_menu_keyboard(),
        )
        return
    await _send_section(update.effective_message, _skills_text(), _section_nav_keyboard())


async def cmd_projects(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await _send_projects_list(update.effective_message)


async def cmd_education(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await _send_section(update.effective_message, _education_text(), _section_nav_keyboard())


async def cmd_links(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await _send_section(update.effective_message, _links_text(), _links_keyboard())


async def cmd_contact(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await _send_section(update.effective_message, _contact_text(), _contact_keyboard())


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if query is None:
        return

    try:
        await query.answer()
    except TelegramError as exc:
        logger.debug("callback answer failed: %s", exc)

    data = query.data or ""
    try:
        if data == CB_MENU:
            await _send_callback_text(
                query,
                "🏠 <b>Main Menu</b>\n\nChoose a section to explore.",
                _main_menu_keyboard(),
            )
        elif data == CB_NOOP:
            await _send_callback_text(
                query,
                "📂 Use the Previous and Next buttons to browse projects.",
                _main_menu_keyboard(),
            )
        elif data.startswith(CB_PROJECT_PREV):
            await _send_project_callback(query, data, CB_PROJECT_PREV)
        elif data.startswith(CB_PROJECT_NEXT):
            await _send_project_callback(query, data, CB_PROJECT_NEXT)
        elif data.startswith(CB_PROJECT_POSITION):
            await _send_project_callback(query, data, CB_PROJECT_POSITION)
        elif data.startswith(CB_PROJECT_PREFIX):
            await _send_project_callback(query, data, CB_PROJECT_PREFIX)
        elif data.startswith(CB_SECTION_PREFIX):
            section = data[len(CB_SECTION_PREFIX):]
            await _render_section(query, section)
        else:
            await _send_callback_text(
                query,
                "⚠️ That action is not available. Returning to the main menu.",
                _main_menu_keyboard(),
            )
    except Exception:
        logger.exception("Unhandled error in callback handler")
        await _send_callback_text(
            query,
            "⚠️ Something went wrong. Please tap /menu to start again.",
            _main_menu_keyboard(),
        )


async def _render_section(query, section: str) -> None:
    message = query.message
    if message is None:
        return
    if section == "projects":
        await _send_projects_list(message)
        return
    if section == "skills":
        try:
            _load_skills_from_db()
        except (sqlite3.Error, ValueError):
            logger.exception("Could not load skills from SQLite")
            await _send_section(
                message,
                "⚠️ I couldn't load the skills right now. Please try again shortly.",
                _main_menu_keyboard(),
            )
            return
        await _send_section(message, _skills_text(), _section_nav_keyboard())
    elif section == "about":
        await _send_section(message, _about_text(), _section_nav_keyboard())
    elif section == "education":
        await _send_section(message, _education_text(), _section_nav_keyboard())
    elif section == "links":
        await _send_section(message, _links_text(), _links_keyboard())
    elif section == "contact":
        await _send_section(message, _contact_text(), _contact_keyboard())
    elif section == "help":
        await _send_section(message, _help_text(), _main_menu_keyboard())
    else:
        await _send_section(
            message,
            "⚠️ That section is not available. Returning to the main menu.",
            _main_menu_keyboard(),
        )


async def on_unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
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
    await _send_section(
        update.effective_message,
        "💡 I work best through buttons and commands.\n\nTap the menu below "
        "or send /help to see everything I can do.",
        _main_menu_keyboard(),
    )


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

    app.add_error_handler(on_error)
    return app


def main() -> None:
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN environment variable is missing. Exiting.")
        raise SystemExit(1)

    # Create tables and add starter rows before handlers use project data.
    try:
        init_db()
        seed_initial_data(SKILL_GROUPS)
        _load_profile_from_db()
        _load_skills_from_db()
        PROJECTS[:] = _load_projects_from_db()
    except (sqlite3.Error, ValueError):
        logger.exception("Portfolio database could not be loaded; starting with fallback content")
        PROJECTS.clear()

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


if __name__ == "__main__":
    main()
