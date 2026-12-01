
import sqlite3

from pathlib import Path
import os

from cloud import database as postgres
from contextlib import contextmanager
from datetime import datetime, timezone


BASE_DIR = Path(
    __file__
).resolve().parents[2]


DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))

DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)


DB_PATH = DATA_DIR / "incidents.db"

CHECKPOINT_PATH = DATA_DIR / "checkpoints.db"


def utc_now():

    return datetime.now(
        timezone.utc
    ).isoformat()


@contextmanager
def get_connection():
    if postgres.enabled():
        with postgres.connection() as connection:
            yield connection
        return


    connection = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    try:

        connection.execute(
            "PRAGMA foreign_keys = ON"
        )

        connection.execute(
            "PRAGMA busy_timeout = 10000"
        )

        yield connection

        connection.commit()

    except Exception:

        connection.rollback()

        raise

    finally:

        connection.close()
