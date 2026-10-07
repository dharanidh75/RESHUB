from database import engine
from sqlalchemy import text
with engine.connect() as conn:
    try:
        conn.execute(text("ALTER TABLE users ALTER COLUMN hashed_pw DROP NOT NULL"))
        conn.commit()
        print("hashed_pw is now nullable.")
    except Exception as e:
        print(f"Error: {e}")
        conn.rollback()
