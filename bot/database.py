"""Small SQLite data layer for the portfolio bot.

The functions in this file know about SQL. Telegram handlers can work with
ordinary Python dictionaries and lists returned by these functions.
"""

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any


logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_ROOT / "portfolio.db"


def get_connection() -> sqlite3.Connection:
    """Open the project database, regardless of the shell's current folder."""
    try:
        connection = sqlite3.connect(DATABASE_PATH)
        connection.row_factory = sqlite3.Row
        return connection
    except sqlite3.Error:
        logger.exception("Could not connect to the portfolio database")
        raise


def _close_connection(connection: sqlite3.Connection) -> None:
    """Close a connection and log cleanup failures without hiding prior errors."""
    try:
        connection.close()
    except sqlite3.Error:
        logger.exception("Could not close the portfolio database connection")


def init_db() -> None:
    """Create the portfolio tables the first time the project is run."""
    connection = get_connection()
    try:
        # CREATE TABLE IF NOT EXISTS keeps startup safe on every bot restart.
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                title TEXT NOT NULL,
                email TEXT NOT NULL,
                telegram_username TEXT NOT NULL,
                github_url TEXT NOT NULL,
                youtube_url TEXT NOT NULL,
                website_url TEXT NOT NULL,
                image_path TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                overview TEXT NOT NULL,
                purpose TEXT NOT NULL,
                features TEXT NOT NULL,
                technologies TEXT NOT NULL,
                image_path TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS skills (
                id INTEGER PRIMARY KEY,
                category TEXT NOT NULL,
                name TEXT NOT NULL
            );
            """
        )
        connection.commit()
    except sqlite3.Error:
        logger.exception("Could not create portfolio tables")
        connection.rollback()
        raise
    finally:
        _close_connection(connection)


DEFAULT_PROFILE: dict[str, str] = {
    "name": "Yitbarek",
    "title": "Junior Full-Stack Developer & Software Engineering Student",
    "email": "ykifleyohans@gmail.com",
    "telegram_username": "Yitbarek_2",
    "github_url": "https://github.com/yitbarek-git",
    "youtube_url": "https://www.youtube.com/@yitbarekk",
    "website_url": "https://yitbarekk.vercel.app/",
    "image_path": "assets/images/Yitbarek.png",
}

# Project descriptions are based on public portfolio and repository information.
# List columns are stored as JSON text and decoded to Python lists below.
DEFAULT_PROJECTS: list[dict[str, Any]] = [
    {
        "name": "Personal Portfolio Bot",
        "overview": "A conversational Telegram bot that shares Yitbarek's public portfolio information on demand.",
        "purpose": "To make portfolio information easy to explore through Telegram commands and buttons.",
        "features": ["Portfolio sections and project details", "Inline keyboard navigation"],
        "technologies": ["Python", "python-telegram-bot"],
        "image_path": "",
    },
    {
        "name": "Ethiomarket",
        "overview": "A full-stack marketplace connecting buyers and sellers, built with a React and TypeScript frontend and a Node.js, Express, and MySQL backend.",
        "purpose": "To build a practical marketplace with product and order workflows.",
        "features": [
            "Authentication and user accounts",
            "Product listings, orders, messaging, and reviews",
            "Administration dashboard",
            "Responsive interface and cloud deployment",
        ],
        "technologies": ["TypeScript", "React", "Node.js", "Express", "MySQL"],
        "image_path": "",
    },
    {
        "name": "Anchor Solutions",
        "overview": "A bilingual vocational learning platform with structured skills training paths.",
        "purpose": "To make vocational learning content and learning paths accessible in two languages.",
        "features": ["Bilingual learning experience", "Structured vocational training paths"],
        "technologies": ["React", "Vite", "Node.js", "Express", "MySQL"],
        "image_path": "",
    },
    {
        "name": "Aplus Academy",
        "overview": "An educational platform founded by Yitbarek for Ethiopian university students, with academic lessons and university guidance.",
        "purpose": "To share accessible learning resources and educational content with students.",
        "features": [
            "Academic lessons and university guidance",
            "Programming and technology education content",
        ],
        "technologies": [],
        "image_path": "",
    },
    {
        "name": "Personal Portfolio Website",
        "overview": "Yitbarek's portfolio website presents his background, skills, and projects.",
        "purpose": "To give visitors a place to learn about his work and connect with him.",
        "features": ["Professional profile", "Skills and projects"],
        "technologies": [],
        "image_path": "",
    },
    {
        "name": "A+ Academy Telegram Bot",
        "overview": "A Telegram enrollment bot for course registration, payment receipt verification, and controlled access management.",
        "purpose": "To support A+ Academy course enrollment through Telegram.",
        "features": [
            "Course registration and payment receipt review",
            "English and Amharic support",
            "Telegram-based student access workflow",
        ],
        "technologies": ["Python", "python-telegram-bot", "MySQL"],
        "image_path": "",
    },
    {
        "name": "Advanced Text Editor (C++)",
        "overview": "A console text editor simulation demonstrating editing operations, undo and redo, search, and file handling.",
        "purpose": "To practice data structures, algorithms, and object-oriented programming in C++.",
        "features": ["Cursor-based insert and delete", "Undo and redo", "Search and file save/load"],
        "technologies": ["C++", "STL", "Object-oriented programming"],
        "image_path": "",
    },
    {
        "name": "Restaurant System",
        "overview": "A C++ console application for restaurant ordering with menus, order status, and billing.",
        "purpose": "To practice C++ programming and build a systems project.",
        "features": ["Menu and order flow", "Order status", "Billing"],
        "technologies": ["C++"],
        "image_path": "",
    },
]

DEFAULT_SKILLS: list[tuple[str, list[str]]] = [
    ("Programming Languages", ["Python", "Java", "C++", "JavaScript", "TypeScript"]),
    ("Frontend", ["HTML", "CSS", "React"]),
    ("Backend", ["Node.js", "Express", "REST APIs", "python-telegram-bot"]),
    ("Databases", ["MySQL", "SQLite"]),
]


def seed_initial_data(
    skill_groups: list[tuple[str, list[str]]] | None = None,
) -> None:
    """Insert or refresh the curated profile records on startup."""
    connection = get_connection()
    try:
        cursor = connection.cursor()

        # Keep profile and verified project details in sync on upgrades too.
        cursor.execute("SELECT COUNT(*) FROM profile")
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                """INSERT INTO profile
                   (name, title, email, telegram_username, github_url,
                    youtube_url, website_url, image_path)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                tuple(DEFAULT_PROFILE.values()),
            )
        else:
            cursor.execute(
                """UPDATE profile SET name=?, title=?, email=?, telegram_username=?,
                   github_url=?, youtube_url=?, website_url=?, image_path=? WHERE id=(
                       SELECT id FROM profile ORDER BY id LIMIT 1)""",
                tuple(DEFAULT_PROFILE.values()),
            )

        # Migrate the old sample row, and remove an unverified starter API entry.
        cursor.execute(
            "DELETE FROM projects WHERE name = ?", ("Task Management REST API",)
        )
        cursor.execute(
            "UPDATE projects SET name=? WHERE name=?",
            ("Aplus Academy", "Aplus Academy (sample project)"),
        )
        cursor.execute(
            "UPDATE projects SET name=? WHERE name=?",
            ("Personal Portfolio Bot", "Telegram Portfolio Bot"),
        )
        for project in DEFAULT_PROJECTS:
            values = (
                project["overview"], project["purpose"],
                json.dumps(project["features"], ensure_ascii=False),
                json.dumps(project["technologies"], ensure_ascii=False),
                project["image_path"], project["name"],
            )
            cursor.execute(
                """UPDATE projects SET overview=?, purpose=?, features=?,
                   technologies=?, image_path=? WHERE name=?""", values
            )
            if cursor.rowcount == 0:
                cursor.execute(
                    """INSERT INTO projects
                       (name, overview, purpose, features, technologies, image_path)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (project["name"], project["overview"], project["purpose"],
                     json.dumps(project["features"], ensure_ascii=False),
                     json.dumps(project["technologies"], ensure_ascii=False),
                     project["image_path"]),
                )

        for category, names in skill_groups or DEFAULT_SKILLS:
            for name in names:
                cursor.execute(
                    """INSERT INTO skills (category, name)
                       SELECT ?, ? WHERE NOT EXISTS (
                           SELECT 1 FROM skills WHERE category=? AND name=?
                       )""",
                    (category, name, category, name),
                )

        connection.commit()
    except sqlite3.Error:
        logger.exception("Could not seed portfolio data")
        connection.rollback()
        raise
    finally:
        _close_connection(connection)


def _row_to_project(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a database row into a handler-friendly dictionary."""
    project = dict(row)
    try:
        project["features"] = json.loads(project["features"])
        project["technologies"] = json.loads(project["technologies"])
    except (json.JSONDecodeError, TypeError):
        logger.exception("A project's features or technologies are not valid JSON")
        project["features"] = []
        project["technologies"] = []
    return project


def get_all_projects() -> list[dict[str, Any]]:
    """Return projects in their insertion order."""
    connection = get_connection()
    try:
        rows = connection.execute("SELECT * FROM projects ORDER BY id").fetchall()
        return [_row_to_project(row) for row in rows]
    except sqlite3.Error:
        logger.exception("Could not retrieve portfolio projects")
        raise
    finally:
        _close_connection(connection)


def get_project_by_id(project_id: int) -> dict[str, Any] | None:
    """Return one project, or None when that ID does not exist."""
    connection = get_connection()
    try:
        # The ? placeholder keeps the ID as data instead of executable SQL.
        row = connection.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        return _row_to_project(row) if row else None
    except sqlite3.Error:
        logger.exception("Could not retrieve project %s", project_id)
        raise
    finally:
        _close_connection(connection)


def get_all_skills() -> list[dict[str, Any]]:
    """Return skills grouped in a stable order for display."""
    connection = get_connection()
    try:
        rows = connection.execute(
            "SELECT id, category, name FROM skills ORDER BY id"
        ).fetchall()
        return [dict(row) for row in rows]
    except sqlite3.Error:
        logger.exception("Could not retrieve portfolio skills")
        raise
    finally:
        _close_connection(connection)


def get_profile() -> dict[str, Any] | None:
    """Return the first profile row, or None if the table is empty."""
    connection = get_connection()
    try:
        row = connection.execute("SELECT * FROM profile ORDER BY id LIMIT 1").fetchone()
        return dict(row) if row else None
    except sqlite3.Error:
        logger.exception("Could not retrieve the portfolio profile")
        raise
    finally:
        _close_connection(connection)
