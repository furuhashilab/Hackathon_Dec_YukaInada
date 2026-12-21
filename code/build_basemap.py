"""地理院タイル（RAW）から背景地図用データを作る。
入力: code/raw/gsi/dem_png/{z}/{x}/{y}.png  … 地理院タイル 標高タイル(PNG形式)
      code/raw/gsi/bvmap/14/{x}/{y}.pbf    … 地理院タイル ベクトルタイル(実験提供)。横瀬周辺の詳しい範囲
      code/raw/gsi/bvmap/13/{x}/{y}.pbf    … 同 z13。周りの広い範囲（道路などは主なものだけ）
出力: data/terrain/{z}/{x}/{y}.png  … Terrarium形式の標高タイル（MapLibre raster-dem用）
      data/base_*.geojson           … 等高線・道路・鉄道・川・水域・注記
使い方: python3 code/build_basemap.py   (要 numpy, pillow, shapely, mapbox-vector-tile)
"""
import glob, json, math, os, re
import numpy as np
from PIL import Image
import mapbox_vector_tile as mvt
from shapely.geometry import shape, mapping, box
from shapely.ops import linemerge, unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'code', 'raw', 'gsi')
OUT = os.path.join(ROOT, 'data')
BBOX = box(139.03, 35.92, 139.24, 36.08)        # z14 で詳しく描く範囲
OUTER = box(138.94, 35.84, 139.38, 36.14)       # z13 で描く周りの範囲
RING = OUTER.difference(BBOX)


def gsi_height(a):
    """地理院PNG標高タイルのRGB → 標高(m)。無効値はNaN"""
    x = a[..., 0] * 65536 + a[..., 1] * 256 + a[..., 2]
    h = np.where(x < 2**23, x, x - 2**24) * 0.01
    return np.where(x == 2**23, np.nan, h)


# ---- 1. 標高タイル → Terrarium ----
def gsi_to_terrarium(src, dst):
    h = gsi_height(np.asarray(Image.open(src).convert('RGB')).astype(np.int64))
    v = np.clip(np.nan_to_num(h, nan=0.0) + 32768.0, 0, 65535.996)
    r = np.floor(v / 256); g = np.floor(v - r * 256); b = np.floor((v - np.floor(v)) * 256)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    Image.fromarray(np.stack([r, g, b], -1).astype(np.uint8)).save(dst)


for src in glob.glob(os.path.join(RAW, 'dem_png', '*', '*', '*.png')):
    rel = os.path.relpath(src, os.path.join(RAW, 'dem_png'))
    gsi_to_terrarium(src, os.path.join(OUT, 'terrain', rel))
print('terrain tiles done')


# z13 標高を読む（山の注記点は山頂から少しずれるので、半径内の最大値をその山の標高とする）
_cache = {}
def dem_max(lon, lat, r_m=400):
    z = 13; n = 2 ** z
    fx = (lon + 180) / 360 * n * 256
    fy = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n * 256
    mpp = 40075016.7 * math.cos(math.radians(lat)) / n / 256
    rp = int(r_m / mpp); best = None
    for dx in range(-rp, rp + 1):
        for dy in range(-rp, rp + 1):
            if dx * dx + dy * dy > rp * rp: continue
            px, py = fx + dx, fy + dy
            p = os.path.join(RAW, 'dem_png', '13', str(int(px // 256)), f'{int(py // 256)}.png')
            if not os.path.exists(p): continue
            if p not in _cache:
                _cache[p] = gsi_height(np.asarray(Image.open(p).convert('RGB')).astype(np.int64))
            h = _cache[p][int(py) % 256, int(px) % 256]
            if not np.isnan(h): best = h if best is None else max(best, h)
    return None if best is None else int(round(best))


# ---- 2. ベクトルタイル → GeoJSON ----
def to_lonlat(z, x, y, ext):
    n = 2 ** z
    def f(c):
        lon = (x + c[0] / ext) / n * 360 - 180
        lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + c[1] / ext) / n))))
        return [lon, lat]
    return f


def conv(g, f):
    t = g['type']; c = g['coordinates']
    if t == 'Point': return {'type': t, 'coordinates': f(c)}
    if t in ('LineString', 'MultiPoint'): return {'type': t, 'coordinates': [f(p) for p in c]}
    if t in ('Polygon', 'MultiLineString'): return {'type': t, 'coordinates': [[f(p) for p in r] for r in c]}
    return {'type': t, 'coordinates': [[[f(p) for p in r] for r in poly] for poly in c]}


