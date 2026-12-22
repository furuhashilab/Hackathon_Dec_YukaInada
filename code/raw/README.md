# RAW データ
- veg2024_kanto_yokoze_bbox.geojson … 環境省 環境ジオポータル「現存植生図2024_関東ブロック」を横瀬周辺（経度139.02〜139.24、緯度35.90〜36.07）で取得したもの（5,661区画、属性はそのまま）
  - データセット: https://geoportal.env.go.jp/datasets/490a48eaae6d464f8feacc50ad5bf6e5_0
  - 取得元: https://svr-moej.gisservice.jp/arcgis/rest/services/Hosted/veg2024bk3/FeatureServer/0/query （outSR=4326, f=geojson）
  - 全体のダウンロード: https://geoportal.env.go.jp/api/download/v1/items/490a48eaae6d464f8feacc50ad5bf6e5/geojson?layers=0
  - 利用条件: 生物多様性センターウェブサイト利用規約（CC BY 4.0 互換）
- moe_hoshizora_R7winter_region_means.csv … 環境省 令和7年度冬の星空観察 継続観察登録地点の地域区分別平均値（https://www.env.go.jp/press/press_03725.html から転記、CC BY）
- star_spots_list.csv … 星見スポットの一覧（このリポジトリで作成）。位置はすべて国土地理院のオープンデータから取り、列 loc_source にスポットごとの出典を記載
  - 山・峠・公園・道の駅・駅など：地理院地図Vector（gsi/bvmap）の注記位置。山頂は標高タイル（gsi/dem_png/13）で半径400m以内の最高点に合わせた
  - 古橋研究室ANNEX：国土地理院 住所検索API（https://msearch.gsi.go.jp/address-search/AddressSearch?q=埼玉県秩父郡横瀬町横瀬1180）の「埼玉県横瀬町横瀬１１８０番地」の位置（番地の代表点）
- YOKOZEriverWatershed.geojson … 横瀬川流域（YOKOZE Atlas 2026 収録版）。出典：国土交通省国土数値情報ダウンロードサイト「流域界・非集水域データ（昭和52年）」https://nlftp.mlit.go.jp/ksj/gmlold/datalist/gmlold_KsjTmplt-W12.html を加工して作成（YOKOZE Atlas）。このデータには使用許諾条件の記載がないため、国土数値情報ダウンロードサービスの旧約款に従う

## gsi/（国土地理院 地理院タイル）
- `gsi/dem_png/{z}/{x}/{y}.png` … 標高タイル（PNG形式） https://cyberjapandata.gsi.go.jp/xyz/dem_png/{z}/{x}/{y}.png （z9〜13、横瀬周辺 139.03,35.92〜139.24,36.08）
- `gsi/bvmap/14/{x}/{y}.pbf` … 地理院地図Vector ベクトルタイル（実験提供） https://cyberjapandata.gsi.go.jp/xyz/experimental_bvmap/{z}/{x}/{y}.pbf （z14、同範囲）
- 国土地理院コンテンツ利用規約（CC BY 4.0 互換）。出典：国土地理院
