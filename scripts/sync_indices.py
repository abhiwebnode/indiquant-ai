"""Fetch NSE's official index constituent lists and write backend/app/markets/indices.json.
Runs on GitHub Actions (free). Keeps the old file if NSE cannot be reached."""
import csv, io, json, sys, urllib.request
from pathlib import Path

BASE = "https://nsearchives.nseindia.com/content/indices/"
FILES = {
    "NIFTY50": "ind_nifty50list.csv", "NIFTYNEXT50": "ind_niftynext50list.csv",
    "NIFTY100": "ind_nifty100list.csv", "NIFTY200": "ind_nifty200list.csv",
    "NIFTYMIDCAP100": "ind_niftymidcap100list.csv", "NIFTYSMALLCAP100": "ind_niftysmallcap100list.csv",
    "NIFTYBANK": "ind_niftybanklist.csv", "NIFTYIT": "ind_niftyitlist.csv", "NIFTYAUTO": "ind_niftyautolist.csv",
    "NIFTYPHARMA": "ind_niftypharmalist.csv", "NIFTYFMCG": "ind_niftyfmcglist.csv",
    "NIFTYMETAL": "ind_niftymetallist.csv", "NIFTYENERGY": "ind_niftyenergylist.csv",
    "NIFTYREALTY": "ind_niftyrealtylist.csv",
}
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36", "Referer": "https://www.nseindia.com/"}
out_path = Path(__file__).resolve().parent.parent / "backend/app/markets/indices.json"
result = json.loads(out_path.read_text()) if out_path.exists() else {}
ok = 0
for key, fn in FILES.items():
    try:
        raw = urllib.request.urlopen(urllib.request.Request(BASE + fn, headers=UA), timeout=60).read().decode("utf-8-sig")
        syms = [r["Symbol"].strip() for r in csv.DictReader(io.StringIO(raw)) if r.get("Symbol")]
        if len(syms) >= 5:
            result[key] = syms; ok += 1
            print(key, len(syms))
    except Exception as e:
        print(key, "failed:", e)
if not ok:
    sys.exit("NSE unreachable - nothing updated")
out_path.write_text(json.dumps(result, indent=1) + "\n")
