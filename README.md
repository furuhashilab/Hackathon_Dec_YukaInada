# 横瀬の星空マップ ― 天の川が見える夜は、生きものたちの夜でもある

古橋研究室オンラインハッカソン 2026-2027「12月 YOKOZE Atlas ハッカソン by MORIGAWA」の成果物です（YOKOZE Atlas 2026 / MORIGAWA 流域 Maps）。
**環境省 環境ジオポータルの「現存植生図2024」** を使い、埼玉県横瀬町・横瀬川流域で星がきれいに見える場所を推定して、MapLibre GL JS のウェブ地図で可視化しました。

## わかったこと
- 横瀬川流域 5,979ha のうち **76%（4,519ha）** が、天の川が見える暗さ（20等級/平方秒角以上）と推定される
- 植生自然度が高い（植林地・二次林・自然林）場所ほど空は暗く（平均 20.2〜20.4）、市街地・農耕地のまわりは明るい（19.4前後）。星空の暗さは、夜の生きものが暮らせる自然の豊かさとも重なる

## 地図でできること
- **今夜の空**：日付と時刻を選ぶと、月齢・月の出入り・おすすめの時間と、星見スポットから見える星座をイラストの星図で表示。月と薄明を差し引いた「この時刻の空の暗さ」で地図の色が変わる
- **暗い空**：100mマスの星空の暗さ推定、標高補正ありの推定、元になった植生自然度の地図を切り替えて表示。植生自然度ごとの空の暗さを比較
- **カレンダー**：月ごとに、毎晩の月の形と月のない暗い時間、天の川をねらえる夜を表示
- **データ**：推定方法、ファイル、出典
- **背景地図**：国土地理院の標高タイルから作った陰影と **3D地形**（右上の「3D」ボタン）、地理院ベクトルタイルから取り出した等高線・道路・鉄道・川・地名を、すべてリポジトリ内のデータで描画。スポット名や地名は重ならないように自動で配置
- 公開ページ: https://furuhashilab.github.io/Hackathon_Dec_YukaInada/

## みんなの星空記録（参加型・試作）
- サイトの「みんなの記録」タブ（https://furuhashilab.github.io/Hackathon_Dec_YukaInada/#rec）：横瀬で見えた星を記録できます。地図の点の色を「記録の暗さ」と「推定とのずれ」（目で見た記録は±1、測った値は±0.3までを「ほぼ同じ」）で切り替えられます。表示確認用の見本（data/reports_sample.geojson、本物ではない）もあります。入力すると内容入りの GitHub Issue（タイトル「[星空記録] …」）がひらき、送ると GitHub Actions（.github/workflows/reports.yml → code/build_reports.py）が data/reports.geojson にまとめ、地図に表示します
- GitHub アカウントがない人は、ページの「送る」から送れます。受付は Google Apps Script（code/gas/hoshizora_receiver.gs）で、名前は受け取らず、位置は約500mに丸めて Google スプレッドシートに保存。GitHub Actions が30分ごとにそのシート（公開CSV、URL は .github/hoshizora_sheet_csv.txt）を読み、code/import_sheet.py で Issue にします
- GitHub から直接送るときは Issue テンプレート「星空の記録」も使えます。おかしな記録はラベル「除外」で地図から外れます
- 星の見え方を限界等級の目安に置きかえ、Schaefer の近似式（暗さ = 21.58 − 5·log10(10^(1.586 − 限界等級/5) − 1)）で空の暗さに換算し、推定とのずれを出します。目で見た記録は±1等級くらい不確かなので、平均で見ます
- 記録のライセンスは CC BY 4.0（記録した人それぞれ）

## 推定方法
1. 環境ジオポータルの現存植生図2024_関東ブロック（FeatureServer）から、横瀬周辺（139.02,35.90〜139.24,36.07）の 5,661 区画を取得
2. 植生図の凡例・植生自然度を、環境省「星空観察」の地域区分に対応づけ、その全国平均の暗さ（令和7年度冬）を当てはめる（市街地→商業地域 18.33、緑の多い住宅地→住宅地域 19.16、水田・畑・樹園地→農業地域 20.25、植林地・二次林・自然林→森林山間地 20.60 など）
3. 100mマスにして、街明かりのにじみをガウス分布（σ=500m、半径2km）で広げる
4. 「今夜の空」では、月の明るさ（満ち欠けと高度）と薄明を差し引く。月と星の位置は簡易天文計算

5. 「暗い空」の「標高補正あり」では、地理院標高タイル（z13）からマスごとの標高を読み、標高300mより1000m高いごとに +0.3等級を足した版を表示（係数は仮定。流域の集計値は補正なしの推定）

街灯の向き・遠くの都市の光は入っていない簡易推定です。

## フォルダ構成
```
index.html                          ウェブ地図
data/sky_estimate.geojson / .fgb    100mマスの星空の暗さ推定
data/vegetation.geojson             植生自然度・星空区分つきの植生（流域＋1.5km、地図用に簡略化）
data/star_spots.geojson / .fgb      星見スポット
data/sky_summary.json               面積などの集計
data/yokoze_watershed.geojson       横瀬川流域
data/surrounding_watersheds.geojson 周辺の流域界
data/base_*.geojson                 背景地図（等高線50m・道路・鉄道・川・水域・地名）
data/terrain/{z}/{x}/{y}.png        陰影・3D地形用の標高タイル（Terrarium形式）
code/raw/                           元データ（RAW）。code/raw/gsi/ は地理院タイル（標高PNG・ベクトルタイルpbf）
code/build_sky.py                   raw → 星空の暗さ推定
code/build_basemap.py               raw/gsi → 背景地図データ・標高タイル
```
再作成: `pip install numpy shapely pyogrio pillow mapbox-vector-tile` → `python3 code/build_sky.py` → `python3 code/build_basemap.py`

## 出典
- 環境省 環境ジオポータル「現存植生図2024_関東ブロック」（自然環境保全基礎調査、生物多様性センター）https://geoportal.env.go.jp/datasets/490a48eaae6d464f8feacc50ad5bf6e5_0 　生物多様性センターウェブサイト利用規約（CC BY 4.0 互換）
- 環境省「星空観察（デジタルカメラによる夜空の明るさ調査）」令和7年度冬 結果 https://www.env.go.jp/press/press_03725.html （CC BY）
- 国土交通省国土数値情報ダウンロードサイト「流域界・非集水域データ（昭和52年）」https://nlftp.mlit.go.jp/ksj/gmlold/datalist/gmlold_KsjTmplt-W12.html を加工して作成（YOKOZE Atlas 2026 https://github.com/furuhashilab/YOKOZEatlas2026 収録版）。使用許諾条件の記載がないデータのため、国土数値情報の旧約款に従う
- 星見スポットの位置：国土地理院 地理院地図Vectorの注記位置・標高タイル・住所検索API（スポットごとの出典は code/raw/star_spots_list.csv の loc_source）
- 国土地理院 地理院タイル「標高タイル」https://maps.gsi.go.jp/development/ichiran.html と 地理院地図Vector（ベクトルタイル 実験提供）https://github.com/gsi-cyberjapan/gsimaps-vector-experiment を加工して作成（国土地理院コンテンツ利用規約、CC BY 4.0 互換）

## ライセンス
このリポジトリで作成したもの（地図・変換データ・プログラム・文章・イラスト）は CC BY 4.0。元データはそれぞれの提供元の条件に従います。
