"""Copy an existing SQLite database into an empty SQLAlchemy-compatible database."""

import argparse
import os
from pathlib import Path

from sqlalchemy import Integer, create_engine, func, inspect, select, text
from sqlalchemy.engine import URL

from app import db
from app import models  # noqa: F401 - register every model with db.metadata
from config import normalize_database_url


def migrate_sqlite_database(source_path: str | Path, target_url: str) -> dict[str, int]:
    """Copy application rows from SQLite to an empty target database."""
    source_path = Path(source_path).expanduser().resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"SQLite source database not found: {source_path}")
    if not target_url:
        raise ValueError("Set DATABASE_URL to the target database connection string.")

    source_engine = create_engine(URL.create("sqlite", database=str(source_path)))
    target_engine = create_engine(normalize_database_url(target_url))
    tables = db.metadata.sorted_tables
    table_names = {table.name for table in tables}

    try:
        source_table_names = set(inspect(source_engine).get_table_names())
        missing_tables = table_names - source_table_names
        if missing_tables:
            missing = ", ".join(sorted(missing_tables))
            raise RuntimeError(f"SQLite source is missing application tables: {missing}")

        existing_tables = table_names.intersection(inspect(target_engine).get_table_names())
        if existing_tables:
            existing = ", ".join(sorted(existing_tables))
            raise RuntimeError(
                "Target database already contains application tables "
                f"({existing}); refusing to risk overwriting data."
            )

        counts = {}
        with source_engine.connect() as source_connection, target_engine.begin() as target_connection:
            db.metadata.create_all(target_connection)
            for table in tables:
                result = source_connection.execute(select(table)).mappings()
                copied = 0
                while True:
                    batch = result.fetchmany(500)
                    if not batch:
                        break
                    target_connection.execute(table.insert(), [dict(row) for row in batch])
                    copied += len(batch)
                counts[table.name] = copied

            if target_engine.dialect.name == "postgresql":
                _advance_postgresql_sequences(target_connection, tables)

        return counts
    finally:
        source_engine.dispose()
        target_engine.dispose()


def _advance_postgresql_sequences(connection, tables) -> None:
    for table in tables:
        primary_key = list(table.primary_key.columns)
        if len(primary_key) != 1 or not isinstance(primary_key[0].type, Integer):
            continue

        column = primary_key[0]
        sequence_name = connection.execute(
            text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
            {"table_name": table.name, "column_name": column.name},
        ).scalar_one_or_none()
        if not sequence_name:
            continue

        last_value = connection.execute(select(func.max(column))).scalar_one()
        if last_value is not None:
            connection.execute(
                text(
                    "SELECT setval(CAST(:sequence_name AS regclass), :last_value, true)"
                ),
                {"sequence_name": sequence_name, "last_value": last_value},
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="Path to the SQLite database to copy")
    parser.add_argument(
        "--target-url",
        default=os.environ.get("DATABASE_URL"),
        help="Target database URL (defaults to the DATABASE_URL environment variable)",
    )
    args = parser.parse_args()

    if not args.target_url:
        parser.error("Provide --target-url or set DATABASE_URL.")

    copied = migrate_sqlite_database(args.source, args.target_url)
    for table_name, row_count in copied.items():
        print(f"{table_name}: {row_count} rows copied")
    print("Database migration complete.")


if __name__ == "__main__":
    main()
