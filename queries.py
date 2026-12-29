from textwrap import dedent

from config import SQL_DIR

_ALERT_ORDER = "FIELD(alert, 'green','yellow','orange','red','none')"


def Q(qid, category, title, sql, chart=("table",), params=None, note=""):
    return dict(id=qid, category=category, title=title, sql=dedent(sql).strip(), chart=chart,
                params=params or {}, note=note)


C1, C2, C3, C4, C5, C6, C7 = (
    "Magnitude & Depth", "Time Analysis", "Casualties & Economic Loss", "Event Type & Quality Metrics",
    "Tsunamis & Alerts", "Seismic Pattern & Trends", "Depth, Location & Distance",
)

QUERIES = [
    Q(1, C1, "Top 10 strongest earthquakes", """
        SELECT id, `time`, place, country, mag, magType, depth_km
        FROM earthquakes
        ORDER BY mag DESC
        LIMIT 10;""", ("bar", "place", "mag")),
    Q(2, C1, "Top 10 deepest earthquakes", """
        SELECT id, `time`, place, country, depth_km, mag
        FROM earthquakes
        ORDER BY depth_km DESC
        LIMIT 10;""", ("bar", "place", "depth_km")),
    Q(3, C1, "Shallow earthquakes (< 50 km) with magnitude > 7.5", """
        SELECT id, `time`, place, country, mag, depth_km
        FROM earthquakes
        WHERE depth_km < 50 AND mag > 7.5
        ORDER BY mag DESC;""", ("table",), note="May legitimately return few/zero rows - M7.5+ events are rare."),
    Q(4, C1, "Average depth per continent", """
        SELECT continent, ROUND(AVG(depth_km), 2) AS avg_depth_km, COUNT(*) AS earthquakes
        FROM earthquakes
        GROUP BY continent
        ORDER BY avg_depth_km DESC;""", ("bar", "continent", "avg_depth_km")),
    Q(5, C1, "Average magnitude per magnitude type", """
        SELECT magType, ROUND(AVG(mag), 3) AS avg_mag, COUNT(*) AS earthquakes
        FROM earthquakes
        GROUP BY magType
        ORDER BY avg_mag DESC;""", ("bar", "magType", "avg_mag")),
    Q(6, C2, "Year with the most earthquakes", """
        SELECT `year`, COUNT(*) AS earthquake_count
        FROM earthquakes
        GROUP BY `year`
        ORDER BY earthquake_count DESC;""", ("bar", "year", "earthquake_count"),
      note="First row = answer. Edge years may be partial depending on the date range."),
    Q(7, C2, "Month with the highest number of earthquakes", """
        SELECT `month`, COUNT(*) AS earthquake_count
        FROM earthquakes
        GROUP BY `month`
        ORDER BY earthquake_count DESC;""", ("bar", "month", "earthquake_count")),
    Q(8, C2, "Day of week with the most earthquakes", """
        SELECT day_of_week, COUNT(*) AS earthquake_count
        FROM earthquakes
        GROUP BY day_of_week
        ORDER BY earthquake_count DESC;""", ("bar", "day_of_week", "earthquake_count")),
    Q(9, C2, "Earthquakes per hour of day (UTC)", """
        SELECT `hour`, COUNT(*) AS earthquake_count
        FROM earthquakes
        GROUP BY `hour`
        ORDER BY `hour`;""", ("line", "hour", "earthquake_count")),
    Q(10, C2, "Most active reporting network", """
        SELECT net, COUNT(*) AS earthquake_count
        FROM earthquakes
        GROUP BY net
        ORDER BY earthquake_count DESC;""", ("bar", "net", "earthquake_count")),
    Q(11, C3, "Top 5 places with highest casualties", """
        SELECT country, SUM(est_casualties_min) AS est_casualties_min, COUNT(*) AS earthquakes, MAX(mag) AS max_mag
        FROM earthquakes
        GROUP BY country
        ORDER BY est_casualties_min DESC
        LIMIT 5;""", ("bar", "country", "est_casualties_min"),
      note="USGS has no casualty column: values are PAGER-alert LOWER-BOUND proxies (or real data if data/impact_data.csv exists)."),
    Q(12, C3, "Total estimated economic loss per continent", """
        SELECT continent, SUM(est_economic_loss_usd_min) AS est_economic_loss_usd_min
        FROM earthquakes
        GROUP BY continent
        ORDER BY est_economic_loss_usd_min DESC;""", ("bar", "continent", "est_economic_loss_usd_min"),
      note="PAGER-alert lower-bound proxy (see README)."),
    Q(13, C3, "Average economic loss by alert level", f"""
        SELECT alert, ROUND(AVG(est_economic_loss_usd_min), 0) AS avg_est_economic_loss_usd, COUNT(*) AS earthquakes
        FROM earthquakes
        GROUP BY alert
        ORDER BY {_ALERT_ORDER};""", ("bar", "alert", "avg_est_economic_loss_usd")),
    Q(14, C4, "Reviewed vs automatic earthquakes", """
        SELECT status, COUNT(*) AS earthquake_count
        FROM earthquakes
        GROUP BY status;""", ("pie", "status", "earthquake_count")),
    Q(15, C4, "Count by earthquake type", """
        SELECT `type`, COUNT(*) AS event_count
        FROM earthquakes
        GROUP BY `type`
        ORDER BY event_count DESC;""", ("bar", "type", "event_count")),
    Q(16, C4, "Number of earthquakes by data type (types)", """
        SELECT jt.data_type, COUNT(*) AS earthquake_count
        FROM earthquakes e,
             JSON_TABLE(CONCAT('["', REPLACE(e.`types`, ',', '","'), '"]'),
                        '$[*]' COLUMNS (data_type VARCHAR(50) PATH '$')) AS jt
        WHERE e.`types` IS NOT NULL AND e.`types` <> ''
        GROUP BY jt.data_type
        ORDER BY earthquake_count DESC;""", ("bar", "data_type", "earthquake_count"),
      note="`types` is a comma-separated list, so JSON_TABLE splits it into one row per data product."),
    Q(17, C4, "Average RMS and gap per continent", """
        SELECT continent, ROUND(AVG(rms), 4) AS avg_rms, ROUND(AVG(gap), 2) AS avg_gap
        FROM earthquakes
        GROUP BY continent
        ORDER BY avg_gap DESC;""", ("bar", "continent", "avg_gap")),
    Q(18, C4, "Events with high station coverage (nst > threshold)", """
        SELECT id, `time`, place, country, mag, nst
        FROM earthquakes
        WHERE nst > :nst_threshold
        ORDER BY nst DESC
        LIMIT 500;""", ("table",), params={"nst_threshold": 100}),
    Q(19, C5, "Tsunamis triggered per year", """
        SELECT `year`, SUM(tsunami) AS tsunami_events
        FROM earthquakes
        GROUP BY `year`
        ORDER BY `year`;""", ("bar", "year", "tsunami_events")),
    Q(20, C5, "Earthquakes by alert level", f"""
        SELECT alert, COUNT(*) AS earthquake_count
        FROM earthquakes
        GROUP BY alert
        ORDER BY {_ALERT_ORDER};""", ("bar", "alert", "earthquake_count")),
    Q(21, C6, "Top 5 countries by average magnitude (past 5 years)", """
        SELECT country, ROUND(AVG(mag), 3) AS avg_mag, COUNT(*) AS earthquakes
        FROM earthquakes
        WHERE `time` >= DATE_SUB((SELECT MAX(`time`) FROM earthquakes), INTERVAL 5 YEAR)
          AND country <> 'Unknown'
        GROUP BY country
        HAVING COUNT(*) >= 10
        ORDER BY avg_mag DESC
        LIMIT 5;""", ("bar", "country", "avg_mag"), note="HAVING >= 10 events avoids one-off outliers."),
    Q(22, C6, "Countries with both shallow and deep earthquakes in the same month", """
        SELECT country, `year`, `month`,
               SUM(depth_category = 'Shallow') AS shallow_count,
               SUM(depth_category = 'Deep')    AS deep_count
        FROM earthquakes
        WHERE country <> 'Unknown'
        GROUP BY country, `year`, `month`
        HAVING shallow_count > 0 AND deep_count > 0
        ORDER BY `year`, `month`, country;""", ("table",), note="Shallow < 70 km, Deep > 300 km."),
    Q(23, C6, "Year-over-year growth rate of global earthquakes", """
        WITH yearly AS (
            SELECT `year`, COUNT(*) AS cnt
            FROM earthquakes
            GROUP BY `year`
            HAVING COUNT(DISTINCT `month`) = 12          -- complete years only
        )
        SELECT `year`, cnt AS earthquake_count,
               LAG(cnt) OVER (ORDER BY `year`) AS prev_year_count,
               ROUND((cnt - LAG(cnt) OVER (ORDER BY `year`)) / LAG(cnt) OVER (ORDER BY `year`) * 100, 2) AS yoy_growth_pct
        FROM yearly
        ORDER BY `year`;""", ("bar", "year", "yoy_growth_pct"), note="Partial years are excluded to keep growth rates fair."),
    Q(24, C6, "3 most seismically active regions (frequency + average magnitude)", """
        WITH r AS (
            SELECT country AS region, COUNT(*) AS cnt, AVG(mag) AS avg_mag
            FROM earthquakes
            WHERE country <> 'Unknown'
            GROUP BY country
            HAVING COUNT(*) >= 20
        ), s AS (
            SELECT region, cnt, avg_mag,
                   (cnt - MIN(cnt) OVER ())         / NULLIF(MAX(cnt) OVER ()     - MIN(cnt) OVER (), 0)     AS cnt_norm,
                   (avg_mag - MIN(avg_mag) OVER ()) / NULLIF(MAX(avg_mag) OVER () - MIN(avg_mag) OVER (), 0) AS mag_norm
            FROM r
        )
        SELECT region, cnt AS earthquakes, ROUND(avg_mag, 3) AS avg_mag,
               ROUND(0.5 * cnt_norm + 0.5 * mag_norm, 4) AS activity_score
        FROM s
        ORDER BY activity_score DESC
        LIMIT 3;""", ("bar", "region", "activity_score"),
      note="Score = 50% min-max normalised frequency + 50% min-max normalised average magnitude."),
    Q(25, C7, "Average depth per country within +/-5 degrees latitude of the equator", """
        SELECT country, ROUND(AVG(depth_km), 2) AS avg_depth_km, COUNT(*) AS earthquakes
        FROM earthquakes
        WHERE latitude BETWEEN -5 AND 5 AND country <> 'Unknown'
        GROUP BY country
        ORDER BY avg_depth_km DESC;""", ("bar", "country", "avg_depth_km")),
    Q(26, C7, "Countries with the highest shallow-to-deep ratio", """
        SELECT country,
               SUM(depth_category = 'Shallow') AS shallow_count,
               SUM(depth_category = 'Deep')    AS deep_count,
               ROUND(SUM(depth_category = 'Shallow') / SUM(depth_category = 'Deep'), 2) AS shallow_to_deep_ratio
        FROM earthquakes
        WHERE country <> 'Unknown'
        GROUP BY country
        HAVING deep_count > 0 AND shallow_count >= 10
        ORDER BY shallow_to_deep_ratio DESC
        LIMIT 15;""", ("bar", "country", "shallow_to_deep_ratio"),
      note="Countries with zero deep events (infinite ratio) are excluded."),
    Q(27, C7, "Average magnitude difference: tsunami vs non-tsunami events", """
        SELECT ROUND(AVG(CASE WHEN tsunami = 1 THEN mag END), 3) AS avg_mag_tsunami,
               ROUND(AVG(CASE WHEN tsunami = 0 THEN mag END), 3) AS avg_mag_no_tsunami,
               ROUND(AVG(CASE WHEN tsunami = 1 THEN mag END) - AVG(CASE WHEN tsunami = 0 THEN mag END), 3) AS magnitude_difference,
               SUM(tsunami = 1) AS tsunami_events
        FROM earthquakes;"""),
    Q(28, C7, "Events with the lowest data reliability (highest gap & rms)", """
        SELECT id, `time`, place, mag, gap, rms,
               ROUND((gap / (SELECT MAX(gap) FROM earthquakes) + rms / (SELECT MAX(rms) FROM earthquakes)) / 2, 4) AS unreliability_score
        FROM earthquakes
        ORDER BY unreliability_score DESC
        LIMIT 25;""", ("table",), note="Score = mean of gap and rms, each divided by its dataset maximum (0 = best, 1 = worst)."),
    Q(29, C7, "Consecutive earthquakes within 50 km and 1 hour", """
        WITH ordered AS (
            SELECT id, `time`, latitude, longitude, mag, place,
                   LAG(id)        OVER w AS prev_id,
                   LAG(`time`)    OVER w AS prev_time,
                   LAG(latitude)  OVER w AS prev_lat,
                   LAG(longitude) OVER w AS prev_lon,
                   LAG(place)     OVER w AS prev_place
            FROM earthquakes
            WINDOW w AS (ORDER BY `time`, id)
        ), pairs AS (
            SELECT prev_id, id AS next_id, prev_place, place AS next_place, prev_time, `time` AS next_time,
                   TIMESTAMPDIFF(MINUTE, prev_time, `time`) AS minutes_apart,
                   6371 * 2 * ASIN(LEAST(1, SQRT(
                       POW(SIN(RADIANS(latitude - prev_lat) / 2), 2) +
                       COS(RADIANS(prev_lat)) * COS(RADIANS(latitude)) *
                       POW(SIN(RADIANS(longitude - prev_lon) / 2), 2)))) AS distance_km
            FROM ordered
            WHERE prev_id IS NOT NULL AND TIMESTAMPDIFF(SECOND, prev_time, `time`) <= 3600
        )
        SELECT prev_id, next_id, prev_place, next_place, prev_time, next_time, minutes_apart,
               ROUND(distance_km, 2) AS distance_km
        FROM pairs
        WHERE distance_km <= 50
        ORDER BY prev_time;""", ("table",), note="Haversine distance on consecutive rows ordered by time (LAG window function)."),
    Q(30, C7, "Regions with the highest frequency of deep-focus earthquakes (> 300 km)", """
        SELECT country AS region, COUNT(*) AS deep_focus_count, ROUND(AVG(depth_km), 1) AS avg_depth_km, MAX(mag) AS max_mag
        FROM earthquakes
        WHERE depth_km > 300
        GROUP BY country
        ORDER BY deep_focus_count DESC
        LIMIT 10;""", ("bar", "region", "deep_focus_count")),
]
CATEGORIES = list(dict.fromkeys(q["category"] for q in QUERIES))


def export_sql_file():
    lines = ["-- Global Seismic Trends - 30 analytical queries (MySQL 8+)", "USE earthquake_db;", ""]
    for q in QUERIES:
        sql = q["sql"]
        for k, v in q["params"].items():
            sql = sql.replace(f":{k}", str(v))
        lines += [f"-- Q{q['id']:02d} [{q['category']}] {q['title']}"]
        if q["note"]:
            lines.append(f"-- NOTE: {q['note']}")
        lines += [sql, ""]
    out = SQL_DIR / "analysis_queries.sql"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    export_sql_file()
