

from bot.database import (
    get_all_projects,
    get_all_skills,
    get_profile,
    init_db,
    seed_initial_data,
)


def main() -> None:
    init_db()
    seed_initial_data()

    print("PROFILE")
    print("-------")
    print(get_profile())

    print("\nPROJECTS")
    print("--------")
    for project in get_all_projects():
        print(f"{project['id']}. {project['name']}")
        print(f"   Overview: {project['overview']}")
        print(f"   Features: {', '.join(project['features'])}")
        print(f"   Technologies: {', '.join(project['technologies']) or '(none listed)'}")
        print(f"   Image: {project['image_path'] or '(none)'}")

    print("\nSKILLS")
    print("------")
    for skill in get_all_skills():
        print(f"{skill['category']}: {skill['name']}")


if __name__ == "__main__":
    main()
