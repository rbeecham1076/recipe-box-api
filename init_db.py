"""Create and seed recipes.db. Run once after cloning: python init_db.py"""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL UNIQUE,
    ingredients TEXT NOT NULL,
    instructions TEXT NOT NULL DEFAULT '',
    is_public INTEGER NOT NULL DEFAULT 1,
    owner_id INTEGER REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
"""

SEED = [
    (
        "Shakshuka",
        "eggs, tomatoes, peppers, onion, cumin, paprika",
        "Simmer the sauce, crack in the eggs, cover until just set.",
        1,
    ),
    (
        "Overnight oats",
        "rolled oats, milk, yogurt, chia seeds, honey",
        "Stir everything together and refrigerate overnight.",
        1,
    ),
    (
        "Secret family hot sauce",
        "habaneros, garlic, vinegar, a secret ingredient",
        "If we wrote it down here, it wouldn't be a secret.",
        0,
    ),
]

connection = sqlite3.connect("recipes.db")
connection.executescript(SCHEMA)

columns = {
    row[1]
    for row in connection.execute("PRAGMA table_info(recipes)")
}

if "owner_id" not in columns:
    connection.execute(
        "ALTER TABLE recipes ADD COLUMN owner_id INTEGER REFERENCES users(id)"
    )
    connection.commit()
    print("Recipe ownership column added.")


user_columns = {
    row[1]
    for row in connection.execute("PRAGMA table_info(users)")
}

if "email" not in user_columns:
    connection.execute("PRAGMA foreign_keys = OFF")

    try:
        connection.execute("BEGIN IMMEDIATE")

        connection.execute("""
            CREATE TABLE users_new (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
        """)

        connection.execute("""
            INSERT INTO users_new
                (id, username, email, password_hash)
            SELECT id, username,
                   'legacy-user-' || id || '@example.invalid',
                   password_hash
            FROM users
        """)

        connection.execute("DROP TABLE users")
        connection.execute("ALTER TABLE users_new RENAME TO users")

        if connection.execute("PRAGMA foreign_key_check").fetchall():
            raise RuntimeError("Foreign key validation failed")

        connection.commit()
        print("Existing users migrated successfully.")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.execute("PRAGMA foreign_keys = ON")

existing = connection.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
if existing == 0:
    connection.executemany(
        "INSERT INTO recipes (title, ingredients, instructions, is_public)"
        " VALUES (?, ?, ?, ?)",
        SEED,
    )
    connection.commit()
    print(f"Created recipes.db and seeded {len(SEED)} recipes.")
else:
    print(f"recipes.db already has {existing} recipes - nothing to do.")
connection.close()
