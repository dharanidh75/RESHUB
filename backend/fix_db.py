from database import engine
from sqlalchemy import text
with engine.connect() as conn:
    try:
        conn.execute(text("ALTER TABLE users ADD COLUMN firebase_uid VARCHAR(255) UNIQUE"))
        conn.commit()
        print("Column firebase_uid added.")
    except Exception as e:
        print(f"Error: {e}")
        conn.rollback()

    try:
        conn.execute(text("UPDATE users SET username = 'github_user' WHERE username IS NULL"))
        conn.commit()
        print("Fixed null usernames.")
    except Exception as e:
        print(f"Error updating usernames: {e}")
        conn.rollback()
