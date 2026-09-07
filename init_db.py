import sys
from sqlalchemy import inspect, text
from app.core.database import engine, Base
import app.models  # Nạp toàn bộ models để Base.metadata nhận diện

def init_database():
    print("Connecting to Aiven MySQL database...")
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT VERSION();"))
            version = result.scalar()
            print(f"[SUCCESS] Connected! MySQL version: {version}")

        print("\nCreating tables defined in models...")
        Base.metadata.create_all(bind=engine)
        print("[SUCCESS] All tables created or verified!")

        inspector = inspect(engine)
        tables = inspector.get_table_names()
        print(f"\nCurrent tables in database ({len(tables)}):")
        for table in sorted(tables):
            print(f"  - {table}")

    except Exception as e:
        print(f"[ERROR] Failed to initialize database: {e}", file=sys.stderr)
        raise e

if __name__ == "__main__":
    init_database()

