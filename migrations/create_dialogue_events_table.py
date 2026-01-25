# migrations/create_dialogue_events_table.py

import os
import sqlalchemy as sa
from sqlalchemy import text


def main():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set")

    engine = sa.create_engine(database_url)

    ddl = """
    CREATE TABLE IF NOT EXISTS dialogue_events (
        id BIGSERIAL PRIMARY KEY,
        user_id VARCHAR(128) NOT NULL,
        event_type VARCHAR(32) NOT NULL,
        dialogue_id VARCHAR(128) NOT NULL,
        page_id VARCHAR(128),
        chip_id VARCHAR(128),
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );

    CREATE INDEX IF NOT EXISTS ix_dialogue_events_dialogue_id ON dialogue_events(dialogue_id);
    CREATE INDEX IF NOT EXISTS ix_dialogue_events_event_type ON dialogue_events(event_type);
    CREATE INDEX IF NOT EXISTS ix_dialogue_events_user_id ON dialogue_events(user_id);
    CREATE INDEX IF NOT EXISTS ix_dialogue_events_created_at ON dialogue_events(created_at);
    """

    with engine.begin() as conn:
        # Execute multiple statements safely
        for stmt in ddl.split(";"):
            s = stmt.strip()
            if s:
                conn.execute(text(s))

    print("✅ dialogue_events table + indexes created (if not existed).")


if __name__ == "__main__":
    main()
