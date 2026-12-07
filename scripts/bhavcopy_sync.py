"""Download NSE F&O UDiFF Bhavcopy (futures rows only) and push it to the IndiQuant API.
Runs on GitHub Actions (free). Usage: python scripts/bhavcopy_sync.py [API_BASE]"""
import csv, io, json, sys, time, zipfile
import urllib.request
from datetime import date, timedelta

API = (sys.argv[1] if len(sys.argv) > 1 else "https://indiquant-ai-api.onrender.com").rstrip("/")
URL = "https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{d}_F_0000.csv.zip"
HDRS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
        "Accept": "*/*", "Referer": "https://www.nseindia.com/"}


def get(url, data=None, headers=None, timeout=120):
    req = urllib.request.Request(url, data=data, headers=headers or HDRS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_latest():
    d = date.today()
    for _ in range(6):
        ds = d.strftime("%Y%m%d")
        try:
            raw = get(URL.format(d=ds))
            z = zipfile.ZipFile(io.BytesIO(raw))
            return ds, z.read(z.namelist()[0]).decode("utf-8", "replace")
        except Exception as e:
            print(f"{ds}: {e}")
            d -= timedelta(days=1)
    sys.exit("No bhavcopy found (NSE may be blocking this IP)")


ds, text = fetch_latest()
rows = list(csv.DictReader(io.StringIO(text)))
fut = [r for r in rows if (r.get("FinInstrmTp") or "").strip() in ("STF", "IDF")]
print(f"{ds}: {len(rows)} rows, {len(fut)} futures rows")
out = io.StringIO()
w = csv.DictWriter(out, fieldnames=list(rows[0].keys()))
w.writeheader(); w.writerows(fut)
body = json.dumps({"csv_text": out.getvalue(), "source_name": f"NSE F&O Bhavcopy {ds}"}).encode()
for i in range(4):  # backend may be waking up
    try:
        print(get(API + "/api/futures/import-csv", body, {"Content-Type": "application/json"}, 180).decode())
        break
    except Exception as e:
        print("push failed:", e); time.sleep(30)
else:
    sys.exit(1)
