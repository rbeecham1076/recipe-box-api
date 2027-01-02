"""Recipe Box API — BE104 course skeleton.

A working Flask + SQLite CRUD API for recipes. It stores data perfectly —
and it trusts everyone. There is no authentication and no authorization yet.
That is the point: you will add both, lesson by lesson, in Units 2 and 3.
"""

import os
from datetime import datetime, timedelta, timezone
import jwt
from dotenv import load_dotenv
import sqlite3
from flask import Flask, g, jsonify, request
from werkzeug.security import generate_password_hash, check_password_hash
load_dotenv()
JWT_SECRET = os.environ.get("JWT_SECRET")

if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET must be configured")

DATABASE = "recipes.db"

app = Flask(__name__)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def recipe_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": row["ingredients"],
        "instructions": row["instructions"],
        "is_public": bool(row["is_public"]),
    }


@app.before_request
def authenticate_request():
    g.current_user = None

    recipe_routes = (
        "list_recipes",
        "get_recipe",
        "create_recipe",
        "update_recipe",
        "delete_recipe",
    )

    protected_routes = (
        "create_recipe",
        "update_recipe",
        "delete_recipe",
    )

    if request.endpoint not in recipe_routes:
        return

    header = request.headers.get("Authorization", "")

    if not header:
        if request.endpoint in protected_routes:
            return jsonify({"error": "Authentication required"}), 401
        return

    parts = header.split()

    if len(parts) != 2 or parts[0].lower() != "bearer":
        return jsonify({"error": "Invalid authentication token"}), 401

    try:
        claims = jwt.decode(
            parts[1],
            JWT_SECRET,
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp"]}
        )

        user_id = int(claims["sub"])

        if not 0 < user_id <= 2**63 - 1:
            raise ValueError("Invalid user ID")

    except (jwt.InvalidTokenError, ValueError, TypeError):
        return jsonify({"error": "Invalid authentication token"}), 401

    user = get_db().execute(
        "SELECT id, username FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()

    if user is None:
        return jsonify({"error": "Invalid authentication token"}), 401

    g.current_user = user



@app.post("/register")
def register():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Username, email and password required"}), 400

    username = data.get("username")
    email = data.get("email")
    password = data.get("password")

    if not isinstance(username, str) or not username.strip():
        return jsonify({"error": "Username is required"}), 400

    if not isinstance(email, str) or not email.strip():
        return jsonify({"error": "Email is required"}), 400

    email = email.strip().lower()

    if email.count("@") != 1 or not all(email.split("@")):
        return jsonify({"error": "Invalid email"}), 400

    if not isinstance(password, str) or not password.strip():
        return jsonify({"error": "Password is required"}), 400

    username = username.strip()

    password_hash = generate_password_hash(
        password,
        method="pbkdf2:sha256:600000"
    )

    db = get_db()

    try:
        db.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, password_hash)
        )
        db.commit()

    except sqlite3.IntegrityError:
        db.rollback()
        return jsonify({
            "error": "Username or email already exists"
        }), 409

    return jsonify({
        "message": "User registered successfully"
    }), 201


@app.post("/login")
def login():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid username or password"}), 401

    username = data.get("username")
    password = data.get("password")

    if not isinstance(username, str) or not isinstance(password, str):
        return jsonify({"error": "Invalid username or password"}), 401

    user = get_db().execute(
        "SELECT * FROM users WHERE username = ?",
        (username.strip(),),
    ).fetchone()

    if user is None or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid username or password"}), 401

    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": str(user["id"]),
            "iat": now,
            "exp": now + timedelta(hours=1),
        },
        JWT_SECRET,
        algorithm="HS256",
    )

    return jsonify({
        "message": "Login successful",
        "user": {
            "id": user["id"],
            "username": user["username"]
        },
        "token": token
    }), 200


@app.get("/")
def hello():
    return jsonify({"message": "Recipe Box API", "recipes": "/recipes"})



def current_user_id():
    return g.current_user["id"] if g.current_user is not None else None


def can_view_recipe(row):
    user_id = current_user_id()

    return bool(row["is_public"]) or (
        user_id is not None and row["owner_id"] == user_id
    )


