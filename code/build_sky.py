"""環境ジオポータルの「現存植生図2024」から、横瀬周辺の星空の暗さを推定する。

入力 (code/raw/)
  veg2024_kanto_yokoze_bbox.geojson      環境省 現存植生図2024_関東ブロック（横瀬周辺を切り出し）
  moe_hoshizora_R7winter_region_means.csv 環境省 星空観察 令和7年度冬 地域区分別の平均の暗さ
  YOKOZEriverWatershed.geojson           横瀬川流域（YOKOZE Atlas 2026）
  star_spots_list.csv                    星見スポットの一覧
  gsi/dem_png/13/                        国土地理院 標高タイル（標高補正の切り替え用）
出力 (data/)
  vegetation.geojson   植生自然度と星空の区分つきの植生ポリゴン（地図用に形を簡略化）
  sky_estimate.geojson / .fgb  100mマスごとの星空の暗さ推定
  star_spots.geojson / .fgb    星見スポット（推定の暗さつき）
  sky_summary.json     面積の集計
使い方: pip install numpy shapely pyogrio pillow && python3 code/build_sky.py
"""
import csv, json, math, pathlib
import numpy as np, shapely, pyogrio.raw
from shapely.geometry import shape, mapping, Point, box

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "code" / "raw", ROOT / "data"
BBOX = (139.02, 35.90, 139.24, 36.07)
CELL_M, SIGMA_M, CUT_M = 100, 500, 2000

moe = {r["地域区分"]: float(r["平均値_mag_per_arcsec2"]) for r in csv.DictReader(open(RAW / "moe_hoshizora_R7winter_region_means.csv", encoding="utf-8"))}

def star_class(p):
    """植生図の凡例・植生自然度 → 環境省 星空観察の地域区分"""
    name, nat = p["凡例名"], int(p["植生自然度"])
    if name == "工場地帯": return "工業地域"
    if name == "市街地": return "商業地域"
    if name == "緑の多い住宅地": return "住宅地域"
    if nat == 1: return "その他"            # 造成地・公園・墓地など
    if nat in (2, 3): return "農業地域"      # 水田・畑・樹園地
    if nat in (4, 5, 99): return "自然公園等"  # 草原・開放水域
    return "森林山間地"                       # 植林地・二次林・自然林・自然草原・自然裸地

veg = json.load(open(RAW / "veg2024_kanto_yokoze_bbox.geojson", encoding="utf-8"))["features"]
geoms = [shape(f["geometry"]) for f in veg]
cls = [star_class(f["properties"]) for f in veg]
mag = np.array([moe[c] for c in cls])

# 100m マスの中心で植生を調べる
lat0 = math.radians((BBOX[1] + BBOX[3]) / 2)
dx, dy = CELL_M / (111320 * math.cos(lat0)), CELL_M / 110570
xs = np.arange(BBOX[0] + dx / 2, BBOX[2], dx); ys = np.arange(BBOX[1] + dy / 2, BBOX[3], dy)
gx, gy = np.meshgrid(xs, ys)
pts = shapely.points(gx.ravel(), gy.ravel())
tree = shapely.STRtree(geoms)
pi, gi = tree.query(pts, predicate="within")
idx = np.full(pts.size, -1); idx[pi] = gi
base = np.where(idx >= 0, mag[np.maximum(idx, 0)], np.nan).reshape(gx.shape)
nat = np.where(idx >= 0, np.array([int(f["properties"]["植生自然度"]) for f in veg])[np.maximum(idx, 0)], -1).reshape(gx.shape)

# 街明かりのにじみ：明るさ（線形）をガウス分布で広げる
L = np.where(np.isnan(base), 0, 10 ** (-0.4 * np.nan_to_num(base)))
M = (~np.isnan(base)).astype(float)
r = int(CUT_M / CELL_M); k = np.exp(-((np.arange(-r, r + 1) * CELL_M) ** 2) / (2 * SIGMA_M ** 2))
def blur(a):
    a = np.apply_along_axis(lambda v: np.convolve(v, k, "same"), 1, a)
    return np.apply_along_axis(lambda v: np.convolve(v, k, "same"), 0, a)
sky = -2.5 * np.log10(blur(L) / np.maximum(blur(M), 1e-9))
sky[np.isnan(base)] = np.nan

