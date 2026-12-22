"""Upgrade named native copies through Alembic using the canonical SQL files."""
from pathlib import Path
import sqlite3

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from .runtime import ROOT


def apply_native_sql(connection, names):
    for name in names:
        pending = ""
        for line in (ROOT/"migrations"/name).read_text().splitlines(keepends=True):
            pending += line
            if sqlite3.complete_statement(pending):
                connection.exec_driver_sql(pending)
                pending = ""
        if pending.strip():
            raise ValueError(f"Incomplete migration statement in {name}")


def upgrade(database):
    config = Config()
    config.set_main_option("script_location", str(ROOT/"migrations/alembic"))
    engine = create_engine(URL.create("sqlite", database=str(Path(database).resolve())))
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            try:
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
                revision = connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        return revision
    finally:
        engine.dispose()
