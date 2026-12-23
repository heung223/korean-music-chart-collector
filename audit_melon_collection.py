from __future__ import annotations

import csv
import hashlib
import json
import re
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd


SOURCE_DIR = Path("data/weekly_checkpoints")
FINAL_DIR = Path("data/collection")
BACKUP_ZIP = Path("data/weekly_checkpoints_backup.zip")

MODERN_DOMESTIC_START = pd.Timestamp("2017-01-02")
LEGACY_AGGREGATE_START = pd.Timestamp("2004-11-22")
MUSICBOX_FIXED_50_START = pd.Timestamp("1985-01-10")
MUSICBOX_FIRST_WEEK_START = pd.Timestamp("1984-03-08")

CORE_COLUMNS = [
    "week_start",
    "week_end",
    "rank",
    "song_id",
    "title",
    "artist",
    "album",
    "chart_source",
]
STANDARD_COLUMNS = [
    "week_start",
    "week_end",
    "rank",
    "chart_size",
    "song_id",
    "title",
    "artist",
    "album",
    "chart_source",
    "chart_class_cd",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_verified_backup() -> list[dict[str, object]]:
    files = sorted(path for path in SOURCE_DIR.rglob("*") if path.is_file())
    manifest = []
    for index, path in enumerate(files, start=1):
        relative = path.relative_to(SOURCE_DIR).as_posix()
        stat = path.stat()
        manifest.append(
            {
                "relative_path": relative,
                "size_bytes": stat.st_size,
                "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "sha256": sha256_file(path),
            }
        )
        if index % 500 == 0 or index == len(files):
            print(f"backup hash: {index:,}/{len(files):,}")

    manifest_lines = []
    header = ["relative_path", "size_bytes", "modified_at", "sha256"]
    from io import StringIO

    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=header, lineterminator="\n")
    writer.writeheader()
    writer.writerows(manifest)
    manifest_text = buffer.getvalue()

    with zipfile.ZipFile(BACKUP_ZIP, "w", compression=zipfile.ZIP_STORED) as archive:
        for index, path in enumerate(files, start=1):
            archive.write(
                path,
                arcname=(Path(SOURCE_DIR.name) / path.relative_to(SOURCE_DIR)).as_posix(),
            )
            if index % 500 == 0 or index == len(files):
                print(f"backup zip: {index:,}/{len(files):,}")
        archive.writestr("BACKUP_MANIFEST_SHA256.csv", manifest_text.encode("utf-8-sig"))

    with zipfile.ZipFile(BACKUP_ZIP, "r") as archive:
        broken = archive.testzip()
        if broken is not None:
            raise RuntimeError(f"Backup ZIP CRC verification failed: {broken}")
        expected_members = len(files) + 1
        if len(archive.infolist()) != expected_members:
            raise RuntimeError(
                f"Backup member count mismatch: {len(archive.infolist())} "
                f"!= {expected_members}"
            )
    return manifest


def verify_existing_backup() -> int:
    with zipfile.ZipFile(BACKUP_ZIP, "r") as archive:
        broken = archive.testzip()
        if broken is not None:
            raise RuntimeError(f"Existing backup ZIP CRC verification failed: {broken}")
        names = {item.filename for item in archive.infolist()}
        if "BACKUP_MANIFEST_SHA256.csv" not in names:
            raise RuntimeError("Existing backup ZIP has no SHA-256 manifest")
        return len(names) - 1


def expected_class_for_week(start: pd.Timestamp) -> str:
    if start >= MODERN_DOMESTIC_START:
        return "DM0000"
    if start >= LEGACY_AGGREGATE_START:
        return "GN0000"
    return "KPOP"


def add_issue(
    issues: list[dict[str, object]],
    severity: str,
    issue_type: str,
    week_file: str,
    details: str,
) -> None:
    issues.append(
        {
            "severity": severity,
            "issue_type": issue_type,
            "week_file": week_file,
            "details": details,
        }
    )


def first_nonempty(series: pd.Series):
    values = series.dropna().astype(str)
    values = values[values.str.strip().ne("")]
    return values.iloc[0] if not values.empty else None