# 標高補正（切り替え表示用の仮定。メインの推定と集計には使わない）
# 高い場所ほど空気が薄く、街明かりを散らすちりや水蒸気が少ないため空が暗くなる効果を、
# 基準標高 ELEV_REF より 1000m 高いごとに +ELEV_K 等級として足す。
ELEV_REF, ELEV_K = 300, 0.3
from PIL import Image
def gsi_tile(x, y):
    a = np.asarray(Image.open(RAW / "gsi" / "dem_png" / "13" / str(x) / f"{y}.png").convert("RGB")).astype(np.int64)
    v = a[..., 0] * 65536 + a[..., 1] * 256 + a[..., 2]
    h = np.where(v < 2 ** 23, v * 0.01, (v - 2 ** 24) * 0.01).astype(float)
    h[v == 2 ** 23] = np.nan
    return h
_tiles = {}
def elev_at(lon, lat):
    n = 2 ** 13
    fx = (lon + 180) / 360 * n * 256
    fy = (1 - np.log(np.tan(np.radians(lat)) + 1 / np.cos(np.radians(lat))) / np.pi) / 2 * n * 256
    out = np.full(np.shape(lon), np.nan)
    tx, ty = (fx // 256).astype(int), (fy // 256).astype(int)
    for key in set(zip(tx.ravel().tolist(), ty.ravel().tolist())):
        if key not in _tiles:
            try: _tiles[key] = gsi_tile(*key)
            except FileNotFoundError: _tiles[key] = None
        t = _tiles[key]
        if t is None: continue
        m = (tx == key[0]) & (ty == key[1])
        out[m] = t[(fy[m] % 256).astype(int), (fx[m] % 256).astype(int)]
    return out
elev = elev_at(gx, gy)
sky_e = sky + ELEV_K * np.clip(np.nan_to_num(elev, nan=ELEV_REF) - ELEV_REF, 0, None) / 1000

# 流域から1.5kmの範囲のマスを書き出す
ws = shape(json.load(open(RAW / "YOKOZEriverWatershed.geojson"))["features"][0]["geometry"])
near = ws.buffer(1500 / 111000)
inws = shapely.contains_xy(ws, gx, gy); innear = shapely.contains_xy(near, gx, gy)
feats = []
for j, i in zip(*np.where(innear & ~np.isnan(sky))):
    x, y = gx[j, i], gy[j, i]
    ring = [[round(x - dx / 2, 5), round(y - dy / 2, 5)], [round(x + dx / 2, 5), round(y - dy / 2, 5)], [round(x + dx / 2, 5), round(y + dy / 2, 5)], [round(x - dx / 2, 5), round(y + dy / 2, 5)]]
    ring.append(ring[0])
    feats.append({"type": "Feature", "properties": {"s": round(float(sky[j, i]), 2), "se": round(float(sky_e[j, i]), 2), "e": int(round(float(np.nan_to_num(elev[j, i])))), "nat": int(nat[j, i]), "ws": int(inws[j, i])}, "geometry": {"type": "Polygon", "coordinates": [ring]}})
json.dump({"type": "FeatureCollection", "name": "sky_estimate", "features": feats}, open(OUT / "sky_estimate.geojson", "w"), separators=(",", ":"))
pyogrio.raw.write(str(OUT / "sky_estimate.fgb"), shapely.to_wkb([shapely.Polygon(f["geometry"]["coordinates"][0]) for f in feats]),
                  [np.array([f["properties"][k] for f in feats], dtype=float) for k in ("s", "se", "e", "nat", "ws")], ["s", "se", "e", "nat", "ws"],
                  driver="FlatGeobuf", crs="EPSG:4326", geometry_type="Polygon")

# 植生ポリゴン（地図用）：流域＋1.5kmで切り、形を簡略化
vf = []
for g, f, c in zip(geoms, veg, cls):
    if not g.intersects(near): continue
    gg = g.intersection(near).simplify(0.00008, preserve_topology=True)
    if gg.is_empty: continue
    p = f["properties"]
    vf.append({"type": "Feature", "properties": {"name": p["凡例名"], "nat": int(p["植生自然度"]), "natname": p["植生自然度区分"], "star": c, "mag": moe[c]},
               "geometry": json.loads(json.dumps(mapping(gg), default=float).replace("(", "[").replace(")", "]"))})
def rnd(o):
    if isinstance(o, float): return round(o, 5)
    if isinstance(o, (list, tuple)): return [rnd(v) for v in o]
    return o
for f in vf: f["geometry"]["coordinates"] = rnd(f["geometry"]["coordinates"])
json.dump({"type": "FeatureCollection", "name": "vegetation", "features": vf}, open(OUT / "vegetation.geojson", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

# 集計（流域内）
cell_ha = CELL_M * CELL_M / 10000
s_ws = sky[inws & ~np.isnan(sky)]; n_ws = nat[inws & ~np.isnan(sky)]
NAT = {1: "市街地等", 2: "農耕地（水田・畑）", 3: "農耕地（樹園地）", 4: "二次草原（低）", 5: "二次草原（高）", 6: "植林地", 7: "二次林", 8: "二次林（自然林に近い）", 9: "自然林", 10: "自然草原", 98: "自然裸地", 99: "開放水域"}
summary = {
    "watershed_ha": round(len(s_ws) * cell_ha), "cell_m": CELL_M, "sigma_m": SIGMA_M,
    "milkyway_ha": round(float((s_ws >= 20).sum() * cell_ha)), "dark205_ha": round(float((s_ws >= 20.5).sum() * cell_ha)),
    "mean_mag": round(float(s_ws.mean()), 2),
    "bands_ha": {k: round(float(v * cell_ha)) for k, v in {"20.5以上": (s_ws >= 20.5).sum(), "20〜20.5": ((s_ws >= 20) & (s_ws < 20.5)).sum(), "19.5〜20": ((s_ws >= 19.5) & (s_ws < 20)).sum(), "19.5未満": (s_ws < 19.5).sum()}.items()},
    "naturalness": [{"nat": n, "name": NAT.get(n, str(n)), "ha": round(float((n_ws == n).sum() * cell_ha)), "mean_mag": round(float(s_ws[n_ws == n].mean()), 2)} for n in sorted(set(n_ws.tolist())) if (n_ws == n).sum()],
    "moe_means": moe,
    "elev": {"ref_m": ELEV_REF, "k_per_1000m": ELEV_K,
             "milkyway_ha": round(float((sky_e[inws & ~np.isnan(sky)] >= 20).sum() * cell_ha)),
             "mean_mag": round(float(sky_e[inws & ~np.isnan(sky)].mean()), 2),
             "mean_elev_m": round(float(np.nanmean(elev[inws & ~np.isnan(sky)])))},
}
json.dump(summary, open(OUT / "sky_summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# 星見スポット：推定マップの値を読む
def sample(x, y):
    i = int((x - BBOX[0]) / dx); j = int((y - BBOX[1]) / dy)
    return round(float(sky[j, i]), 2), int(nat[j, i])
sp = []
for r in csv.DictReader(open(RAW / "star_spots_list.csv", encoding="utf-8")):
    x, y = float(r["lon"]), float(r["lat"]); s, n = sample(x, y)
    p = {k: r[k] for k in ("id", "name", "env_type", "municipality", "note")}
    e = float(elev_at(np.array([x]), np.array([y]))[0])
    p.update(elev_m=int(round(e)), sky_mag_elev=round(s + ELEV_K * max(e - ELEV_REF, 0) / 1000, 2))
    p.update(sky_mag=s, nat=n, natname=NAT.get(n, ""), method="環境省 現存植生図2024 × 星空観察の地域区分別平均値による推定", data_status="estimated")
    sp.append({"type": "Feature", "properties": p, "geometry": {"type": "Point", "coordinates": [x, y]}})
json.dump({"type": "FeatureCollection", "name": "star_spots", "features": sp}, open(OUT / "star_spots.geojson", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
fields = ["id", "name", "env_type", "municipality", "note", "sky_mag", "sky_mag_elev", "elev_m", "natname"]
pyogrio.raw.write(str(OUT / "star_spots.fgb"), shapely.to_wkb([shapely.Point(f["geometry"]["coordinates"]) for f in sp]),
                  [np.array([f["properties"][k] for f in sp], dtype=float if k in ("sky_mag", "sky_mag_elev", "elev_m") else object) for k in fields], fields,
                  driver="FlatGeobuf", crs="EPSG:4326", geometry_type="Point")
print(json.dumps({k: summary[k] for k in ("watershed_ha", "milkyway_ha", "dark205_ha", "mean_mag", "bands_ha", "elev")}, ensure_ascii=False))
print([(f["properties"]["name"], f["properties"]["sky_mag"], f["properties"]["natname"]) for f in sp])
print(len(feats), "cells", len(vf), "veg polygons")
