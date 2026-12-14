import io, json, datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd, requests, yfinance as yf

ROOT = Path(__file__).parent
M = json.loads((ROOT/"manual.json").read_text(encoding="utf-8"))
OUT = ROOT/"site/data.json"
errors = []

def safe(name, fn):
    try:
        v = fn()
        if v is None or (hasattr(v, "__len__") and len(v) == 0): raise ValueError("沒有資料")
        return v
    except Exception as e:
        errors.append(f"{name}: {e}"[:120])

def fred(i):
    def get():
        r = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={i}", timeout=30); r.raise_for_status()
        d = pd.read_csv(io.StringIO(r.text), index_col=0, parse_dates=True, na_values=".")
        return d.iloc[:, 0].dropna()
    return safe(i, get)

def px(t):
    return safe(t, lambda: yf.Ticker(t).history(period="3mo")["Close"].dropna())

def foreign_tw():
    """最近 5 個交易日外資買賣超合計（億元）"""
    vals, day = [], dt.datetime.now(ZoneInfo("Asia/Taipei")).date()
    for _ in range(14):
        j = requests.get("https://www.twse.com.tw/rwd/zh/fund/BFI82U",
              params={"response": "json", "type": "day", "dayDate": day.strftime("%Y%m%d")}, timeout=30).json()
        if j.get("stat") == "OK":
            vals.append(sum(float(r[3].replace(",", "")) for r in j["data"] if r[0].startswith("外資")) / 1e8)
        if len(vals) == 5: return sum(vals)
        day -= dt.timedelta(1)

clip = lambda x: round(max(-2, min(2, float(x))), 2)
chg = lambda s, n=20: (s.iloc[-1] / s.iloc[-1-n] - 1) * 100
def score(f, *a):
    if any(x is None for x in a): return None
    try: return clip(f(*a))
    except Exception as e: errors.append(f"分數計算: {e}")

rate, assets, m2, y10 = map(fred, ["DFEDTARU", "WALCL", "M2SL", "DGS10"])
vix, oil, soxx, tsmc = map(px, ["^VIX", "CL=F", "SOXX", "2330.TW"])
fx = safe("外資", foreign_tw)

def rate_move(s): return s.iloc[-1] - s[s.index >= s.index[-1] - pd.Timedelta(days=120)].iloc[0]
r = score(lambda s: -8 * rate_move(s), rate)
qe = score(lambda s: chg(s, 13) / 1.5, assets)
liq = score(lambda v, y: -(v.iloc[-1]-18)/5 - (y.iloc[-1]-y.iloc[-21])*4, vix, y10)
oi = score(lambda s: -chg(s)/8, oil)
F = [("升降息",22,r,r), ("購債／QE",10,qe,qe),
     ("M2／貨幣",10,score(lambda s: (chg(s,12)-4)/2, m2), M["money_score_tw"]),
     ("資金鬆緊",15,liq,liq), ("原油期貨",10,oi,oi),
     ("資金流向",15,M["us_flow_score"],score(lambda v: v/700, fx)),
     ("AI 景氣",8,score(lambda s: chg(s)/6, soxx),score(lambda s: chg(s)/6, tsmc)),
     ("GDP 前景",10,M["gdp_score"]["us"],M["gdp_score"]["tw"])]

def prob(k):
    ok = [(f[1], f[k]) for f in F if f[k] is not None]
    w = sum(a for a, _ in ok)
    if w < 70: return None   # 缺太多資料就不給機率
    return round(100 / (1 + 2.718281828 ** (-0.6 * sum(a*b for a, b in ok) / w)))

def quotes(items, digits=2):
    out = []
    for name, t in items:
        s = px(t)
        if s is not None and len(s) > 21:
            out.append({"name": name, "last": round(float(s.iloc[-1]), digits), "chg": round(float(chg(s)), 2),
                        "date": s.index[-1].strftime("%m/%d"), "series": [round(float(x), 3) for x in s.tail(22)]})
    return out

now = dt.datetime.now(ZoneInfo("Asia/Taipei")).strftime("%Y-%m-%d %H:%M")
old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
p = {"us": prob(2), "tw": prob(3)}
data = {"updated": now, "prob": p,
  "history": (old.get("history", []) + [{"t": now, **p}])[-120:],
  "factors": [{"name": a, "weight": b, "us": c, "tw": d} for a, b, c, d in F],
  "fx": quotes([("台幣/美元","TWD=X"), ("日圓/美元","JPY=X"), ("韓元/美元","KRW=X")]),
  "markets": quotes([("S&P 500","^GSPC"), ("Nasdaq","^IXIC"), ("台股加權","^TWII"), ("七巨頭 ETF","MAGS"),
     ("半導體","SOXX"), ("台積電","2330.TW"), ("能源股","XLE"), ("原油期貨","CL=F"), ("黃金期貨","GC=F"),
     ("大宗商品","DBC"), ("短天期美債","SHY"), ("長天期美債","TLT"), ("短天期公司債","VCSH"), ("長天期公司債","VCLT")]),
  "gdp": M["gdp"], "manual_as_of": M["as_of"], "errors": errors}
OUT.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), encoding="utf-8")
print(now, p, errors)
