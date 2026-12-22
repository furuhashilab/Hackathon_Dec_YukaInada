/**
 * 横瀬の星空マップ「みんなの星空記録」受付（Google Apps Script）
 *
 * GitHub アカウントがない人の記録を受け取り、このスプレッドシートの「記録」シートに書きます。
 * GitHub Actions（.github/workflows/reports.yml）がこのシートを30分ごとに読み、
 * 新しい記録を GitHub の Issue（[星空記録]）にして、地図データにまとめます。
 *
 * ・名前やメールは受け取りません。位置は約500mのマス目に丸めてから保存します。
 * ・決まった選択肢・範囲以外の値は捨てます。10分間に受け付ける数に上限があります。
 * ・GitHub の鍵（トークン）はここには置きません。
 */
const SHEET = "記録";
const MAX_PER_10MIN = 30;
const HEAD = ["受付番号", "受付日時", "見た日時", "見た場所", "緯度", "経度", "星の見え方", "見えたもの", "月", "雲", "測った暗さ", "メモ"];
const FACES = ["明るい星が数個だけ", "オリオン座の形がわかる", "オリオン座の三つ星のまわりの小さな星も見える", "すばるが6つ以上の星に分かれて見える", "天の川がはっきり見える"];
const SEEN = ["オリオン座", "すばる", "冬の天の川", "夏の天の川", "カシオペヤ座", "北斗七星", "オリオン大星雲", "アンドロメダ銀河"];
const MOONS = ["月は出ていなかった", "細い月が出ていた", "半月くらいが出ていた", "満月に近い月が出ていた"];
const CLOUDS = ["快晴", "少し雲があった", "半分くらい雲だった"];

function doGet() {
  return ContentService.createTextOutput("ok: 横瀬の星空マップ 記録受付");
}

function doPost(e) {
  const p = (e && e.parameter) || {};
  if (p.website) return reply("ok");                 // いたずら防止（人には見えない欄）
  const cache = CacheService.getScriptCache();
  const n = Number(cache.get("n") || 0);
  if (n >= MAX_PER_10MIN) return reply("busy");
  const clean = (s, max) => String(s || "").replace(/[\u0000-\u001f<>]/g, " ").trim().slice(0, max).replace(/^[=+\-@]/, "＝");
  const time = clean(p.time, 16);
  if (!/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/.test(time)) return reply("bad time");
  const face = clean(p.face, 40), moon = clean(p.moon, 20), cloud = clean(p.cloud, 20);
  if (FACES.indexOf(face) < 0 || MOONS.indexOf(moon) < 0 || CLOUDS.indexOf(cloud) < 0) return reply("bad choice");
  let lat = parseFloat(p.lat), lon = parseFloat(p.lon);
  if (!(lat > 35.8 && lat < 36.2 && lon > 138.9 && lon < 139.4)) return reply("out of area");
  lat = Math.round(lat / 0.005) * 0.005; lon = Math.round(lon / 0.005) * 0.005;   // 約500mに丸める
  const seen = clean(p.seen, 200).split(",").filter(s => SEEN.indexOf(s) >= 0).join(",");
  let meas = parseFloat(p.measured); meas = meas > 15 && meas < 23 ? meas : "";
  const spot = clean(p.spot, 40), memo = clean(p.memo, 300);
  const lock = LockService.getScriptLock(); lock.waitLock(10000);
  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const sh = ss.getSheetByName(SHEET) || ss.insertSheet(SHEET);
    if (sh.getLastRow() === 0) sh.appendRow(HEAD);
    const id = "W" + Utilities.formatDate(new Date(), "Asia/Tokyo", "yyyyMMddHHmmss") + Math.floor(Math.random() * 90 + 10);
    sh.appendRow([id, Utilities.formatDate(new Date(), "Asia/Tokyo", "yyyy-MM-dd HH:mm"), time, spot, lat.toFixed(3), lon.toFixed(3), face, seen, moon, cloud, meas, memo]);
    cache.put("n", String(n + 1), 600);
  } finally { lock.releaseLock(); }
  return reply("ok");
}

function reply(s) { return ContentService.createTextOutput(s); }
