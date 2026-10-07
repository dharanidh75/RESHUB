from database import engine
from sqlalchemy import text
with engine.connect() as conn:
    try:
        conn.execute(text("TRUNCATE TABLE users CASCADE"))
        conn.commit()
        print("All users and their associated data have been completely wiped from the database.")
    except Exception as e:
        print(f"Error: {e}")
        conn.rollback()
