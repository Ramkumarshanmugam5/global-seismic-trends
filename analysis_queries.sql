-- Global Seismic Trends - 30 analytical queries (MySQL 8+)
USE earthquake_db;

-- Q01 [Magnitude & Depth] Top 10 strongest earthquakes
SELECT id, `time`, place, country, mag, magType, depth_km
FROM earthquakes
ORDER BY mag DESC
LIMIT 10;

-- Q02 [Magnitude & Depth] Top 10 deepest earthquakes
SELECT id, `time`, place, country, depth_km, mag
FROM earthquakes
ORDER BY depth_km DESC
LIMIT 10;

-- Q03 [Magnitude & Depth] Shallow earthquakes (< 50 km) with magnitude > 7.5
-- NOTE: May legitimately return few/zero rows - M7.5+ events are rare.
SELECT id, `time`, place, country, mag, depth_km
FROM earthquakes
WHERE depth_km < 50 AND mag > 7.5
ORDER BY mag DESC;

-- Q04 [Magnitude & Depth] Average depth per continent
SELECT continent, ROUND(AVG(depth_km), 2) AS avg_depth_km, COUNT(*) AS earthquakes
FROM earthquakes
GROUP BY continent
ORDER BY avg_depth_km DESC;

-- Q05 [Magnitude & Depth] Average magnitude per magnitude type
SELECT magType, ROUND(AVG(mag), 3) AS avg_mag, COUNT(*) AS earthquakes
FROM earthquakes
GROUP BY magType
ORDER BY avg_mag DESC;

-- Q06 [Time Analysis] Year with the most earthquakes
-- NOTE: First row = answer. Edge years may be partial depending on the date range.
SELECT `year`, COUNT(*) AS earthquake_count
FROM earthquakes
GROUP BY `year`
ORDER BY earthquake_count DESC;

-- Q07 [Time Analysis] Month with the highest number of earthquakes
SELECT `month`, COUNT(*) AS earthquake_count
FROM earthquakes
GROUP BY `month`
ORDER BY earthquake_count DESC;

-- Q08 [Time Analysis] Day of week with the most earthquakes
SELECT day_of_week, COUNT(*) AS earthquake_count
FROM earthquakes
GROUP BY day_of_week
ORDER BY earthquake_count DESC;

-- Q09 [Time Analysis] Earthquakes per hour of day (UTC)
SELECT `hour`, COUNT(*) AS earthquake_count
FROM earthquakes
GROUP BY `hour`
ORDER BY `hour`;

-- Q10 [Time Analysis] Most active reporting network
SELECT net, COUNT(*) AS earthquake_count
FROM earthquakes
GROUP BY net
ORDER BY earthquake_count DESC;

-- Q11 [Casualties & Economic Loss] Top 5 places with highest casualties
-- NOTE: USGS has no casualty column: values are PAGER-alert LOWER-BOUND proxies (or real data if data/impact_data.csv exists).
SELECT country, SUM(est_casualties_min) AS est_casualties_min, COUNT(*) AS earthquakes, MAX(mag) AS max_mag
FROM earthquakes
GROUP BY country
ORDER BY est_casualties_min DESC
LIMIT 5;

-- Q12 [Casualties & Economic Loss] Total estimated economic loss per continent
-- NOTE: PAGER-alert lower-bound proxy (see README).
SELECT continent, SUM(est_economic_loss_usd_min) AS est_economic_loss_usd_min
FROM earthquakes
GROUP BY continent
ORDER BY est_economic_loss_usd_min DESC;

-- Q13 [Casualties & Economic Loss] Average economic loss by alert level
SELECT alert, ROUND(AVG(est_economic_loss_usd_min), 0) AS avg_est_economic_loss_usd, COUNT(*) AS earthquakes
FROM earthquakes
GROUP BY alert
ORDER BY FIELD(alert, 'green','yellow','orange','red','none');

-- Q14 [Event Type & Quality Metrics] Reviewed vs automatic earthquakes
SELECT status, COUNT(*) AS earthquake_count
FROM earthquakes
GROUP BY status;

-- Q15 [Event Type & Quality Metrics] Count by earthquake type
SELECT `type`, COUNT(*) AS event_count
FROM earthquakes
GROUP BY `type`
ORDER BY event_count DESC;

-- Q16 [Event Type & Quality Metrics] Number of earthquakes by data type (types)
-- NOTE: `types` is a comma-separated list, so JSON_TABLE splits it into one row per data product.
SELECT jt.data_type, COUNT(*) AS earthquake_count
FROM earthquakes e,
     JSON_TABLE(CONCAT('["', REPLACE(e.`types`, ',', '","'), '"]'),
                '$[*]' COLUMNS (data_type VARCHAR(50) PATH '$')) AS jt
WHERE e.`types` IS NOT NULL AND e.`types` <> ''
GROUP BY jt.data_type
ORDER BY earthquake_count DESC;

-- Q17 [Event Type & Quality Metrics] Average RMS and gap per continent
SELECT continent, ROUND(AVG(rms), 4) AS avg_rms, ROUND(AVG(gap), 2) AS avg_gap
FROM earthquakes
GROUP BY continent
ORDER BY avg_gap DESC;

