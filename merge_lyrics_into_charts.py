from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


REQUIRED_LYRICS_COLUMNS = {"song_id", "lyrics"}


def read_table(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, dtype={"song_id": "string"})
    raise ValueError("lyrics source must be a .parquet or .csv file")


def normalize_song_ids(series: pd.Series) -> pd.Series:
    values = series.astype("string").str.strip()
    return values.mask(values.eq(""))


def merge_lyrics(
    collection_dir: str | Path,
    lyrics_source: str | Path,
    *,
    weekly_path: str | Path | None = None,
    unique_songs_path: str | Path | None = None,
) -> dict[str, int]:
    """Validate a lawful lyrics source and attach it by Melon song_id."""
    collection_dir = Path(collection_dir)
    lyrics_source = Path(lyrics_source)
    lyrics = read_table(lyrics_source).copy()

    missing = sorted(REQUIRED_LYRICS_COLUMNS - set(lyrics.columns))
    if missing:
        raise ValueError(f"lyrics source is missing columns: {missing}")

    lyrics["song_id"] = normalize_song_ids(lyrics["song_id"])
    if lyrics["song_id"].isna().any():
        raise ValueError("lyrics source contains blank song_id values")
    if lyrics["song_id"].duplicated().any():
        duplicates = lyrics.loc[
            lyrics["song_id"].duplicated(keep=False), "song_id"
        ].drop_duplicates().head(10).tolist()
        raise ValueError(f"lyrics source contains duplicate song_id values: {duplicates}")

    lyrics["lyrics"] = lyrics["lyrics"].astype("string")
    if "lyrics_status" not in lyrics.columns:
        lyrics["lyrics_status"] = lyrics["lyrics"].notna().map(
            {True: "provided", False: "missing"}
        )
    if "lyrics_error" not in lyrics.columns:
        lyrics["lyrics_error"] = pd.NA

    lyrics_columns = ["song_id", "lyrics", "lyrics_status", "lyrics_error"]
    lyrics_lookup = lyrics[lyrics_columns].copy()

    unique_songs = pd.read_parquet(
        unique_songs_path or collection_dir / "unique_songs_with_id.parquet"
    )
    weekly = pd.read_parquet(weekly_path or collection_dir / "melon_weekly_all.parquet")
    unique_songs["song_id"] = normalize_song_ids(unique_songs["song_id"])
    weekly["song_id"] = normalize_song_ids(weekly["song_id"])

    known_ids = set(unique_songs["song_id"].dropna().tolist())
    supplied_ids = set(lyrics_lookup["song_id"].tolist())
    unknown_ids = sorted(supplied_ids - known_ids)
    if unknown_ids:
        raise ValueError(
            f"lyrics source contains {len(unknown_ids)} song IDs absent from the "
            f"chart collection; examples={unknown_ids[:10]}"
        )

    unique_with_lyrics = unique_songs.merge(
        lyrics_lookup,
        on="song_id",
        how="left",
        validate="one_to_one",
    )
    weekly_with_lyrics = weekly.merge(
        lyrics_lookup,
        on="song_id",
        how="left",
        validate="many_to_one",
    )

    unique_with_lyrics.to_parquet(
        collection_dir / "unique_songs_with_lyrics.parquet", index=False
    )
    unique_with_lyrics.to_csv(
        collection_dir / "unique_songs_with_lyrics.csv",
        index=False,
        encoding="utf-8-sig",
    )
    weekly_with_lyrics.to_parquet(
        collection_dir / "melon_weekly_all_with_lyrics.parquet", index=False
    )

    summary = {
        "lyrics_source_rows": len(lyrics_lookup),
        "lyrics_nonempty": int(lyrics_lookup["lyrics"].notna().sum()),
        "unique_chart_songs": len(unique_songs),
        "unique_chart_songs_matched": int(
            unique_with_lyrics["lyrics"].notna().sum()
        ),
        "weekly_chart_rows": len(weekly),
        "weekly_rows_with_lyrics": int(
            weekly_with_lyrics["lyrics"].notna().sum()
        ),
    }
    reports_dir = collection_dir / "reports"
    reports_dir.mkdir(exist_ok=True)
    (reports_dir / "lyrics_merge_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary


if __name__ == "__main__":
    raise SystemExit(
        "Import merge_lyrics() and pass the validated collection directory "
        "and a lawful lyrics CSV/Parquet source."
    )
