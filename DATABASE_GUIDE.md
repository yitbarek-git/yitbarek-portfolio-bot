# Learning SQLite with the Portfolio Bot

This project uses Python's built-in `sqlite3` module. The SQL and connection
handling live in [`bot/database.py`](bot/database.py); Telegram commands and
buttons remain in [`bot/main.py`](bot/main.py).

## What SQLite is

SQLite is a small SQL database engine included with Python. It stores data in a
single file, `portfolio.db`, so this bot does not need a separate database
server. The file is created in the project root based on the location of
`database.py`, even if you start Python from another folder.

## Tables and primary keys

A table stores related records in rows and named columns, similar to a sheet.
The `projects` table has columns such as `name`, `overview`, and `image_path`;
each row describes one project. This database also has `profile` and `skills`
tables.

Each table's `id INTEGER PRIMARY KEY` column gives every row a unique ID. For
example, project IDs let Python ask for a particular record using
`get_project_by_id(project_id)`.

## Creating a table

`CREATE TABLE` describes the columns and types that SQLite should store. The
database module uses `CREATE TABLE IF NOT EXISTS`, which creates a table the
first time and leaves it alone on later starts:

```sql
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    overview TEXT NOT NULL,
    purpose TEXT NOT NULL,
    features TEXT NOT NULL,
    technologies TEXT NOT NULL,
    image_path TEXT NOT NULL DEFAULT ''
);
```

`TEXT` stores text. `NOT NULL` says a value must be provided. `DEFAULT ''`
provides an empty image path when one is not given.

## Adding data with INSERT

`INSERT` adds a row. The seed code uses placeholders (`?`) and passes values
separately:

```python
connection.execute(
    "INSERT INTO skills (category, name) VALUES (?, ?)",
    ("Backend", "Node.js"),
)
```

The database inserts initial profile, project, and skill rows only when the
respective table is empty, so starting the bot repeatedly does not duplicate
the sample data. To add an individual skill after startup, you can run a small
Python script that opens `get_connection()` and executes the same parameterized
`INSERT`, then commits and closes the connection.

## Reading data with SELECT and WHERE

`SELECT` reads rows. For example, `get_all_projects()` runs a query equivalent
to:

```sql
SELECT * FROM projects ORDER BY id;
```

`WHERE` filters rows. The project lookup uses:

```sql
SELECT * FROM projects WHERE id = ?;
```

The `?` is replaced by the value passed separately to `execute()`.

## Why parameterized queries matter

Parameterized queries keep SQL instructions separate from data. They prevent
user-provided text from changing the meaning of a query, and SQLite handles
quotes and special characters in values correctly. Keep using `?` placeholders;
do not build SQL by joining strings with values.

## How Python talks to SQLite

`sqlite3.connect()` opens the database file and returns a connection. The bot
uses `connection.execute()` to run SQL, `fetchone()` or `fetchall()` to read
results, and `commit()` to save changes. Each database function closes its
connection in a `finally` block. SQLite rows are turned into normal Python
dictionaries for the handlers and test script.

The `features` and `technologies` columns contain JSON text, for example
`["Python", "python-telegram-bot"]`. `json.dumps()` converts a Python list to
that text when inserting, and `json.loads()` converts it back to a Python list
when reading. This keeps the current project display code working with lists.

## Add another project

The sample rows are in `seed_initial_data()` in `bot/database.py`. To add a
project to the starter data, add a tuple to its `projects` list with a name,
overview, purpose, feature list, technology list, and image path. The feature
and technology lists are encoded as JSON for storage.

The seed function runs only when the `projects` table is empty. If the database
already contains the seeded projects, adding another project is best done with
a small one-off Python script using a parameterized `INSERT`, then running
`SELECT` to confirm it was added. Do not delete your database just to add one
record; that would remove any edits you have made.

## Add another skill

When the bot starts, it passes the existing `SKILL_GROUPS` from `main.py` to
`seed_initial_data()`. For the standalone database script, the same initial
groups are available as defaults in `database.py`. For an already-populated
database, insert a row into `skills` using separate
category and name parameters, for example `("Frontend", "CSS")`. The starter
skills are based on `SKILL_GROUPS` from `main.py`.

## Image paths

The database stores relative paths such as `assets/images/Yitbarek.png` and
`assets/images/aplus.jpg`; it does not store the image bytes. The files are in
the project's `assets/images/` folder. If an optional image is missing, the bot
still works because the current handlers do not send images.

Later, a handler can resolve a stored relative path from the project root and
use it with Telegram's `send_photo()`, for example:

```python
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
image_file = PROJECT_ROOT / profile["image_path"]
if image_file.is_file():
    with image_file.open("rb") as photo:
        await message.reply_photo(photo=photo)
```

The bot intentionally stores paths now without changing its message and
keyboard navigation.

## Run it

From the project root, install dependencies if needed and run:

```powershell
python test_database.py
python -m bot.main
```

The database test script does not start Telegram or require a bot token.
