"""GitHub アカウントなしで送られた記録（Google スプレッドシート「記録」シート）を、GitHub の Issue にする。

入力: .github/hoshizora_sheet_csv.txt に書いた、スプレッドシートの「ウェブに公開」CSV の URL
      （受付は code/gas/hoshizora_receiver.gs。名前は受け取らず、位置は約500mに丸めてある）
出力: まだ Issue になっていない記録ごとに Issue「[星空記録] …」（ラベル「星空記録」）を作る
使い方: GitHub Actions（.github/workflows/reports.yml）から30分ごとに動きます。標準ライブラリだけで動きます。
"""
import csv, io, json, os, pathlib, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = os.environ.get("GITHUB_REPOSITORY", "furuhashilab/Hackathon_Dec_YukaInada")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OTHER = "その他の場所（下に緯度経度を書く）"
SEEN = ["オリオン座", "すばる", "冬の天の川", "夏の天の川", "カシオペヤ座", "北斗七星", "オリオン大星雲", "アンドロメダ銀河"]

url_file = ROOT / ".github" / "hoshizora_sheet_csv.txt"
url = url_file.read_text(encoding="utf-8").strip() if url_file.exists() else ""
if not url.startswith("https://docs.google.com/"):
    print("スプレッドシートの URL がまだ設定されていません"); raise SystemExit(0)

def gh(path, data=None, method="GET"):
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{path}", method=method,
                                 data=json.dumps(data).encode() if data else None,
                                 headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {TOKEN}"})
    return json.load(urllib.request.urlopen(req))

done, page = set(), 1
while True:
    items = gh(f"issues?state=all&per_page=100&page={page}")
    for it in items:
        b = it.get("body") or ""
        if "### 受付番号" in b: done.add(b.split("### 受付番号", 1)[1].strip().split()[0])
    if len(items) < 100: break
    page += 1

rows = list(csv.DictReader(io.StringIO(urllib.request.urlopen(url).read().decode("utf-8-sig"))))
spots = {f["properties"]["name"] for f in json.load(open(ROOT / "data" / "star_spots.geojson", encoding="utf-8"))["features"]}
nr = "_No response_"
made = 0
for r in rows:
    rid = (r.get("受付番号") or "").strip()
    if not rid or rid in done: continue
    spot = r.get("見た場所", "").strip()
    if spot not in spots: spot = OTHER
    seen = set((r.get("見えたもの") or "").split(","))
    body = "\n\n".join(f"### {k}\n\n{v}" for k, v in [
        ("見た日時", r.get("見た日時") or nr), ("見た場所", spot),
        ("緯度,経度（「その他の場所」のとき）", f'{r.get("緯度")},{r.get("経度")}' if spot == OTHER else nr),
        ("星の見え方", r.get("星の見え方") or nr), ("見えたもの", "\n".join(f'- [{"X" if s in seen else " "}] {s}' for s in SEEN)),
        ("月", r.get("月") or nr), ("雲", r.get("雲") or nr), ("測った暗さ（あれば）", r.get("測った暗さ") or nr),
        ("メモ", r.get("メモ") or nr), ("送った方法", "サイトから（GitHub アカウントなし）。位置は約500mに丸めています"), ("受付番号", rid)])
    title = f'[星空記録] {(r.get("見た日時") or "")[:10]} {spot if spot != OTHER else "その他の場所"}'
    gh("issues", {"title": title, "body": body, "labels": ["星空記録"]}, "POST")
    made += 1
print(made, "件の記録を Issue にしました")
