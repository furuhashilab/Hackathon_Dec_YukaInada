"""GitHub Issue「星空記録」から、みんなの星空記録の地図データを作る。

入力: このリポジトリの Issue（ラベル「星空記録」か、タイトルが「[星空記録]」で始まるもの。ラベル「除外」が付いたものは使わない）
      data/star_spots.geojson（スポット名 → 位置）、data/sky_estimate.geojson（推定の暗さ）
出力: data/reports.geojson
使い方: GITHUB_REPOSITORY=owner/repo GITHUB_TOKEN=... python3 code/build_reports.py
       （GitHub Actions の .github/workflows/reports.yml から自動で動きます。標準ライブラリだけで動きます）

目で見た星の見え方は、肉眼で見える一番暗い星の等級（限界等級）の目安に置きかえ、
Schaefer の近似式で空の暗さ（等級/平方秒角）に換算する：
  暗さ = 21.58 − 5·log10(10^(1.586 − 限界等級/5) − 1)
目で見た記録は、カメラや SQM で測った値よりずっと不確か（±1等級くらい）なので、地図では目安として扱う。
"""
import json, math, os, pathlib, re, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
REPO = os.environ.get("GITHUB_REPOSITORY", "furuhashilab/Hackathon_Dec_YukaInada")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
LABEL, SKIP = "星空記録", "除外"

NELM = {"明るい星が数個だけ": 2.5, "オリオン座の形がわかる": 3.5, "オリオン座の三つ星のまわりの小さな星も見える": 4.5,
        "すばるが6つ以上の星に分かれて見える": 5.5, "天の川がはっきり見える": 6.3}
def nelm_to_sqm(n):
    return round(21.58 - 5 * math.log10(10 ** (1.586 - n / 5) - 1), 2)

def api(path):
    out, page = [], 1
    while True:
        req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{path}&per_page=100&page={page}",
                                     headers={"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
        items = json.load(urllib.request.urlopen(req))
        out += items
        if len(items) < 100: return out
        page += 1

def sections(body):
    """Issue フォームの本文（### 見出し + 値）を辞書にする"""
    d, key = {}, None
    for line in (body or "").splitlines():
        m = re.match(r"^###\s+(.*)", line)
        if m: key = m.group(1).strip(); d[key] = []; continue
        if key is not None: d[key].append(line)
    return {k: "\n".join(v).strip() for k, v in d.items()}

spots = {f["properties"]["name"]: f for f in json.load(open(DATA / "star_spots.geojson", encoding="utf-8"))["features"]}
cells = []
for f in json.load(open(DATA / "sky_estimate.geojson"))["features"]:
    r = f["geometry"]["coordinates"][0]
    cells.append((r[0][0], r[0][1], r[2][0], r[2][1], f["properties"]["s"]))
def estimate(lon, lat):
    for x0, y0, x1, y1, s in cells:
        if x0 <= lon < x1 and y0 <= lat < y1: return s
    return None

feats = []
for it in api("issues?state=all"):
    names = [l["name"] for l in it["labels"]]
    if "pull_request" in it or SKIP in names: continue
    if LABEL not in names and not it["title"].startswith("[星空記録]"): continue
    s = sections(it["body"])
    spot = s.get("見た場所", "")
    lon = lat = None
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*[,、 ]\s*(-?\d+(?:\.\d+)?)", s.get("緯度,経度（「その他の場所」のとき）", ""))
    if m:
        a, b = float(m.group(1)), float(m.group(2))
        lat, lon = (a, b) if a < 90 else (b, a)
    elif spot in spots:
        lon, lat = spots[spot]["geometry"]["coordinates"]
    if lon is None or not (138.9 < lon < 139.4 and 35.8 < lat < 36.2): continue   # 横瀬の周りだけ
    face = s.get("星の見え方", "")
    nelm = NELM.get(face)
    meas = re.search(r"\d+(?:\.\d+)?", s.get("測った暗さ（あれば）", "") or "")
    measured = float(meas.group()) if meas and 15 < float(meas.group()) < 23 else None
    seen = [re.sub(r"^- \[[xX]\]\s*", "", l).strip() for l in s.get("見えたもの", "").splitlines() if re.match(r"^- \[[xX]\]", l)]
    moon, cloud = s.get("月", ""), s.get("雲", "")
    est = estimate(lon, lat)
    obs = measured if measured is not None else (nelm_to_sqm(nelm) if nelm else None)
    good = moon.startswith("月は出ていなかった") and not cloud.startswith("半分")
    feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 5), round(lat, 5)]}, "properties": {
        "id": it["number"], "url": it["html_url"], "user": "サイトから" if "受付番号" in s else it["user"]["login"], "time": s.get("見た日時", ""),
        "spot": spot, "face": face, "nelm": nelm, "measured": measured, "obs": obs,
        "kind": "測定" if measured is not None else "目で見た記録",
        "seen": seen, "moon": moon, "cloud": cloud, "memo": s.get("メモ", "")[:300].replace("_No response_", ""),
        "est": est, "diff": round(obs - est, 2) if obs is not None and est is not None else None, "good": good}})
feats.sort(key=lambda f: f["properties"]["id"])
json.dump({"type": "FeatureCollection", "name": "reports", "license": "CC BY 4.0（記録した人それぞれ）", "features": feats},
          open(DATA / "reports.geojson", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(feats), "reports")
