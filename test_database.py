"""Run this file directly to inspect the portfolio database without Telegram."""

from bot.database import (
    get_all_projects,
    get_all_skills,
    get_profile,
    init_db,
    seed_initial_data,
)


def main() -> None:
    # These are safe to repeat: tables are created only when missing, and
    # starter rows are inserted only when their table has no rows.
    init_db()
    seed_initial_data()

    print("PROFILE")
    print(get_profile())

    print("\nPROJECTS")
    for project in get_all_projects():
        print(f"- {project['name']}")
        print(f"  Overview: {project['overview']}")
        print(f"  Features: {', '.join(project['features'])}")
        print(f"  Technologies: {', '.join(project['technologies']) or '(none listed)'}")
        print(f"  Image: {project['image_path'] or '(none)'}")

    print("\nSKILLS")
    for skill in get_all_skills():
        print(f"- {skill['category']}: {skill['name']}")


if __name__ == "__main__":
    main()
