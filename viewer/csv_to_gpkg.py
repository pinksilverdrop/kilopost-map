"""道路基準点（キロポスト）CSV を QGIS で読み込める GeoPackage に変換する。

pandas / geopandas を使います（miniforge の仮想環境 myenv で実行）。

使い方:
    conda activate myenv
    python csv_to_gpkg.py                          # data/kijunten_all.csv → data/kijunten_all.gpkg
    python csv_to_gpkg.py 入力.csv 出力.gpkg

座標系: JGD2011 緯度経度（EPSG:6668）
"""

import os
import sys
from pathlib import Path

# PostgreSQL(PostGIS) が設定した PROJ_LIB の古い proj.db を読まないよう、
# この環境に入っている PROJ のデータを使う（geopandas を読み込む前に設定する）
_env_proj = Path(sys.prefix) / "Library" / "share" / "proj"
if (_env_proj / "proj.db").exists():
    os.environ["PROJ_DATA"] = str(_env_proj)
    os.environ["PROJ_LIB"] = str(_env_proj)

import geopandas as gpd  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
DEFAULT_CSV = HERE / "data" / "kijunten_all.csv"
LAYER = "kilopost"
CRS = "EPSG:6668"  # JGD2011 地理座標系

REQUIRED = ["緯度（度）", "緯度（分）", "緯度（秒）", "経度（度）", "経度（分）", "経度（秒）"]


def read_csv(path: Path) -> pd.DataFrame:
    """すべての列を文字列として読む（路線 '0233' の先頭の0を消さないため）。
    UTF-8 で読めなければ Shift_JIS（CP932）として読む。"""
    for encoding in ("utf-8-sig", "cp932"):
        try:
            return pd.read_csv(path, encoding=encoding, dtype=str, keep_default_na=False)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"{path} の文字コードを判別できません")


def dms_to_deg(df: pd.DataFrame, prefix: str) -> pd.Series:
    d = pd.to_numeric(df[f"{prefix}（度）"], errors="coerce")
    m = pd.to_numeric(df[f"{prefix}（分）"], errors="coerce")
    s = pd.to_numeric(df[f"{prefix}（秒）"], errors="coerce")
    return d + m / 60 + s / 3600


def main() -> None:
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CSV
    out_path = Path(sys.argv[2]) if len(sys.argv) > 2 else csv_path.with_suffix(".gpkg")

    df = read_csv(csv_path)
    df.columns = df.columns.str.strip()
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        sys.exit(f"必要な列がありません: {', '.join(missing)}")

    # 空文字は「値なし」にする
    df = df.replace("", pd.NA)

    # 数値として扱う列
    df["標高"] = pd.to_numeric(df["標高"], errors="coerce")
    df["補助番号"] = pd.to_numeric(df["補助番号"], errors="coerce").astype("Int64")

    # 扱いやすいように追加する列
    df["キロポスト_km"] = pd.to_numeric(df["地点標名称"], errors="coerce")
    df["緯度"] = dms_to_deg(df, "緯度")
    df["経度"] = dms_to_deg(df, "経度")

    bad = df["緯度"].isna() | df["経度"].isna()
    if bad.any():
        print(f"緯度経度が読めない {bad.sum()} 件をスキップします", file=sys.stderr)
        df = df[~bad]

    gdf = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["経度"], df["緯度"]), crs=CRS)
    gdf.to_file(out_path, layer=LAYER, driver="GPKG", engine="pyogrio")  # 空間インデックスも自動で作成される

    print(f"{out_path} を作成しました（{len(gdf):,} 件、スキップ {int(bad.sum())} 件）")


if __name__ == "__main__":
    main()
