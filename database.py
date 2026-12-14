
import sqlite3
from pathlib import Path


# Database file location
DB_PATH = Path(__file__).parent / "community.db"


# Connect to SQLite database
def get_connection():

    connection = sqlite3.connect(DB_PATH)

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# Create database tables
def init_db():

    with get_connection() as connection:

        # Store food posts
        connection.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                dish_name TEXT NOT NULL,
                description TEXT,
                photo_file_id TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Store user ratings
        connection.execute("""
            CREATE TABLE IF NOT EXISTS votes (
                post_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),

                PRIMARY KEY (post_id, user_id),

                FOREIGN KEY (post_id)
                    REFERENCES posts(id)
                    ON DELETE CASCADE
            )
        """)

        connection.commit()

        # Store users' saved recipes
        connection.execute("""
            CREATE TABLE IF NOT EXISTS saved_recipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                recipe_id INTEGER NOT NULL,
                saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, recipe_id)
            )
        """)
# Add a new food post
def create_post(user_id, username, dish_name, description, photo_file_id):

    with get_connection() as connection:

        cursor = connection.execute("""
            INSERT INTO posts (
                user_id,
                username,
                dish_name,
                description,
                photo_file_id
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            user_id,
            username,
            dish_name,
            description,
            photo_file_id
        ))

        connection.commit()

        return cursor.lastrowid


# Get one post by ID
def get_post(post_id):

    with get_connection() as connection:

        post = connection.execute("""
            SELECT * FROM posts
            WHERE id = ?
        """, (post_id,)).fetchone()

        return dict(post) if post else None


# Get recent community posts
def get_recent_posts(limit=10):

    with get_connection() as connection:

        posts = connection.execute("""
            SELECT
                posts.*,
                COALESCE(AVG(votes.rating), 0) AS average_rating,
                COUNT(votes.rating) AS total_votes

            FROM posts

            LEFT JOIN votes
                ON posts.id = votes.post_id

            GROUP BY posts.id

            ORDER BY posts.created_at DESC

            LIMIT ?
        """, (limit,)).fetchall()

        return [dict(post) for post in posts]


# Add a rating to a dish
def add_vote(post_id, user_id, rating):

    if not isinstance(rating, int) or not 1 <= rating <= 5:
        return {
            "success": False,
            "message": "Rating must be between 1 and 5."
        }

    with get_connection() as connection:

        post = connection.execute("""
            SELECT user_id FROM posts
            WHERE id = ?
        """, (post_id,)).fetchone()

        if post is None:
            return {
                "success": False,
                "message": "Dish not found."
            }

        # Prevent users from rating their own dishes
        if post["user_id"] == user_id:
            return {
                "success": False,
                "message": "You cannot rate your own dish."
            }

        try:

            connection.execute("""
                INSERT INTO votes (post_id, user_id, rating)
                VALUES (?, ?, ?)
            """, (post_id, user_id, rating))

            connection.commit()

            return {
                "success": True,
                "message": "Your rating was submitted!"
            }

        except sqlite3.IntegrityError:

            return {
                "success": False,
                "message": "You have already rated this dish."
            }


# Get top-rated dishes
def get_top_posts(limit=10):

    with get_connection() as connection:

        posts = connection.execute("""
            SELECT
                posts.*,
                COALESCE(AVG(votes.rating), 0) AS average_rating,
                COUNT(votes.rating) AS total_votes

            FROM posts

            LEFT JOIN votes
                ON posts.id = votes.post_id

            GROUP BY posts.id

            ORDER BY
                CASE WHEN COUNT(votes.rating) = 0 THEN 1 ELSE 0 END,
                average_rating DESC,
                total_votes DESC,
                posts.created_at DESC

            LIMIT ?
        """, (limit,)).fetchall()

        return [dict(post) for post in posts]
# Save a recipe for a user
def save_recipe(user_id, recipe_id):
    with get_connection() as connection:
        try:
            connection.execute(
                """
                INSERT INTO saved_recipes (user_id, recipe_id)
                VALUES (?, ?)
                """,
                (user_id, recipe_id)
            )
            connection.commit()
            return True
        except Exception:
            return False


# Get all saved recipes for a user
def get_saved_recipes(user_id):
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT recipe_id
            FROM saved_recipes
            WHERE user_id = ?
            ORDER BY saved_at DESC
            """,
            (user_id,)
        ).fetchall()


# Remove a saved recipe
def remove_saved_recipe(user_id, recipe_id):
    with get_connection() as connection:
        cursor = connection.execute(
            """
            DELETE FROM saved_recipes
            WHERE user_id = ? AND recipe_id = ?
            """,
            (user_id, recipe_id)
        )
        connection.commit()
        return cursor.rowcount > 0