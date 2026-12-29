import logging

import pandas as pd
from sqlalchemy import create_engine, text

from config import CLEAN_CSV, DB_NAME, DB_URL, DB_URL_SERVER, SQL_DIR

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("load")


def main():
    with create_engine(DB_URL_SERVER).begin() as conn:
        conn.execute(text(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` CHARACTER SET utf8mb4"))
    engine = create_engine(DB_URL, pool_pre_ping=True)

    schema = (SQL_DIR / "schema.sql").read_text(encoding="utf-8")
    statements = [s.strip() for s in schema.split(";") if s.strip()]
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))
    log.info("Table `earthquakes` created")

    df = pd.read_csv(CLEAN_CSV, parse_dates=["time", "updated"], date_format="ISO8601", keep_default_na=False, na_values=[""])
    df["alert"] = df["alert"].fillna("none")
    with engine.connect() as conn:
        cols = [r[0] for r in conn.execute(text(
            "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = :db AND TABLE_NAME = 'earthquakes' ORDER BY ORDINAL_POSITION"), {"db": DB_NAME})]
    df = df[cols]
    df = df.astype(object).where(df.notna(), None)
    df.to_sql("earthquakes", engine, if_exists="append", index=False, chunksize=5000, method="multi")

    with engine.connect() as conn:
        n = conn.execute(text("SELECT COUNT(*) FROM earthquakes")).scalar()
        rng = conn.execute(text("SELECT MIN(`time`), MAX(`time`) FROM earthquakes")).one()
    log.info("Inserted %d rows (%s -> %s)", n, rng[0], rng[1])


if __name__ == "__main__":
    main()
