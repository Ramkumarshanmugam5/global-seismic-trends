import io
import logging
import time
from datetime import date, datetime, timedelta

import pandas as pd
import requests

from config import END_DATE, MAX_ROWS, MIN_MAGNITUDE, RAW_CSV, START_DATE, USGS_URL

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("fetch")
session = requests.Session()
session.headers.update({"User-Agent": "global-seismic-trends-project/1.0"})

CSV_EXTRA_COLS = ["magError", "depthError", "magNst", "locationSource", "magSource"]
FINAL_COLS = [
    "id", "time", "updated", "latitude", "longitude", "depth_km", "mag", "magType", "place",
    "status", "tsunami", "sig", "net", "nst", "dmin", "rms", "gap", "magError", "depthError",
    "magNst", "locationSource", "magSource", "types", "ids", "sources", "type", "alert",
]


def api_get(params: dict, retries: int = 5):
    """GET with status-code checking and exponential back-off. Returns Response or None (204)."""
    for attempt in range(retries):
        try:
            resp = session.get(USGS_URL, params=params, timeout=90)
            if resp.status_code == 200:
                return resp
            if resp.status_code == 204:          # no content
                return None
            log.warning("HTTP %s (attempt %d/%d): %s", resp.status_code, attempt + 1, retries, resp.text[:150])
        except requests.RequestException as exc:
            log.warning("Request error (attempt %d/%d): %s", attempt + 1, retries, exc)
        time.sleep(2 ** attempt)
    raise RuntimeError(f"USGS API failed after {retries} attempts for params={params}")


def parse_feature(feat: dict) -> dict:
    """Flatten one GeoJSON feature: properties + geometry (lon, lat, depth)."""
    p = feat["properties"]
    lon, lat, depth = (list(feat["geometry"]["coordinates"]) + [None] * 3)[:3]
    return {
        "id": feat["id"], "time": p.get("time"), "updated": p.get("updated"),
        "latitude": lat, "longitude": lon, "depth_km": depth,
        "mag": p.get("mag"), "magType": p.get("magType"), "place": p.get("place"),
        "status": p.get("status"), "tsunami": p.get("tsunami"), "sig": p.get("sig"),
        "net": p.get("net"), "nst": p.get("nst"), "dmin": p.get("dmin"), "rms": p.get("rms"),
        "gap": p.get("gap"), "types": p.get("types"), "ids": p.get("ids"),
        "sources": p.get("sources"), "type": p.get("type"), "alert": p.get("alert"),
    }


def fetch_window(start: datetime, end: datetime):
    """Return (geojson_rows, csv_df) for [start, end]; split recursively if the limit is hit."""
    base = {
        "starttime": start.isoformat(), "endtime": end.isoformat(),
        "minmagnitude": MIN_MAGNITUDE, "orderby": "time-asc", "limit": MAX_ROWS,
    }
    r = api_get({**base, "format": "geojson"})
    rows = [parse_feature(f) for f in r.json()["features"]] if r is not None else []

    if len(rows) >= MAX_ROWS and (end - start) > timedelta(hours=1):
        mid = start + (end - start) / 2
        log.info("   window %s -> %s hit the %d limit; splitting", start, end, MAX_ROWS)
        g1, c1 = fetch_window(start, mid)
        g2, c2 = fetch_window(mid, end)
        return g1 + g2, pd.concat([c1, c2], ignore_index=True)

    r_csv = api_get({**base, "format": "csv"})
    csv_df = pd.read_csv(io.StringIO(r_csv.text)) if r_csv is not None and r_csv.text.strip() else pd.DataFrame()
    return rows, csv_df


def month_windows(start: date, end: date):
    """Yield (window_start, window_end) datetimes, one per calendar month."""
    y, m = start.year, start.month
    hard_end = datetime(end.year, end.month, end.day) + timedelta(days=1)
    while date(y, m, 1) <= end:
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        w_start = max(datetime(y, m, 1), datetime(start.year, start.month, start.day))
        yield w_start, min(datetime(ny, nm, 1), hard_end)
        y, m = ny, nm


def main():
    log.info("Fetching M%.1f+ earthquakes from %s to %s", MIN_MAGNITUDE, START_DATE, END_DATE)
    all_rows, csv_parts = [], []
    for w_start, w_end in month_windows(START_DATE, END_DATE):
        rows, csv_df = fetch_window(w_start, w_end)
        all_rows.extend(rows)
        csv_parts.append(csv_df)
        log.info("%s -> %6d events", w_start.strftime("%Y-%m"), len(rows))
        time.sleep(0.3)                          # be polite to the API

    geo = pd.DataFrame(all_rows)
    if geo.empty:
        raise SystemExit("No data returned - check dates / network.")
    geo["time"] = pd.to_datetime(geo["time"], unit="ms", utc=True)         # ms -> datetime
    geo["updated"] = pd.to_datetime(geo["updated"], unit="ms", utc=True)

    csv_all = pd.concat([c for c in csv_parts if not c.empty], ignore_index=True) if any(
        not c.empty for c in csv_parts) else pd.DataFrame(columns=["id"])
    for col in CSV_EXTRA_COLS:
        if col not in csv_all.columns:
            csv_all[col] = pd.NA
    csv_all = csv_all[["id"] + CSV_EXTRA_COLS].drop_duplicates("id")

    df = geo.drop_duplicates("id").merge(csv_all, on="id", how="left")
    df = df[FINAL_COLS].sort_values("time").reset_index(drop=True)

    df.to_csv(RAW_CSV, index=False)
    log.info("Saved %s", RAW_CSV)
    print("\nShape :", df.shape)
    print("\nSample:\n", df.head())
    print("\nDtypes:\n", df.dtypes)


if __name__ == "__main__":
    main()