def audit_and_combine() -> dict[str, object]:
    FINAL_DIR.mkdir(parents=True, exist_ok=False)
    reports_dir = FINAL_DIR / "reports"
    reports_dir.mkdir()

    root_files = sorted(SOURCE_DIR.glob("*.parquet"))
    issues: list[dict[str, object]] = []
    week_records: list[dict[str, object]] = []
    frames: list[pd.DataFrame] = []

    for index, path in enumerate(root_files, start=1):
        try:
            frame = pd.read_parquet(path)
        except Exception as error:
            add_issue(issues, "error", "parquet_read_error", path.name, repr(error))
            continue

        missing_core_columns = [column for column in CORE_COLUMNS if column not in frame]
        if missing_core_columns:
            add_issue(
                issues,
                "error",
                "missing_columns",
                path.name,
                ", ".join(missing_core_columns),
            )
            continue

        frame = frame.copy()
        frame["week_start"] = pd.to_datetime(frame["week_start"], errors="coerce")
        frame["week_end"] = pd.to_datetime(frame["week_end"], errors="coerce")
        frame["rank"] = pd.to_numeric(frame["rank"], errors="coerce")
        normalized_legacy_schema = False
        valid_starts = frame["week_start"].dropna().dt.normalize()
        fixed_100_only = not valid_starts.empty and valid_starts.ge(
            LEGACY_AGGREGATE_START
        ).all()
        if "chart_size" not in frame.columns:
            if not fixed_100_only:
                add_issue(
                    issues,
                    "error",
                    "missing_chart_size",
                    path.name,
                    "chart_size can only be derived for fixed Top 100 checkpoints",
                )
                continue
            frame["chart_size"] = 100
            normalized_legacy_schema = True
        if "chart_class_cd" not in frame.columns:
            if not fixed_100_only:
                add_issue(
                    issues,
                    "error",
                    "missing_chart_class",
                    path.name,
                    "chart_class_cd can only be derived for fixed Top 100 checkpoints",
                )
                continue
            derived_classes = {
                expected_class_for_week(pd.Timestamp(value).normalize())
                for value in valid_starts
            }
            if len(derived_classes) != 1:
                add_issue(
                    issues,
                    "error",
                    "ambiguous_derived_chart_class",
                    path.name,
                    repr(sorted(derived_classes)),
                )
                continue
            frame["chart_class_cd"] = next(iter(derived_classes))
            normalized_legacy_schema = True

        frame["chart_size"] = pd.to_numeric(frame["chart_size"], errors="coerce")
        frame["song_id"] = frame["song_id"].astype("string")
        frame = frame[STANDARD_COLUMNS]

        week_file = path.name
        filename_match = re.fullmatch(r"(\d{8})_(\d{8})\.parquet", week_file)
        if filename_match is None:
            add_issue(issues, "error", "invalid_filename", week_file, week_file)

        start_values = frame["week_start"].dropna().dt.normalize().unique()
        end_values = frame["week_end"].dropna().dt.normalize().unique()
        size_values = sorted(
            set(frame["chart_size"].dropna().astype(int).tolist())
        )
        class_values = sorted(
            set(frame["chart_class_cd"].dropna().astype(str).tolist())
        )

        start = pd.Timestamp(start_values[0]) if len(start_values) == 1 else None
        end = pd.Timestamp(end_values[0]) if len(end_values) == 1 else None
        chart_size = size_values[0] if len(size_values) == 1 else None

        if start is None or end is None:
            add_issue(
                issues,
                "error",
                "non_unique_week_dates",
                week_file,
                f"starts={list(start_values)}; ends={list(end_values)}",
            )
        elif filename_match is not None:
            expected_name = f"{start:%Y%m%d}_{end:%Y%m%d}.parquet"
            if week_file != expected_name:
                add_issue(
                    issues,
                    "error",
                    "filename_date_mismatch",
                    week_file,
                    expected_name,
                )

        if chart_size is None:
            add_issue(
                issues,
                "error",
                "non_unique_chart_size",
                week_file,
                repr(size_values),
            )
        elif start is not None:
            if start >= LEGACY_AGGREGATE_START:
                size_valid = chart_size == 100
            elif start >= MUSICBOX_FIXED_50_START:
                size_valid = chart_size == 50
            else:
                size_valid = 20 <= chart_size <= 50
            if not size_valid:
                add_issue(
                    issues,
                    "error",
                    "invalid_chart_size_for_era",
                    week_file,
                    f"chart_size={chart_size}",
                )

        numeric_ranks = frame["rank"].dropna().astype(int).tolist()
        duplicate_ranks = len(numeric_ranks) - len(set(numeric_ranks))
        if frame["rank"].isna().any():
            add_issue(issues, "error", "null_rank", week_file, "rank contains null")
        if duplicate_ranks:
            add_issue(
                issues,
                "error",
                "duplicate_rank",
                week_file,
                str(duplicate_ranks),
            )
        missing_ranks: list[int] = []
        if chart_size is not None:
            missing_ranks = sorted(set(range(1, chart_size + 1)) - set(numeric_ranks))
            extra_ranks = sorted(set(numeric_ranks) - set(range(1, chart_size + 1)))
            if len(frame) != chart_size or missing_ranks or extra_ranks:
                add_issue(
                    issues,
                    "error",
                    "rank_coverage_error",
                    week_file,
                    f"rows={len(frame)}; missing={missing_ranks[:20]}; "
                    f"extra={extra_ranks[:20]}",
                )

        if start is not None:
            expected_class = expected_class_for_week(start)
            if class_values != [expected_class]:
                add_issue(
                    issues,
                    "error",
                    "category_mismatch",
                    week_file,
                    f"expected={expected_class}; actual={class_values}",
                )

        placeholder_mask = frame["chart_source"].astype(str).str.contains(
            "missing_source_row", na=False
        )
        non_placeholder = ~placeholder_mask
        missing_title_non_placeholder = int(
            frame.loc[non_placeholder, "title"].isna().sum()
        )
        if missing_title_non_placeholder:
            add_issue(
                issues,
                "error",
                "missing_title_on_source_row",
                week_file,
                str(missing_title_non_placeholder),
            )

        week_records.append(
            {
                "week_file": week_file,
                "week_start": start,
                "week_end": end,
                "rows": len(frame),
                "chart_size": chart_size,
                "category": class_values[0] if len(class_values) == 1 else None,
                "placeholder_rows": int(placeholder_mask.sum()),
                "missing_song_id_rows": int(frame["song_id"].isna().sum()),
                "missing_title_rows": int(frame["title"].isna().sum()),
                "missing_artist_rows": int(frame["artist"].isna().sum()),
                "missing_album_rows": int(frame["album"].isna().sum()),
                "rank_complete": not missing_ranks and duplicate_ranks == 0,
                "schema_normalized": normalized_legacy_schema,
            }
        )
        frames.append(frame)
        if index % 250 == 0 or index == len(root_files):
            print(f"audit: {index:,}/{len(root_files):,}")

    if not frames:
        raise RuntimeError("No valid checkpoint frames were available")

    combined = pd.concat(frames, ignore_index=True)
    combined = combined.sort_values(
        ["week_start", "rank"], ascending=[True, True]
    ).reset_index(drop=True)
    combined["week_start"] = combined["week_start"].dt.strftime("%Y-%m-%d")
    combined["week_end"] = combined["week_end"].dt.strftime("%Y-%m-%d")
    combined["rank"] = combined["rank"].astype("Int64")
    combined["chart_size"] = combined["chart_size"].astype("Int64")

    global_duplicate_keys = int(
        combined.duplicated(["week_start", "week_end", "rank"]).sum()
    )
    if global_duplicate_keys:
        add_issue(
            issues,
            "error",
            "global_duplicate_chart_key",
            "ALL",
            str(global_duplicate_keys),
        )

    archive_calendar = pd.read_parquet(
        SOURCE_DIR / "_metadata" / "archive_week_calendar.parquet"
    )
    legacy_calendar = pd.read_parquet(
        SOURCE_DIR / "_metadata" / "legacy_week_calendar.parquet"
    )
    archive_pairs = {
        (pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize())
        for start, end in archive_calendar[["week_start", "week_end"]].itertuples(index=False)
    }
    legacy_pairs = {
        (pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize())
        for start, end in legacy_calendar[["week_start", "week_end"]].itertuples(index=False)
    }
    actual_pairs = {
        (pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize())
        for start, end in combined[["week_start", "week_end"]].drop_duplicates().itertuples(index=False)
    }
    latest_start = max(start for start, _end in actual_pairs)
    modern_pairs = set()
    modern_start = MODERN_DOMESTIC_START
    while modern_start <= latest_start:
        modern_pairs.add((modern_start, modern_start + pd.Timedelta(days=6)))
        modern_start += pd.Timedelta(days=7)
    expected_pairs = archive_pairs | legacy_pairs | modern_pairs
    missing_weeks = sorted(expected_pairs - actual_pairs)
    unexpected_weeks = sorted(actual_pairs - expected_pairs)
    for start, end in missing_weeks:
        add_issue(
            issues,
            "error",
            "missing_week",
            f"{start:%Y%m%d}_{end:%Y%m%d}.parquet",
            "expected schedule week has no checkpoint",
        )
    for start, end in unexpected_weeks:
        add_issue(
            issues,
            "error",
            "unexpected_week",
            f"{start:%Y%m%d}_{end:%Y%m%d}.parquet",
            "checkpoint is not in the discovered schedule",
        )

    placeholder_mask = combined["chart_source"].astype(str).str.contains(
        "missing_source_row", na=False
    )
    placeholders = combined.loc[placeholder_mask].copy()
    valid_song_ids = combined["song_id"].notna() & combined["song_id"].str.strip().ne("")
    songs_with_id = combined.loc[valid_song_ids].copy()
    songs_without_id = combined.loc[~valid_song_ids & ~placeholder_mask].copy()

    metadata_variants = (
        songs_with_id.groupby("song_id", dropna=False)
        .agg(
            title_variants=("title", lambda values: values.dropna().astype(str).nunique()),
            artist_variants=("artist", lambda values: values.dropna().astype(str).nunique()),
            album_variants=("album", lambda values: values.dropna().astype(str).nunique()),
        )
        .reset_index()
    )
    inconsistent_song_ids = metadata_variants[
        metadata_variants[["title_variants", "artist_variants", "album_variants"]]
        .gt(1)
        .any(axis=1)
    ].copy()

    unique_songs = (
        songs_with_id.groupby("song_id", as_index=False)
        .agg(
            title=("title", first_nonempty),
            artist=("artist", first_nonempty),
            album=("album", first_nonempty),
            first_chart_week=("week_start", "min"),
            last_chart_week=("week_start", "max"),
            chart_appearances=("rank", "size"),
            best_rank=("rank", "min"),
        )
        .sort_values(["first_chart_week", "best_rank", "song_id"])
        .reset_index(drop=True)
    )
    lyrics_input = unique_songs.copy()
    lyrics_input["lyrics"] = pd.NA
    lyrics_input["lyrics_status"] = "pending"
    lyrics_input["lyrics_error"] = pd.NA

    legacy_identity = songs_without_id.copy()
    legacy_identity["title_key"] = (
        legacy_identity["title"].fillna("").astype(str).str.strip().str.casefold()
    )
    legacy_identity["artist_key"] = (
        legacy_identity["artist"].fillna("").astype(str).str.strip().str.casefold()
    )
    legacy_unique = (
        legacy_identity.groupby(["title_key", "artist_key"], as_index=False)
        .agg(
            title=("title", first_nonempty),
            artist=("artist", first_nonempty),
            album=("album", first_nonempty),
            first_chart_week=("week_start", "min"),
            last_chart_week=("week_start", "max"),
            chart_appearances=("rank", "size"),
            best_rank=("rank", "min"),
        )
        .sort_values(["first_chart_week", "best_rank"])
        .reset_index(drop=True)
    )

    week_audit = pd.DataFrame(week_records).sort_values("week_start")
    issue_frame = pd.DataFrame(
        issues,
        columns=["severity", "issue_type", "week_file", "details"],
    )
    issue_counts = Counter(issue["severity"] for issue in issues)
    status = "PASS" if issue_counts["error"] == 0 else "FAIL"

    combined.to_parquet(FINAL_DIR / "melon_weekly_all.parquet", index=False)
    combined.to_csv(
        FINAL_DIR / "melon_weekly_all.csv", index=False, encoding="utf-8-sig"
    )
    unique_songs.to_parquet(FINAL_DIR / "unique_songs_with_id.parquet", index=False)
    unique_songs.to_csv(
        FINAL_DIR / "unique_songs_with_id.csv", index=False, encoding="utf-8-sig"
    )
    lyrics_input.to_parquet(FINAL_DIR / "lyrics_collection_input.parquet", index=False)
    lyrics_input.to_csv(
        FINAL_DIR / "lyrics_collection_input.csv", index=False, encoding="utf-8-sig"
    )
    legacy_unique.to_parquet(
        FINAL_DIR / "legacy_unique_songs_without_id.parquet", index=False
    )
    legacy_unique.to_csv(
        FINAL_DIR / "legacy_unique_songs_without_id.csv",
        index=False,
        encoding="utf-8-sig",
    )
    week_audit.to_csv(
        reports_dir / "week_audit.csv", index=False, encoding="utf-8-sig"
    )
    placeholders.to_csv(
        reports_dir / "placeholder_rows.csv", index=False, encoding="utf-8-sig"
    )
    inconsistent_song_ids.to_csv(
        reports_dir / "inconsistent_song_metadata.csv",
        index=False,
        encoding="utf-8-sig",
    )
    issue_frame.to_csv(
        reports_dir / "integrity_issues.csv", index=False, encoding="utf-8-sig"
    )

    summary = {
        "audit_status": status,
        "generated_at": datetime.now().isoformat(),
        "source_directory": str(SOURCE_DIR),
        "backup_zip": str(BACKUP_ZIP),
        "checkpoint_files": len(root_files),
        "expected_weeks": len(expected_pairs),
        "actual_weeks": len(actual_pairs),
        "missing_weeks": len(missing_weeks),
        "unexpected_weeks": len(unexpected_weeks),
        "combined_rows": len(combined),
        "global_duplicate_chart_keys": global_duplicate_keys,
        "integrity_error_count": issue_counts["error"],
        "integrity_warning_count": issue_counts["warning"],
        "placeholder_rows": int(placeholder_mask.sum()),
        "weeks_with_placeholders": int(
            placeholders[["week_start", "week_end"]].drop_duplicates().shape[0]
        ),
        "rows_missing_song_id": int((~valid_song_ids).sum()),
        "source_rows_missing_song_id": len(songs_without_id),
        "unique_songs_with_id": len(unique_songs),
        "legacy_unique_songs_without_id": len(legacy_unique),
        "song_ids_with_metadata_variants": len(inconsistent_song_ids),
        "earliest_week": min(start for start, _end in actual_pairs).strftime("%Y-%m-%d"),
        "latest_week": latest_start.strftime("%Y-%m-%d"),
        "chart_size_distribution_by_week": {
            str(int(key)): int(value)
            for key, value in week_audit["chart_size"].value_counts().sort_index().items()
        },
        "category_distribution_by_week": {
            str(key): int(value)
            for key, value in week_audit["category"].value_counts().items()
        },
    }
    (reports_dir / "audit_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    summary_lines = [
        f"감사 상태: {summary['audit_status']}",
        f"체크포인트: {summary['checkpoint_files']:,}",
        f"예상/실제 주차: {summary['expected_weeks']:,}/{summary['actual_weeks']:,}",
        f"병합 행: {summary['combined_rows']:,}",
        f"무결성 오류: {summary['integrity_error_count']:,}",
        f"누락 주차: {summary['missing_weeks']:,}",
        f"중복 차트 키: {summary['global_duplicate_chart_keys']:,}",
        f"원문 누락 보정 행: {summary['placeholder_rows']:,}",
        f"song_id 보유 고유 곡: {summary['unique_songs_with_id']:,}",
        f"song_id 없는 레거시 고유 곡: {summary['legacy_unique_songs_without_id']:,}",
    ]
    (reports_dir / "AUDIT_SUMMARY.txt").write_text(
        "\n".join(summary_lines) + "\n", encoding="utf-8-sig"
    )
    return summary


def main() -> None:
    if not SOURCE_DIR.is_dir():
        raise FileNotFoundError(SOURCE_DIR)
    if FINAL_DIR.exists():
        raise FileExistsError(FINAL_DIR)

    if BACKUP_ZIP.exists():
        backup_members = verify_existing_backup()
        print(f"existing backup verified: {BACKUP_ZIP} ({backup_members:,} source files)")
    else:
        manifest = create_verified_backup()
        print(f"backup verified: {BACKUP_ZIP} ({len(manifest):,} source files)")
    summary = audit_and_combine()
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
