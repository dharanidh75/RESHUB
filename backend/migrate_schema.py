import sys
import os

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database import engine, create_tables
from sqlalchemy import text

def add_column_if_not_exists(engine, table_name, column_name, column_definition):
    try:
        with engine.connect() as conn:
            # Check if column exists
            result = conn.execute(text(f"SELECT column_name FROM information_schema.columns WHERE table_name='{table_name}' AND column_name='{column_name}'"))
            if not result.fetchone():
                print(f"Adding column {column_name} to {table_name}...")
                conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}"))
                conn.commit()
            else:
                print(f"Column {column_name} already exists in {table_name}.")
    except Exception as e:
        print(f"Error checking/adding column {column_name} to {table_name}: {e}")

if __name__ == "__main__":
    # Create new tables (Feedback, AuditLog)
    print("Creating new tables if they do not exist...")
    create_tables()
    
    # Add new columns to existing tables
    # PostgreSQL uses TIMESTAMP for DateTime and JSON/JSONB for JSON
    
    add_column_if_not_exists(engine, "folders", "deleted_at", "TIMESTAMP")
    add_column_if_not_exists(engine, "resources", "deleted_at", "TIMESTAMP")
    add_column_if_not_exists(engine, "notes", "deleted_at", "TIMESTAMP")
    add_column_if_not_exists(engine, "tasks", "deleted_at", "TIMESTAMP")
    add_column_if_not_exists(engine, "chat_history", "source_chunk_ids", "JSONB")
    
    print("Migration completed.")
