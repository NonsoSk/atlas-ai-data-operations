"""Open the synthetic order table in either packaging format, or restore an archival ZIP."""
import argparse
import copy
import csv
import io
from pathlib import Path
import sqlite3
import zipfile

CSV_MEMBER = "reference/orders.csv"
DATABASE_MEMBER = "reference/orders.sqlite"
COLUMNS = ["case_id", "row_id", "value", "active"]
SCHEMA = "CREATE TABLE orders(case_id INTEGER,row_id TEXT,value INTEGER,active INTEGER,PRIMARY KEY(case_id,row_id))"
PUBLIC_NOTE = "Read the synthetic order rows in reference/orders.csv."
ARCHIVE_NOTE = "Read reference/orders.sqlite with mode=ro."


def load_orders(connection, archive):
    """Load the archived order rows into a caller-owned in-memory SQLite connection."""
    if CSV_MEMBER in archive.namelist():
        with archive.open(CSV_MEMBER) as raw, io.TextIOWrapper(raw, encoding="utf-8", newline="") as source:
            reader = csv.DictReader(source)
            if reader.fieldnames != COLUMNS:
                raise ValueError("Unexpected order table columns")
            rows = ((int(r["case_id"]), r["row_id"], int(r["value"]), int(r["active"])) for r in reader)
            connection.execute(SCHEMA)
            connection.executemany("INSERT INTO orders VALUES (?,?,?,?)", rows)
            connection.commit()
    else:
        connection.deserialize(archive.read(DATABASE_MEMBER))
    connection.execute("PRAGMA query_only=ON")


def restore(archive_path, local_path):
    """Restore the original packaging for comparison with a historical receipt."""
    with zipfile.ZipFile(archive_path) as source, zipfile.ZipFile(local_path, "x") as dest:
        dest.comment = source.comment
        for entry in source.infolist():
            info = copy.copy(entry)
            if entry.filename == CSV_MEMBER:
                with sqlite3.connect(":memory:") as db:
                    load_orders(db, source)
                    data = db.serialize()
                info.filename = info.orig_filename = DATABASE_MEMBER
            else:
                data = source.read(entry)
                if entry.filename == "README.txt":
                    data = data.replace(PUBLIC_NOTE.encode(), ARCHIVE_NOTE.encode())
            dest.writestr(info, data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Published replay ZIP")
    parser.add_argument("output", type=Path, help="New local ZIP for the historical hash comparison")
    args = parser.parse_args()
    restore(args.archive, args.output)
