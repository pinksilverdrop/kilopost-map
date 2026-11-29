"""全国道路基盤地図等データベースの「距離標」レイヤ(RoadKP API)を全国分ダウンロードする。

出力:
  data/kilopost.geojson  (Point, properties: id, Kp)
  data/kilopost.csv      (id, kp, lon, lat)
"""
import csv
import json
import time
import urllib.request
from pathlib import Path

API = "https://road-basemap.mlit.go.jp/JapanRoadMapWeb/api/online-geojson/RoadKP"
STEP = 2.0  # 度
LON_RANGE = (122.0, 154.0)
LAT_RANGE = (20.0, 46.0)
WAIT = 1.0  # サーバー負荷軽減のための待機秒数

out_dir = Path(__file__).parent / "data"
out_dir.mkdir(exist_ok=True)


def fetch(min_x, min_y, max_x, max_y):
    url = f"{API}?minX={min_x}&minY={min_y}&maxX={max_x}&maxY={max_y}"
    req = urllib.request.Request(url, headers={"User-Agent": "kilopost-downloader"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as res:
                return json.load(res)["features"]
        except Exception as e:  # noqa: BLE001
            print(f"  retry {attempt + 1}: {e}")
            time.sleep(5)
    raise RuntimeError(f"failed: {url}")


features = {}
x = LON_RANGE[0]
while x < LON_RANGE[1]:
    y = LAT_RANGE[0]
    while y < LAT_RANGE[1]:
        fs = fetch(x, y, x + STEP, y + STEP)
        for f in fs:
            features[f["id"]] = f
        if fs:
            print(f"lon {x}-{x + STEP} lat {y}-{y + STEP}: {len(fs)} (total {len(features)})")
        time.sleep(WAIT)
        y += STEP
    x += STEP

items = sorted(features.values(), key=lambda f: f["id"])
geojson = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": f["geometry"],
            "properties": {"id": f["id"], "Kp": f["properties"].get("Kp")},
        }
        for f in items
    ],
}
(out_dir / "kilopost.geojson").write_text(json.dumps(geojson, ensure_ascii=False), encoding="utf-8")

with open(out_dir / "kilopost.csv", "w", newline="", encoding="utf-8") as fp:
    w = csv.writer(fp)
    w.writerow(["id", "kp", "lon", "lat"])
    for f in items:
        lon, lat = f["geometry"]["coordinates"]
        w.writerow([f["id"], f["properties"].get("Kp"), lon, lat])

print(f"done: {len(items)} features -> {out_dir}")
