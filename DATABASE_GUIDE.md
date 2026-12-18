# SQLite guide for the portfolio bot

This project uses Python's built-in `sqlite3` module. The database file is
`portfolio.db` in the project root, so it stays in the same place even if the
bot is started from another working directory.

## SQLite and tables

SQLite is a small SQL database that stores its data in a local file. It needs no
separate database server. The bot's file contains three tables:

- `profile`: the portfolio owner's name, title, contact links, and image path.
- `projects`: each project and its descriptive information.
- `skills`: one skill name and its category per row.

A table is like a sheet with named columns and rows. A row in `projects` is one
portfolio project; `name`, `overview`, and `image_path` are columns.

## Primary keys

A primary key uniquely identifies a row. In this project each table has an
`id INTEGER PRIMARY KEY`, so project 2 can be looked up without relying on its
name. SQLite assigns an ID when a row is inserted without one.

## Creating tables

`CREATE TABLE` defines a table's columns and their types. `init_db()` runs SQL
like this:

```sql
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    overview TEXT NOT NULL
);
```

`IF NOT EXISTS` means restarting the bot won't try to create a second table.

## Adding rows with INSERT

`INSERT` adds a row. For example, the database layer inserts a skill with:

```python
connection.execute(
    "INSERT INTO skills (category, name) VALUES (?, ?)",
    ("Backend", "Node.js"),
)
```

The `?` placeholders are filled with values supplied separately. This is called
a parameterized query. It keeps values such as project names from being treated
as SQL code, and it correctly handles quotes and other special characters.

At startup the bot synchronizes its curated profile fields and known project
records, adds missing skills without duplicating them, and removes the old
unverified task API sample. The former Aplus sample entry is renamed and
replaced with the public project description. Other project rows are retained.

## Reading rows with SELECT and WHERE

`SELECT` reads rows from a table. The bot loads its project list with:

```sql
SELECT * FROM projects ORDER BY id
```

`WHERE` narrows a query to rows that match a condition. `get_project_by_id()`
uses `SELECT * FROM projects WHERE id = ?` to retrieve one project. Its ID is
passed as a parameter, not joined into the SQL string.

## Python and SQLite

Python calls `sqlite3.connect()` to open `portfolio.db`, sends SQL through the
connection, then calls `commit()` when it has made inserts. Read functions
fetch rows and convert them into dictionaries that the Telegram handlers can
display. Each database function closes its connection when finished.

The `features` and `technologies` project columns contain JSON text, for
example `["Python", "python-telegram-bot"]`. JSON is a consistent text format
for lists. `json.dumps()` converts a Python list to text before saving, and
`json.loads()` converts that text back into a Python list after reading.

## Add a project

Open `bot/database.py` and add a dictionary to `DEFAULT_PROJECTS`. Include
`name`, `overview`, `purpose`, `features`, and `technologies` (the last two are
Python lists), plus `image_path`. For an already seeded database, add a project
with a parameterized `INSERT` or a migration script. Startup updates the
curated project names and leaves unrelated project rows in place.

## Add a skill

Add the skill name to its category in `SKILL_GROUPS` in `bot/main.py`. Startup
inserts missing category/name pairs, so existing skill rows are retained and
the same entry is not duplicated.

## Image paths

The database stores relative paths such as `assets/images/Yitbarek.png` and
`assets/images/aplus.jpg`; it does not store image bytes. Put the actual files
inside `assets/images/` at the project root. This checkout currently has no
image files, so add your own files there. Missing images do not stop the bot,
and this version keeps the current text-only project navigation.

Later, a handler can turn a relative path into a full path with
`PROJECT_ROOT / image_path`, check `Path.exists()`, and pass the file to
Telegram's `send_photo(photo=...)`. The database already provides the path for
that future feature.
