
from pathlib import Path

from database.connection import (
    get_connection,
    DB_PATH
)


def initialize_database():

    schema_path = Path(
        __file__
    ).with_name("schema.sql")

    schema = schema_path.read_text(
        encoding="utf-8"
    )

    with get_connection() as connection:

        connection.execute(
            "PRAGMA journal_mode = WAL"
        )

        connection.executescript(schema)

    print(
        f"Database initialized: {DB_PATH}"
    )


if __name__ == "__main__":

    initialize_database()
