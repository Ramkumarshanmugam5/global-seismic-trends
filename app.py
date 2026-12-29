import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine, text

from config import DB_URL
from queries import CATEGORIES, QUERIES

st.set_page_config(page_title="Global Seismic Trends", page_icon="🌍", layout="wide")

@st.cache_resource
def get_engine():
    return create_engine(DB_URL, pool_pre_ping=True)

@st.cache_data(ttl=600, show_spinner="Running SQL query ...")
def run_sql(sql: str, params: tuple = ()) -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=dict(params))

@st.cache_data(ttl=600, show_spinner="Loading earthquakes from MySQL ...")
def load_events() -> pd.DataFrame:
    return run_sql(
        "SELECT id, `time`, latitude, longitude, depth_km, mag, magType, place, status, tsunami, sig, net, "
        "nst, rms, gap, alert, `year`, `month`, day_of_week, `hour`, depth_category, mag_category, country, continent "
        "FROM earthquakes")

def draw_chart(df: pd.DataFrame, spec: tuple):
    kind = spec[0]
    if kind == "table" or df.empty:
        return
    x, y = spec[1], spec[2]    
    if x == "place": df = df.assign(place=[f"{i}. {p}" for i, p in enumerate(df["place"], 1)])
    if kind == "bar":
        fig = px.bar(df, x=x, y=y, text_auto=".3s", color=y, color_continuous_scale="YlOrRd")
        fig.update_layout(coloraxis_showscale=False)
    elif kind == "line":
        fig = px.line(df, x=x, y=y, markers=True)
    else:
        fig = px.pie(df, names=x, values=y, hole=0.4)
    fig.update_layout(margin=dict(l=10, r=10, t=30, b=10), height=420)
    st.plotly_chart(fig, width="stretch")


def page_overview():
    st.title("🌍 Global Seismic Trends - Overview")
    try:
        df = load_events()
    except Exception as exc:
        st.error(f"Could not read MySQL: {exc}\n\nRun steps 1-3 first and check your .env file.")
        return

    st.sidebar.subheader("Filters")
    y0, y1 = int(df["year"].min()), int(df["year"].max())
    years = st.sidebar.slider("Year", y0, y1, (y0, y1)) if y0 < y1 else (y0, y1)
    mags = st.sidebar.slider("Magnitude", float(df["mag"].min()), float(df["mag"].max()),
                             (float(df["mag"].min()), float(df["mag"].max())), 0.1)
    conts = st.sidebar.multiselect("Continent", sorted(df["continent"].unique()), default=sorted(df["continent"].unique()))
    depths = st.sidebar.multiselect("Depth category", ["Shallow", "Intermediate", "Deep"], default=["Shallow", "Intermediate", "Deep"])

    f = df[df["year"].between(*years) & df["mag"].between(*mags) & df["continent"].isin(conts) & df["depth_category"].isin(depths)]
    if f.empty:
        st.warning("No earthquakes match the current filters.")
        return

    k = st.columns(5)
    k[0].metric("Earthquakes", f"{len(f):,}")
    k[1].metric("Max magnitude", f"{f['mag'].max():.1f}")
    k[2].metric("Avg depth (km)", f"{f['depth_km'].mean():.1f}")
    k[3].metric("Tsunami-flagged", f"{int(f['tsunami'].sum()):,}")
    k[4].metric("Countries / regions", f"{f['country'].nunique():,}")

    t1, t2, t3, t4 = st.tabs(["🗺️ Map", "⏱️ Time", "📊 Magnitude & Depth", "🛰️ Quality & Tsunami"])
    with t1:
        s = f.sample(min(len(f), 15000), random_state=1)
        fig = px.scatter_geo(s, lat="latitude", lon="longitude", color="mag", size="mag", size_max=9,
                             hover_name="place", hover_data={"depth_km": ":.1f", "time": True, "latitude": False, "longitude": False},
                             color_continuous_scale="YlOrRd", projection="natural earth")
        fig.update_layout(height=600, margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, width="stretch")
        top = f["country"].value_counts().head(15).rename_axis("country").reset_index(name="earthquakes")
        st.plotly_chart(px.bar(top, x="earthquakes", y="country", orientation="h", title="Top 15 countries / regions by event count")
                        .update_yaxes(autorange="reversed"), width="stretch")
    with t2:
        m = f.groupby(["year", "month"]).size().reset_index(name="earthquakes")
        m["date"] = pd.to_datetime(dict(year=m["year"], month=m["month"], day=1))
        st.plotly_chart(px.line(m, x="date", y="earthquakes", markers=True, title="Monthly earthquake count"), width="stretch")
        c1, c2 = st.columns(2)
        order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        piv = f.pivot_table(index="day_of_week", columns="hour", values="id", aggfunc="count", fill_value=0).reindex(order)
        c1.plotly_chart(px.imshow(piv, aspect="auto", color_continuous_scale="YlOrRd", title="Day of week x hour (UTC)"), width="stretch")
        y = f.groupby("year").size().reset_index(name="earthquakes")
        c2.plotly_chart(px.bar(y, x="year", y="earthquakes", title="Earthquakes per year", text_auto=True), width="stretch")
    with t3:
        c1, c2 = st.columns(2)
        c1.plotly_chart(px.histogram(f, x="mag", nbins=40, title="Magnitude distribution"), width="stretch")
        c2.plotly_chart(px.histogram(f, x="depth_km", nbins=50, title="Depth distribution (km)"), width="stretch")
        samp = f.sample(min(len(f), 6000), random_state=2)
        st.plotly_chart(px.scatter(samp, x="mag", y="depth_km", color="continent", opacity=0.6, title="Magnitude vs depth")
                        .update_yaxes(autorange="reversed"), width="stretch")
        cc = f.groupby("continent")["depth_km"].mean().reset_index()
        st.plotly_chart(px.bar(cc, x="continent", y="depth_km", title="Average depth by continent"), width="stretch")
    with t4:
        c1, c2 = st.columns(2)
        c1.plotly_chart(px.pie(f, names="status", title="Reviewed vs automatic", hole=0.4), width="stretch")
        ty = f.groupby("year")["tsunami"].sum().reset_index()
        c2.plotly_chart(px.bar(ty, x="year", y="tsunami", title="Tsunami-flagged events per year"), width="stretch")
        c3, c4 = st.columns(2)
        c3.plotly_chart(px.box(f, x="continent", y="gap", title="Azimuthal gap by continent"), width="stretch")
        c4.plotly_chart(px.box(f, x="continent", y="rms", title="RMS by continent"), width="stretch")


