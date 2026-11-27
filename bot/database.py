"""Small SQLite data layer for the portfolio bot.

Telegram handlers stay in main.py; this module contains the SQL and turns
database rows into ordinary Python dictionaries/lists for the rest of the app.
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
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    """Create the three portfolio tables the first time the app is run."""
    connection = get_connection()
    try:
        # IF NOT EXISTS makes startup safe to repeat without deleting data.
        connection.execute(
            """CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                title TEXT NOT NULL,
                email TEXT NOT NULL,
                telegram_username TEXT NOT NULL,
                github_url TEXT NOT NULL,
                youtube_url TEXT NOT NULL,
                website_url TEXT NOT NULL,
                image_path TEXT NOT NULL
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                overview TEXT NOT NULL,
                purpose TEXT NOT NULL,
                features TEXT NOT NULL,
                technologies TEXT NOT NULL,
                image_path TEXT NOT NULL DEFAULT ''
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS skills (
                id INTEGER PRIMARY KEY,
                category TEXT NOT NULL,
                name TEXT NOT NULL
            )"""
        )
        connection.commit()
    except sqlite3.Error:
        connection.rollback()
        logger.exception("Could not create the portfolio database tables")
        raise
    finally:
        connection.close()


def seed_initial_data(
    skill_groups: list[tuple[str, list[str]]] | None = None,
) -> None:
    """Insert starter content only when each corresponding table is empty."""
    connection = get_connection()
    try:
        # A count lets existing user-edited data survive every later startup.
        if connection.execute("SELECT COUNT(*) FROM profile").fetchone()[0] == 0:
            connection.execute(
                """INSERT INTO profile
                   (name, title, email, telegram_username, github_url,
                    youtube_url, website_url, image_path)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    "Yitbarek",
                    "Software Engineering Student & Developer",
                    "yitbarekcontact@gmail.com",
                    "Yitbarek_2",
                    "https://github.com/yitbarek-git",
                    "https://www.youtube.com/@yitbarekk",
                    "https://yitbarekk.vercel.app/",
                    "assets/images/Yitbarek.png",
                ),
            )

        # JSON keeps each list together in one SQL TEXT column and safely
        # handles commas inside an item. json.loads() turns it back into a list.
        if connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0:
            projects = [
                (
                    "Telegram Portfolio Bot",
                    "An interactive Telegram bot that presents my portfolio through a clean, button-driven interface.",
                    "To explore bot development with Python and design a user-friendly conversational experience.",
                    [
                        "Inline keyboard navigation across portfolio sections",
                        "Command shortcuts for every section",
                        "Graceful handling of expired or malformed callbacks",
                    ],
                    ["Python", "python-telegram-bot"],
                    "",
                ),
                (
                    "Personal Portfolio Website",
                    "My personal portfolio site, presenting who I am, the technologies I work with, and the projects I've built.",
                    "To build a shareable, always-available online presence for recruiters, collaborators, and clients.",
                    [
                        "Responsive layout for mobile and desktop",
                        "Dedicated sections for skills and projects",
                        "Deployed and publicly accessible",
                    ],
                    [],
                    "",
                ),
                (
                    "Task Management REST API",
                    "A backend API for managing personal tasks and to-do lists.",
                    "To gain hands-on experience with Node.js, REST design, and relational databases.",
                    [
                        "CRUD endpoints for task management",
                        "MySQL storage layer",
                        "Structured JSON responses",
                    ],
                    ["Node.js", "MySQL", "JavaScript"],
                    "",
                ),
                (
                    "Aplus Academy (sample project)",
                    "Sample portfolio entry associated with the available Aplus Academy image; replace these details with the real project information.",
                    "Included as a clearly labeled example because an Aplus Academy image is present in the project assets.",
                    ["Sample project entry", "Uses the existing Aplus Academy image"],
                    [],
                    "assets/images/aplus.jpg",
                ),
            ]
            connection.executemany(
                """INSERT INTO projects
                   (name, overview, purpose, features, technologies, image_path)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                [
                    (name, overview, purpose, json.dumps(features),
                     json.dumps(technologies), image_path)
                    for name, overview, purpose, features, technologies, image_path in projects
                ],
            )

        if connection.execute("SELECT COUNT(*) FROM skills").fetchone()[0] == 0:
            # main.py passes its existing SKILL_GROUPS here. The default keeps
            # this database module usable by the standalone test script too.
            skill_groups = skill_groups or [
                ("Programming Languages", ["Python", "Java", "C++", "JavaScript", "TypeScript"]),
                ("Frontend", ["React"]),
                ("Backend", ["Node.js"]),
                ("Databases", ["MySQL"]),
            ]
            connection.executemany(
                "INSERT INTO skills (category, name) VALUES (?, ?)",
                [(category, name) for category, names in skill_groups for name in names],
            )

        connection.commit()
    except sqlite3.Error:
        connection.rollback()
        logger.exception("Could not insert the starter portfolio data")
        raise
    finally:
        connection.close()


def get_all_projects() -> list[dict[str, Any]]:
    """Return projects in insertion order, decoding list fields from JSON."""
    connection = get_connection()
    try:
        rows = connection.execute("SELECT * FROM projects ORDER BY id").fetchall()
        projects = []
        for row in rows:
            project = dict(row)
            project["features"] = json.loads(project["features"])
            project["technologies"] = json.loads(project["technologies"])
            projects.append(project)
        return projects
    except (sqlite3.Error, json.JSONDecodeError):
        logger.exception("Could not retrieve portfolio projects")
        raise
    finally:
        connection.close()


def get_project_by_id(project_id: int) -> dict[str, Any] | None:
    """Find one project using a parameterized query; return None if absent."""
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if row is None:
            return None
        project = dict(row)
        project["features"] = json.loads(project["features"])
        project["technologies"] = json.loads(project["technologies"])
        return project
    except (sqlite3.Error, json.JSONDecodeError):
        logger.exception("Could not retrieve project id %s", project_id)
        raise
    finally:
        connection.close()


def get_all_skills() -> list[dict[str, Any]]:
    """Return all skills in category and insertion order."""
    connection = get_connection()
    try:
        rows = connection.execute(
            "SELECT * FROM skills ORDER BY id"
        ).fetchall()
        return [dict(row) for row in rows]
    except sqlite3.Error:
        logger.exception("Could not retrieve portfolio skills")
        raise
    finally:
        connection.close()


def get_profile() -> dict[str, Any] | None:
    """Return the first profile row, or None when no profile is stored."""
    connection = get_connection()
    try:
        row = connection.execute("SELECT * FROM profile ORDER BY id LIMIT 1").fetchone()
        return dict(row) if row is not None else None
    except sqlite3.Error:
        logger.exception("Could not retrieve the portfolio profile")
        raise
    finally:
        connection.close()
