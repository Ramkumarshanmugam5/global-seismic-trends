import os
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# ---------- folders / files ----------
DATA_DIR = BASE_DIR / "data"
SQL_DIR = BASE_DIR / "sql"
DATA_DIR.mkdir(exist_ok=True)
SQL_DIR.mkdir(exist_ok=True)
RAW_CSV = DATA_DIR / "raw_earthquakes.csv"
CLEAN_CSV = DATA_DIR / "clean_earthquakes.csv"
IMPACT_CSV = DATA_DIR / "impact_data.csv"      # OPTIONAL: id,deaths,economic_loss_usd

# ---------- USGS API ----------
USGS_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
MAX_ROWS = 20000                                # hard API limit per request
MIN_MAGNITUDE = float(os.getenv("MIN_MAGNITUDE", "4.5"))


def _last_full_month_end() -> date:
    return date.today().replace(day=1) - timedelta(days=1)


START_DATE = date.fromisoformat(os.getenv("START_DATE", f"{date.today().year - 5}-01-01"))
END_DATE = date.fromisoformat(os.getenv("END_DATE", _last_full_month_end().isoformat()))

# ---------- MySQL ----------
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "earthquake_db")
_cred = f"{quote_plus(DB_USER)}:{quote_plus(DB_PASSWORD)}"
DB_URL_SERVER = f"mysql+pymysql://{_cred}@{DB_HOST}:{DB_PORT}/"
DB_URL = f"{DB_URL_SERVER}{DB_NAME}?charset=utf8mb4"