def page_sql():
    st.title("🧮 SQL Insights - all 30 analytical questions")
    cat = st.sidebar.selectbox("Category", CATEGORIES)
    qs = [q for q in QUERIES if q["category"] == cat]
    choice = st.sidebar.radio("Question", [f"Q{q['id']}. {q['title']}" for q in qs])
    q = qs[[f"Q{x['id']}. {x['title']}" for x in qs].index(choice)]

    st.subheader(f"Q{q['id']}. {q['title']}")
    if q["note"]:
        st.info(q["note"])
    params = {name: st.number_input(name, value=default) for name, default in q["params"].items()}
    with st.expander("Show SQL"):
        st.code(q["sql"], language="sql")
    try:
        df = run_sql(q["sql"], tuple(sorted(params.items())))
    except Exception as exc:
        st.error(f"Query failed: {exc}")
        return
    if df.empty:
        st.warning("Query returned no rows for the current data.")
        return
    draw_chart(df, q["chart"])
    st.dataframe(df, width="stretch", hide_index=True)
    st.download_button("Download CSV", df.to_csv(index=False), f"q{q['id']}.csv", "text/csv")


def page_method():
    st.title("📘 Methodology")
    st.markdown("""
**Pipeline:** USGS API (GeoJSON + CSV, month by month) -> Pandas/Regex cleaning -> MySQL (`earthquakes`) -> 30 SQL queries -> Streamlit.

**Derived columns:** `year, month, day, day_of_week, hour`, `depth_category` (Shallow < 70 km, Intermediate 70-300 km, Deep > 300 km),
`mag_category` (Light / Moderate / Strong / Major / Great), `is_strong` (M >= 6), `is_destructive` (M >= 7),
`country` (regex on `place`), `continent` (country lookup).

**Important caveats**
- The USGS feed has no casualty or economic-loss field. Q11-Q13 use *lower-bound proxies* from the PAGER `alert` level
  (or real figures if `data/impact_data.csv` is supplied).
- Missing quality metrics (`dmin, rms, gap, magError, depthError`) are filled with the median; counts (`nst, magNst, sig`) with 0.
- Only events at or above the configured minimum magnitude (default M4.5) are collected, so results describe significant seismicity, not micro-earthquakes.
""")


PAGES = {"Overview": page_overview, "SQL Insights": page_sql, "Methodology": page_method}
st.sidebar.title("Global Seismic Trends")
PAGES[st.sidebar.radio("Page", list(PAGES))]()
