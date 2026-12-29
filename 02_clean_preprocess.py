import logging

import numpy as np
import pandas as pd

from config import CLEAN_CSV, IMPACT_CSV, RAW_CSV
from geo_utils import assign_continent, extract_country

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("clean")

NUMERIC_COLS = ["mag", "depth_km", "nst", "dmin", "rms", "gap", "magError", "depthError", "magNst", "sig",
                "latitude", "longitude", "tsunami"]
MEDIAN_FILL = ["dmin", "rms", "gap", "magError", "depthError"]   # quality metrics -> median
ZERO_FILL = ["nst", "magNst", "sig", "tsunami"]                   # counts/flags    -> 0
STRING_COLS = ["magType", "status", "type", "net", "locationSource", "magSource"]
COMMA_LIST_COLS = ["types", "ids", "sources"]
PAGER_DEATHS_MIN = {"green": 0, "yellow": 1, "orange": 100, "red": 1000}
PAGER_LOSS_MIN_USD = {"green": 0, "yellow": 1_000_000, "orange": 100_000_000, "red": 1_000_000_000}


def clean_comma_list(s: pd.Series) -> pd.Series:
    """',us1,us2,' -> 'us1,us2' (regex: drop spaces + leading/trailing commas)."""
    s = s.astype("string").str.replace(r"\s+", "", regex=True).str.replace(r"^,+|,+$", "", regex=True)
    return s.fillna("")


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [c.strip() for c in df.columns]
    n0 = len(df)

    for c in ("time", "updated"):
        df[c] = pd.to_datetime(df[c], utc=True, format="ISO8601", errors="coerce").dt.tz_localize(None)   # naive UTC

    for c in NUMERIC_COLS:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    df = df.dropna(subset=["id", "time", "mag", "latitude", "longitude", "depth_km"])
    df = df.sort_values("updated", ascending=False).drop_duplicates("id", keep="first")   # keep latest revision
    df = df[df["latitude"].between(-90, 90) & df["longitude"].between(-180, 180)]
    log.info("Dropped %d invalid/duplicate rows", n0 - len(df))

    for c in STRING_COLS:
        df[c] = df[c].astype("string").str.strip().str.lower().fillna("unknown")
    for c in COMMA_LIST_COLS:
        df[c] = clean_comma_list(df[c])
    df["place"] = df["place"].astype("string").str.strip().fillna("Unknown")
    df["alert"] = df["alert"].astype("string").str.strip().str.lower().fillna("none")
    for c in MEDIAN_FILL:
        df[c] = df[c].fillna(df[c].median())
    for c in ZERO_FILL:
        df[c] = df[c].fillna(0)
    df[["nst", "magNst", "sig", "tsunami"]] = df[["nst", "magNst", "sig", "tsunami"]].astype(int)
    df["country"] = df["place"].map(extract_country)
    df["continent"] = assign_continent(df["country"], df["latitude"])
    df["year"] = df["time"].dt.year
    df["month"] = df["time"].dt.month
    df["day"] = df["time"].dt.day
    df["day_of_week"] = df["time"].dt.day_name()
    df["hour"] = df["time"].dt.hour
    d, m = df["depth_km"], df["mag"]
    df["depth_category"] = np.select([d < 70, d <= 300], ["Shallow", "Intermediate"], default="Deep")
    df["mag_category"] = np.select([m < 5, m < 6, m < 7, m < 8], ["Light", "Moderate", "Strong", "Major"], default="Great")
    df["is_strong"] = (m >= 6.0).astype(int)
    df["is_destructive"] = (m >= 7.0).astype(int)
    df["est_casualties_min"] = df["alert"].map(PAGER_DEATHS_MIN).fillna(0).astype("int64")
    df["est_economic_loss_usd_min"] = df["alert"].map(PAGER_LOSS_MIN_USD).fillna(0).astype("int64")
    if IMPACT_CSV.exists():                       
        imp = pd.read_csv(IMPACT_CSV)
        imp = imp.rename(columns={"deaths": "_d", "economic_loss_usd": "_l"})
        df = df.merge(imp[["id", "_d", "_l"]], on="id", how="left")
        df["est_casualties_min"] = df["_d"].fillna(df["est_casualties_min"]).astype("int64")
        df["est_economic_loss_usd_min"] = df["_l"].fillna(df["est_economic_loss_usd_min"]).astype("int64")
        df = df.drop(columns=["_d", "_l"])
        log.info("Merged real impact data from %s", IMPACT_CSV.name)

    return df.sort_values("time").reset_index(drop=True)


def main():
    raw = pd.read_csv(RAW_CSV)
    log.info("Loaded raw data %s", raw.shape)
    out = clean(raw)
    out.to_csv(CLEAN_CSV, index=False)
    log.info("Saved %s  shape=%s", CLEAN_CSV, out.shape)
    print(out.dtypes)
    print("\nMissing values after cleaning:\n", out.isna().sum()[lambda s: s > 0])
    print("\nTop countries:\n", out["country"].value_counts().head(10))
    print("\nContinents:\n", out["continent"].value_counts())
    print("\nUnknown-country rows:", (out["country"] == "Unknown").sum())


if __name__ == "__main__":
    main()