-- Q18 [Event Type & Quality Metrics] Events with high station coverage (nst > threshold)
SELECT id, `time`, place, country, mag, nst
FROM earthquakes
WHERE nst > 100
ORDER BY nst DESC
LIMIT 500;

-- Q19 [Tsunamis & Alerts] Tsunamis triggered per year
SELECT `year`, SUM(tsunami) AS tsunami_events
FROM earthquakes
GROUP BY `year`
ORDER BY `year`;

-- Q20 [Tsunamis & Alerts] Earthquakes by alert level
SELECT alert, COUNT(*) AS earthquake_count
FROM earthquakes
GROUP BY alert
ORDER BY FIELD(alert, 'green','yellow','orange','red','none');

-- Q21 [Seismic Pattern & Trends] Top 5 countries by average magnitude (past 5 years)
-- NOTE: HAVING >= 10 events avoids one-off outliers.
SELECT country, ROUND(AVG(mag), 3) AS avg_mag, COUNT(*) AS earthquakes
FROM earthquakes
WHERE `time` >= DATE_SUB((SELECT MAX(`time`) FROM earthquakes), INTERVAL 5 YEAR)
  AND country <> 'Unknown'
GROUP BY country
HAVING COUNT(*) >= 10
ORDER BY avg_mag DESC
LIMIT 5;

-- Q22 [Seismic Pattern & Trends] Countries with both shallow and deep earthquakes in the same month
-- NOTE: Shallow < 70 km, Deep > 300 km.
SELECT country, `year`, `month`,
       SUM(depth_category = 'Shallow') AS shallow_count,
       SUM(depth_category = 'Deep')    AS deep_count
FROM earthquakes
WHERE country <> 'Unknown'
GROUP BY country, `year`, `month`
HAVING shallow_count > 0 AND deep_count > 0
ORDER BY `year`, `month`, country;

-- Q23 [Seismic Pattern & Trends] Year-over-year growth rate of global earthquakes
-- NOTE: Partial years are excluded to keep growth rates fair.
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
ORDER BY `year`;

-- Q24 [Seismic Pattern & Trends] 3 most seismically active regions (frequency + average magnitude)
-- NOTE: Score = 50% min-max normalised frequency + 50% min-max normalised average magnitude.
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
LIMIT 3;

-- Q25 [Depth, Location & Distance] Average depth per country within +/-5 degrees latitude of the equator
SELECT country, ROUND(AVG(depth_km), 2) AS avg_depth_km, COUNT(*) AS earthquakes
FROM earthquakes
WHERE latitude BETWEEN -5 AND 5 AND country <> 'Unknown'
GROUP BY country
ORDER BY avg_depth_km DESC;

-- Q26 [Depth, Location & Distance] Countries with the highest shallow-to-deep ratio
-- NOTE: Countries with zero deep events (infinite ratio) are excluded.
SELECT country,
       SUM(depth_category = 'Shallow') AS shallow_count,
       SUM(depth_category = 'Deep')    AS deep_count,
       ROUND(SUM(depth_category = 'Shallow') / SUM(depth_category = 'Deep'), 2) AS shallow_to_deep_ratio
FROM earthquakes
WHERE country <> 'Unknown'
GROUP BY country
HAVING deep_count > 0 AND shallow_count >= 10
ORDER BY shallow_to_deep_ratio DESC
LIMIT 15;

-- Q27 [Depth, Location & Distance] Average magnitude difference: tsunami vs non-tsunami events
SELECT ROUND(AVG(CASE WHEN tsunami = 1 THEN mag END), 3) AS avg_mag_tsunami,
       ROUND(AVG(CASE WHEN tsunami = 0 THEN mag END), 3) AS avg_mag_no_tsunami,
       ROUND(AVG(CASE WHEN tsunami = 1 THEN mag END) - AVG(CASE WHEN tsunami = 0 THEN mag END), 3) AS magnitude_difference,
       SUM(tsunami = 1) AS tsunami_events
FROM earthquakes;

-- Q28 [Depth, Location & Distance] Events with the lowest data reliability (highest gap & rms)
-- NOTE: Score = mean of gap and rms, each divided by its dataset maximum (0 = best, 1 = worst).
SELECT id, `time`, place, mag, gap, rms,
       ROUND((gap / (SELECT MAX(gap) FROM earthquakes) + rms / (SELECT MAX(rms) FROM earthquakes)) / 2, 4) AS unreliability_score
FROM earthquakes
ORDER BY unreliability_score DESC
LIMIT 25;

-- Q29 [Depth, Location & Distance] Consecutive earthquakes within 50 km and 1 hour
-- NOTE: Haversine distance on consecutive rows ordered by time (LAG window function).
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
ORDER BY prev_time;

-- Q30 [Depth, Location & Distance] Regions with the highest frequency of deep-focus earthquakes (> 300 km)
SELECT country AS region, COUNT(*) AS deep_focus_count, ROUND(AVG(depth_km), 1) AS avg_depth_km, MAX(mag) AS max_mag
FROM earthquakes
WHERE depth_km > 300
GROUP BY country
ORDER BY deep_focus_count DESC
LIMIT 10;