LABEL_KIND = {110: 'town', 312: 'peak', 332: 'pass', 322: 'river', 321: 'lake',
              422: 'station', 210: 'place', 534: 'park', 673: 'facility'}
groups, labels = {}, []
for path in glob.glob(os.path.join(RAW, 'bvmap', '1[34]', '*', '*.pbf')):
    tz = int(path.split(os.sep)[-3])
    x = int(path.split(os.sep)[-2]); y = int(os.path.basename(path)[:-4])
    d = mvt.decode(open(path, 'rb').read(), default_options={'y_coord_down': True})
    for lname, lay in d.items():
        f = to_lonlat(tz, x, y, lay.get('extent', 4096))
        for ft in lay['features']:
            p = ft['properties']
            key = None
            if lname == 'contour':
                a = p.get('alti')
                if a is not None and a % 50 == 0: key = ('contour', a)
            elif lname == 'road':
                c, w = p.get('rdCtg'), p.get('rnkWidth', 0)
                if c in (0, 1) or w >= 2:
                    key = ('road', {0: 'major', 1: 'pref'}.get(c, 'local'))
            elif lname == 'railway' and p.get('ftCode') in (8201, 8202, 8203):
                key = ('rail', 'rail')
            elif lname == 'river':
                key = ('river', 'river')
            elif lname == 'waterarea':
                key = ('water', 'water')
            elif lname == 'label':
                kind = LABEL_KIND.get(p.get('annoCtg')); name = p.get('knj')
                if kind and name:
                    labels.append((kind, name, shape(conv(ft['geometry'], f)), tz))
            if key: groups.setdefault(key, {}).setdefault(tz, []).append(shape(conv(ft['geometry'], f)))


def write(name, feats):
    s = json.dumps({'type': 'FeatureCollection', 'features': feats}, ensure_ascii=False, separators=(',', ':'))
    s = re.sub(r'(\d+\.\d{5})\d+', r'\1', s)
    open(os.path.join(OUT, name), 'w').write(s)
    print(name, len(feats), round(len(s) / 1024), 'KB')


def lines(layer, tol):
    feats = []
    for (l, k), gs in sorted(groups.items(), key=lambda t: str(t[0])):
        if l != layer: continue
        parts = [unary_union(gs[14]).intersection(BBOX)] if 14 in gs else []
        if 13 in gs: parts.append(unary_union(gs[13]).intersection(RING))
        u = unary_union(parts) if parts else None
        if u is None or u.is_empty: continue
        m = (linemerge(u) if u.geom_type == 'MultiLineString' else u).simplify(tol)
        if m.is_empty: continue
        props = {'alti': k, 'idx': int(k % 250 == 0)} if layer == 'contour' else {'k': k}
        feats.append({'type': 'Feature', 'properties': props, 'geometry': mapping(m)})
    return feats


write('base_contour.geojson', lines('contour', 0.00008))
write('base_road.geojson', lines('road', 0.00004))
write('base_rail.geojson', lines('rail', 0.00004))
write('base_river.geojson', lines('river', 0.00005))
wg = groups.get(('water', 'water'), {})
wa = unary_union([unary_union(wg.get(14, [])).intersection(BBOX), unary_union(wg.get(13, [])).intersection(RING)]).simplify(0.00004)
# 大きなマルチポリゴンのままだと縮小表示で塗りが崩れるので、1つずつの地物に分ける（ごく小さい水域は省く）
write('base_water.geojson', [{'type': 'Feature', 'properties': {}, 'geometry': mapping(p)}
                             for p in getattr(wa, 'geoms', [wa]) if not p.is_empty and p.area > 2e-8])

# 注記: 同名は1点に。山には標高を付ける（岩・洞は除く）
seen, feats = set(), []
labels.sort(key=lambda t: -t[3])   # z14 の注記を優先
for kind, name, g, tz in labels:
    pt = g if g.geom_type == 'Point' else g.representative_point()
    if not (BBOX if tz == 14 else RING).contains(pt) or (kind, name) in seen: continue
    if kind == 'peak' and name.endswith(('岩', '洞')): continue
    seen.add((kind, name))
    props = {'kind': kind, 'name': name}
    if kind == 'peak':
        a = dem_max(pt.x, pt.y)
        if a: props['alti'] = a
    feats.append({'type': 'Feature', 'properties': props, 'geometry': mapping(pt)})
write('base_labels.geojson', feats)
