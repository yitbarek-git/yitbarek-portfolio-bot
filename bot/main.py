from __future__ import annotations

import html
import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Optional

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


BOT_TOKEN: str = os.environ.get("BOT_TOKEN", "").strip()
PORT: int = int(os.environ.get("PORT", "8080"))

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("portfolio_bot")


OWNER_NAME: str = "Yitbarek"
OWNER_TITLE: str = "Software Engineering Student & Developer"
OWNER_TG_USERNAME: str = "Yitbarek_2"           # without "@"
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

EDUCATION_DEGREE: str = "Software Engineering"
EDUCATION_INSTITUTION: str = ""  # optional: add your university name if you'd like it shown
EDUCATION_FOCUS: list[str] = [
    "Data structures and algorithms",
    "Object-oriented programming",
    "Database systems",
    "Web development",
    "Software engineering principles",
]

PROJECTS: list[dict] = [
    {
        "name": "Telegram Portfolio Bot",
        "overview": (
            "An interactive Telegram bot that presents my portfolio through a "
            "clean, button-driven interface."
        ),
        "purpose": (
            "To explore bot development with Python and design a user-friendly "
            "conversational experience."
        ),
        "features": [
            "Inline keyboard navigation across portfolio sections",
            "Command shortcuts for every section",
            "Graceful handling of expired or malformed callbacks",
        ],
        "tech": ["Python", "python-telegram-bot"],
        "links": [],
    },
    {
        "name": "Personal Portfolio Website",
        "overview": (
            "My personal portfolio site, presenting who I am, the technologies "
            "I work with, and the projects I've built."
        ),
        "purpose": (
            "To build a shareable, always-available online presence for "
            "recruiters, collaborators, and clients."
        ),
        "features": [
            "Responsive layout for mobile and desktop",
            "Dedicated sections for skills and projects",
            "Deployed and publicly accessible",
        ],
        "tech": [],
        "links": [("🌐 Live Site", WEBSITE_URL)],
    },
    {
        "name": "Task Management REST API",
        "overview": "A backend API for managing personal tasks and to-do lists.",
        "purpose": (
            "To gain hands-on experience with Node.js, REST design, and "
            "relational databases."
        ),
        "features": [
            "CRUD endpoints for task management",
            "MySQL storage layer",
            "Structured JSON responses",
        ],
        "tech": ["Node.js", "MySQL", "JavaScript"],
        "links": [],
    },
]


CB_MENU: str = "menu"
CB_NOOP: str = "noop"
CB_SECTION_PREFIX: str = "sec:"
CB_PROJECT_PREFIX: str = "proj:"
CB_PROJECT_PREV: str = "proj:prev:"
CB_PROJECT_NEXT: str = "proj:next:"


def _esc(text: str) -> str:
    """Escape text for safe use inside Telegram HTML messages."""
    return html.escape(str(text), quote=False)


def _bullet(items: list[str]) -> str:
    return "\n".join(f"• {_esc(item)}" for item in items)


def _tech_line(items: list[str]) -> str:
    return " • ".join(_esc(item) for item in items)


def _main_menu_keyboard() -> InlineKeyboardMarkup:
    row_help = [InlineKeyboardButton("ℹ️ Help", callback_data="sec:help")]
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
            row_help,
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

    # Prev | counter (noop) | Next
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
    if GITHUB_URL:
        row1.append(InlineKeyboardButton("💻 GitHub", url=GITHUB_URL))
    if YOUTUBE_URL:
        row1.append(InlineKeyboardButton("▶️ YouTube", url=YOUTUBE_URL))
    if row1:
        rows.append(row1)

    if WEBSITE_URL:
        rows.append([InlineKeyboardButton("🌐 Portfolio Website", url=WEBSITE_URL)])

    if OWNER_EMAIL:
        rows.append(
            [InlineKeyboardButton("📧 Email", url=f"mailto:{OWNER_EMAIL}")]
        )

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
    if OWNER_EMAIL:
        rows.append(
            [InlineKeyboardButton("📧 Send an Email", url=f"mailto:{OWNER_EMAIL}")]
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
    return (
        f"📂 <b>Projects</b>\n\n"
        f"A selection of projects I've built while learning and developing as "
        f"a software engineer.\n\n"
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
    tech = project.get("tech", [])
    if tech:
        parts.append(f"<b>Technologies</b>\n{_tech_line(tech)}")
    return "\n\n".join(parts)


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
        lines.append(f"📧 <b>Email:</b> {_esc(OWNER_EMAIL)}")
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
        f"Tap either button below to start a conversation."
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




async def _safe_edit(
    query,
    text: str,
    keyboard: InlineKeyboardMarkup,
) -> None:
    """Edit the current message; fall back to sending a new one if needed."""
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



async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    await _send_section(update.effective_message, _welcome_text(), _main_menu_keyboard())


async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    await _send_section(
        update.effective_message,
        "🏠 <b>Main Menu</b>\n\nChoose a section to explore.",
        _main_menu_keyboard(),
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    await _send_section(update.effective_message, _help_text(), _main_menu_keyboard())


async def cmd_about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    await _send_section(update.effective_message, _about_text(), _section_nav_keyboard())


async def cmd_skills(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    await _send_section(update.effective_message, _skills_text(), _section_nav_keyboard())


async def cmd_projects(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    await _send_section(
        update.effective_message, _projects_intro_text(), _projects_list_keyboard()
    )


async def cmd_education(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    await _send_section(update.effective_message, _education_text(), _section_nav_keyboard())


async def cmd_links(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    await _send_section(update.effective_message, _links_text(), _links_keyboard())


async def cmd_contact(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message:
        return
    await _send_section(update.effective_message, _contact_text(), _contact_keyboard())



async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if query is None:
        return

    data = query.data or ""

    try:
        await query.answer()
    except TelegramError as exc:
        logger.debug("callback answer failed: %s", exc)

    try:
        # Static counter button — just acknowledge, do nothing else.
        if data == CB_NOOP:
            return

        # Main menu
        if data == CB_MENU:
            await _safe_edit(
                query,
                "🏠 <b>Main Menu</b>\n\nChoose a section to explore.",
                _main_menu_keyboard(),
            )
            return

        # Project previous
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
            new_idx = (idx - 1) % len(PROJECTS)
            await _safe_edit(
                query,
                _project_detail_text(new_idx),
                _project_detail_keyboard(new_idx),
            )
            return

        # Project next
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
            new_idx = (idx + 1) % len(PROJECTS)
            await _safe_edit(
                query,
                _project_detail_text(new_idx),
                _project_detail_keyboard(new_idx),
            )
            return

        # Project selected from list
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
            await _safe_edit(
                query,
                _project_detail_text(idx),
                _project_detail_keyboard(idx),
            )
            return

        # Section navigation
        if data.startswith(CB_SECTION_PREFIX):
            section = data[len(CB_SECTION_PREFIX):]
            await _render_section(query, section)
            return

        # Unknown callback
        await _safe_edit(
            query,
            "⚠️ That action is not available. Returning to the main menu.",
            _main_menu_keyboard(),
        )

    except Exception as exc:  # pragma: no cover - defensive guard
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
    def do_GET(self) -> None:  # noqa: N802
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

    def log_message(self, format: str, *args) -> None:  # noqa: A002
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

    app.add_handler(MessageHandler(filters.COMMAND, on_unknown_command), group=1)
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, on_unknown_message),
        group=2,
    )

    app.add_error_handler(on_error)
    return app


def main() -> None:
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN environment variable is missing. Exiting.")
        raise SystemExit(1)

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