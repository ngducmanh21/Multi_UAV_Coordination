"""Database migrate/backup/restore using native PostgreSQL tools, without printing credentials."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
from urllib.parse import urlparse, unquote


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["migrate", "backup", "restore"])
    parser.add_argument("--file", type=Path)
    parser.add_argument("--pg-bin", type=Path)
    args = parser.parse_args()
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise ValueError("Set DATABASE_URL")
    if args.command == "migrate":
        from backend.storage import PostgresStore

        store = PostgresStore(url, exclusive=False)
        store.close()
        print("Migrations verified")
        return
    if not args.file:
        raise ValueError("Specify --file")
    parsed = urlparse(url)
    env = dict(
        os.environ,
        PGHOST=parsed.hostname or "127.0.0.1",
        PGPORT=str(parsed.port or 5432),
        PGUSER=unquote(parsed.username or ""),
        PGPASSWORD=unquote(parsed.password or ""),
        PGDATABASE=parsed.path.lstrip("/"),
    )
    from urllib.parse import parse_qs

    sslmode = parse_qs(parsed.query).get("sslmode", [None])[0]
    if sslmode:
        env["PGSSLMODE"] = sslmode
    executable = "pg_dump" if args.command == "backup" else "pg_restore"
    binary = (
        str(args.pg_bin / (executable + (".exe" if os.name == "nt" else "")))
        if args.pg_bin
        else shutil.which(executable)
    )
    if not binary:
        raise ValueError("PostgreSQL client tools unavailable; pass --pg-bin")
    if args.command == "backup":
        args.file.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [binary, "--format=custom", "--no-owner", "--file", str(args.file)],
            env=env,
            check=True,
        )
    else:
        # Restore into an empty database; no destructive --clean or DROP.
        subprocess.run(
            [
                binary,
                "--no-owner",
                "--exit-on-error",
                "--single-transaction",
                "--dbname",
                env["PGDATABASE"],
                str(args.file),
            ],
            env=env,
            check=True,
        )
    print(args.command + " completed")


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
