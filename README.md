# 🌍 Global Seismic Trends: Data-Driven Earthquake Insights

USGS API → Pandas + Regex cleaning → MySQL → 30 SQL analytics → Streamlit dashboard.

## 1. Folder structure
```
global_seismic_trends/
├── config.py                # dates, magnitude filter, DB credentials (reads .env)
├── 01_fetch_data.py         # STEP 1  USGS API -> data/raw_earthquakes.csv
├── 02_clean_preprocess.py   # STEP 2  cleaning, regex, derived columns -> data/clean_earthquakes.csv
├── 03_load_mysql.py         # STEP 3  create table + load with SQLAlchemy
├── queries.py               # STEP 4  all 30 SQL queries (python queries.py -> sql/analysis_queries.sql)
├── app.py                   # STEP 5  Streamlit dashboard
├── geo_utils.py             # regex country extraction + continent lookup
├── sql/schema.sql           # table definition (26 features + alert + 13 derived columns)
├── sql/analysis_queries.sql # the 30 queries as a plain .sql deliverable
├── docs/FINDINGS_TEMPLATE.md
├── requirements.txt  .env.example  .gitignore
```

## 2. Setup (once)
```bash
python -m venv venv && source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # then put YOUR MySQL password in .env
```
MySQL **8.0+** is required (queries use window functions, CTEs and JSON_TABLE).

## 3. Run order
```bash
python 01_fetch_data.py        # ~5-10 min, 5+ years of M4.5+ data
python 02_clean_preprocess.py
python 03_load_mysql.py
python queries.py              # writes sql/analysis_queries.sql
streamlit run app.py
```

## 4. How each step works (and why)

### Step 1 - Retrieval
* Loops **month by month** from `START_DATE` to `END_DATE` (default: 1 Jan five years ago → last full month) and calls
  `requests.get(url, params=...)` with `starttime, endtime, minmagnitude, format, orderby, limit`.
* **Why M4.5+?** The API caps a call at 20,000 events; M4.5+ is ≈ 600-700 events/month (complete worldwide). Lower
  thresholds explode into millions of rows. Change `MIN_MAGNITUDE` in `.env` if you wish. If a window ever hits the cap the
  script automatically **splits it in half recursively**, so nothing is silently lost.
* Status codes are checked; failures are retried with exponential back-off (1, 2, 4, 8 s).
* **Why GeoJSON *and* CSV?** The project says "26 features", but no single USGS format contains all of them:
  GeoJSON lacks `magError, depthError, magNst, locationSource, magSource`; CSV lacks `tsunami, sig, types, ids, sources`.
  The script downloads both for each window and **merges on `id`**. `time`/`updated` are converted from milliseconds to datetimes.
### Step 2 - Cleaning
Converts dates and numbers, extracts the country with regex, cleans text, fills missing values, removes invalid rows and duplicate `id` (keeps latest `updated`), and adds derived columns:

### Step 3 - MySQL
`sql/schema.sql` creates `earthquakes` with a primary key on `id` and indexes on time, year/month, country, continent, mag, depth.
`03_load_mysql.py` creates the database if missing, recreates the table (re-runnable) and inserts the DataFrame via `to_sql(chunksize=5000)`.

### Step 4 - The 30 SQL queries
Each query is in `queries.py` with a title, chart type and notes. Techniques used: `GROUP BY/HAVING`, `CASE`, conditional `SUM`,
CTEs, window functions (`LAG`, `MIN/MAX OVER`), `JSON_TABLE` (splitting the comma-separated `types`), haversine distance, subqueries.

| # | Idea |
|---|---|
| 1-5 | ORDER BY/LIMIT, depth/mag averages per continent / `magType` |
| 6-10 | GROUP BY on derived time columns |
| 11-13 | casualty / loss (see caveat below) |
| 14-18 | status, type, `types` (JSON_TABLE), RMS & gap, `nst > :threshold` |
| 19-20 | tsunami per year, alert counts |
| 21 | avg mag per country, last 5 yrs, ≥10 events (avoids one-event outliers) |
| 22 | per country-month: `SUM(Shallow)>0 AND SUM(Deep)>0` |
| 23 | `LAG()` YoY growth - only complete years (12 months) so partial years don't distort it |
| 24 | activity score = 0.5·normalised frequency + 0.5·normalised avg magnitude |
| 25-26 | equator ±5° filter; shallow:deep ratio (countries with 0 deep events excluded - ratio undefined) |
| 27 | AVG(CASE WHEN tsunami=1) − AVG(CASE WHEN tsunami=0) |
| 28 | unreliability = mean(gap/max_gap, rms/max_rms) |
| 29 | `LAG()` over time + haversine ≤ 50 km and ≤ 3600 s |
| 30 | `depth_km > 300` grouped by country/region |

### Step 5 - Streamlit
* **Overview**: sidebar filters (year, magnitude, continent, depth class) → KPIs, world map, monthly trend, day×hour heatmap, histograms, depth vs magnitude, quality box-plots.
* **SQL Insights**: pick any of the 30 questions → shows the SQL, a chart, the table, a CSV download (Q18 has an adjustable `nst` threshold).
* **Methodology**: assumptions and caveats.

## 5. limitation
1. **No casualty / economic-loss field exists in the USGS feed** (needed for Q11-Q13). The code builds *lower-bound proxies* from the
   PAGER `alert` colour using USGS's published bands (deaths: yellow ≥1, orange ≥100, red ≥1000; loss: yellow ≥$1M, orange ≥$100M, red ≥$1B).
   For real numbers, drop `data/impact_data.csv` (`id,deaths,economic_loss_usd`) from EM-DAT or similar - Step 2 will use it automatically.
2. **`alert` and `continent` are not among the 26 listed features** - `alert` comes from GeoJSON, `continent` is derived from country.
3. `alert` is only present for events that have a PAGER assessment, so most rows are `none`.
4. Many ocean events (mid-ocean ridges etc.) have no country → they appear as named regions and continent `Ocean/Other`.
5. Filling missing `gap/rms/...` with the median is what the brief allows, but it slightly flatters Q17/Q28 - say so.
6. All times are UTC.

## 6. Delivering the findings
Run the app, read each query result and fill `docs/FINDINGS_TEMPLATE.md` with **your real numbers** (they depend on the live data).
(>300 km) events clustered at Fiji-Tonga, Banda Sea, Argentina/Bolivia, Japan-Izu-Bonin; tsunami flags almost only for shallow M≥6.5 offshore events.