def recipe_write_error(recipe_id):
    row = get_db().execute(
        "SELECT * FROM recipes WHERE id = ?",
        (recipe_id,)
    ).fetchone()

    if row is None or not can_view_recipe(row):
        return jsonify({"error": "recipe not found"}), 404

    if row["owner_id"] != current_user_id():
        return jsonify({"error": "Forbidden"}), 403

    return None


@app.get("/recipes")
def list_recipes():
    rows = get_db().execute(
        "SELECT * FROM recipes "
        "WHERE is_public = 1 OR owner_id = ? ORDER BY id",
        (current_user_id(),)
    ).fetchall()

    return jsonify([recipe_to_dict(row) for row in rows])


@app.get("/recipes/<int:recipe_id>")
def get_recipe(recipe_id):
    row = get_db().execute(
        "SELECT * FROM recipes WHERE id = ?",
        (recipe_id,)
    ).fetchone()

    if row is None or not can_view_recipe(row):
        return jsonify({"error": "recipe not found"}), 404

    return jsonify(recipe_to_dict(row))


@app.post("/recipes")
def create_recipe():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "JSON body required"}), 400

    for field in ("title", "ingredients"):
        if not isinstance(data.get(field), str) or not data[field].strip():
            return jsonify({"error": "title and ingredients are required"}), 400

    if not isinstance(data.get("instructions", ""), str):
        return jsonify({"error": "Invalid instructions"}), 400

    if not isinstance(data.get("is_public", True), bool):
        return jsonify({"error": "Invalid visibility"}), 400

    db = get_db()

    try:
        cur = db.execute(
            "INSERT INTO recipes "
            "(title, ingredients, instructions, is_public, owner_id)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                data["title"],
                data["ingredients"],
                data.get("instructions", ""),
                int(data.get("is_public", True)),
                current_user_id(),
            ),
        )
        db.commit()

    except sqlite3.IntegrityError:
        db.rollback()
        return jsonify({"error": "Recipe title already exists"}), 409

    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?",
        (cur.lastrowid,)
    ).fetchone()

    return jsonify(recipe_to_dict(row)), 201


@app.patch("/recipes/<int:recipe_id>")
def update_recipe(recipe_id):
    error = recipe_write_error(recipe_id)

    if error is not None:
        return error

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({"error": "JSON body required"}), 400

    fields = []
    values = []

    for column in ("title", "ingredients", "instructions"):
        if column in data:
            if not isinstance(data[column], str):
                return jsonify({"error": "Invalid field value"}), 400

            if column in ("title", "ingredients") and not data[column].strip():
                return jsonify({"error": "Invalid field value"}), 400

            fields.append(f"{column} = ?")
            values.append(data[column])

    if "is_public" in data:
        if not isinstance(data["is_public"], bool):
            return jsonify({"error": "Invalid visibility"}), 400

        fields.append("is_public = ?")
        values.append(int(data["is_public"]))

    if not fields:
        return jsonify({"error": "nothing to update"}), 400

    values.extend([recipe_id, current_user_id()])

    db = get_db()

    try:
        cur = db.execute(
            f"UPDATE recipes SET {', '.join(fields)} "
            "WHERE id = ? AND owner_id = ?",
            values
        )
        db.commit()

    except sqlite3.IntegrityError:
        db.rollback()
        return jsonify({"error": "Recipe title already exists"}), 409

    if cur.rowcount == 0:
        return jsonify({"error": "recipe not found"}), 404

    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?",
        (recipe_id,)
    ).fetchone()

    return jsonify(recipe_to_dict(row))


@app.delete("/recipes/<int:recipe_id>")
def delete_recipe(recipe_id):
    error = recipe_write_error(recipe_id)

    if error is not None:
        return error

    db = get_db()

    cur = db.execute(
        "DELETE FROM recipes WHERE id = ? AND owner_id = ?",
        (recipe_id, current_user_id())
    )

    db.commit()

    if cur.rowcount == 0:
        return jsonify({"error": "recipe not found"}), 404

    return "", 204


if __name__ == "__main__":
    app.run(debug=True)
