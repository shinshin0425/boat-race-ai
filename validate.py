import json
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timezone

VERSION = "V9.9.2"

DATA_DIR = Path("data")
RACE_DIR = DATA_DIR / "races"
DATASET = DATA_DIR / "datasets" / "racers.jsonl"
REPORT = Path("validation_report.json")


def main():

    print(f"===== {VERSION} 品質検証開始 =====")

    errors = []
    warnings = []
    records = []
    race_groups = defaultdict(list)
    keys = Counter()
    schemas = Counter()

    # データセット読み込み
    if not DATASET.exists():
        errors.append("データセットが存在しません")

    else:
        with DATASET.open(encoding="utf-8") as f:

            for line_no, line in enumerate(f, 1):

                if not line.strip():
                    continue

                try:
                    row = json.loads(line)

                    if not isinstance(row, dict):
                        raise ValueError("辞書形式ではありません")

                    records.append(row)

                except (ValueError, TypeError) as e:
                    errors.append(
                        f"JSON異常: {line_no}行目: {e}"
                    )

    # 保存済みレース一覧
    race_dirs = []

    if RACE_DIR.exists():
        race_dirs = [
            p for p in RACE_DIR.glob("*/*/*")
            if p.is_dir()
        ]

    archived_ids = {
        "_".join(p.relative_to(RACE_DIR).parts)
        for p in race_dirs
    }

    # 選手データ検証
    for index, row in enumerate(records, 1):

        schemas[tuple(sorted(row.keys()))] += 1

        racer = row.get("racer", row)

        if not isinstance(racer, dict):
            errors.append(f"{index}: 選手形式異常")
            continue

        race_id = row.get("race_id")

        if not race_id:
            date = row.get("date")
            stadium = row.get("stadium_code")
            race_number = row.get("race_number")

            if all(v is not None for v in (
                date, stadium, race_number
            )):
                race_id = (
                    f"{date}_{str(stadium).zfill(2)}"
                    f"_{race_number}"
                )

        boat = racer.get("boat", row.get("boat"))
        racer_id = racer.get("racer_id")

        if not race_id:
            errors.append(f"{index}: race_id 不明")
            continue

        race_id = str(race_id)

        try:
            boat = int(boat)

            if not 1 <= boat <= 6:
                raise ValueError()

        except (ValueError, TypeError):
            errors.append(f"{race_id}: 艇番異常")
            continue

        if not racer_id:
            warnings.append(
                f"{race_id} {boat}号艇: 選手ID不明"
            )

        keys[(race_id, boat)] += 1
        race_groups[race_id].append(boat)

        # 勝率の範囲確認
        ranges = {
            "national_win_rate": (0, 10),
            "local_win_rate": (0, 10),
            "national_2rate": (0, 100),
            "national_3rate": (0, 100),
            "local_2rate": (0, 100),
            "local_3rate": (0, 100),
            "motor_2rate": (0, 100),
            "motor_3rate": (0, 100),
            "boat_2rate": (0, 100),
            "boat_3rate": (0, 100),
        }

        for field, (minimum, maximum) in ranges.items():

            value = racer.get(field)

            if value is None:
                warnings.append(
                    f"{race_id} {boat}号艇: {field} 欠損"
                )
                continue

            try:
                value = float(value)

                if not minimum <= value <= maximum:
                    raise ValueError()

            except (ValueError, TypeError):
                errors.append(
                    f"{race_id} {boat}号艇: {field} 異常"
                )

    # 重複チェック
    duplicates = []

    for (race_id, boat), count in keys.items():

        if count > 1:
            duplicates.append({
                "race_id": race_id,
                "boat": boat,
                "count": count
            })

            errors.append(
                f"{race_id} {boat}号艇: {count}件重複"
            )

    # 6艇チェック
    for race_id, boats in race_groups.items():

        if sorted(boats) != [1, 2, 3, 4, 5, 6]:
            errors.append(
                f"{race_id}: 艇構成異常 {boats}"
            )

    # 保存レースとの照合
    dataset_ids = set(race_groups)

    for race_id in sorted(archived_ids - dataset_ids):
        warnings.append(
            f"{race_id}: データセットに存在しません"
        )

    for race_id in sorted(dataset_ids - archived_ids):
        warnings.append(
            f"{race_id}: 保存フォルダが存在しません"
        )

    if not records:
        errors.append("選手データが0件です")

    # 保存JSONの読み込み検証
    json_count = 0

    for path in sorted(RACE_DIR.rglob("*.json")):

        try:
            with path.open(encoding="utf-8") as f:
                json.load(f)

            json_count += 1

        except (ValueError, OSError) as e:
            errors.append(f"{path}: {e}")

    # 品質判定
    if errors:
        status = "FAIL"
    elif warnings:
        status = "WARNING"
    else:
        status = "PASS"

    report = {
        "version": VERSION,
        "checked_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": status,
        "archive_race_count": len(race_dirs),
        "dataset_race_count": len(race_groups),
        "racer_count": len(records),
        "json_file_count": json_count,
        "duplicate_count": len(duplicates),
        "duplicates": duplicates,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "schemas": [
            {
                "fields": list(fields),
                "count": count
            }
            for fields, count in schemas.items()
        ],
        "race_ids": sorted(dataset_ids)
    }

    with REPORT.open("w", encoding="utf-8") as f:
        json.dump(
            report,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("===== データベース検証結果 =====")
    print("品質判定:", status)
    print("保存レース数:", len(race_dirs))
    print("登録レース数:", len(race_groups))
    print("選手データ数:", len(records))
    print("JSONファイル数:", json_count)
    print("重複件数:", len(duplicates))
    print("異常件数:", len(errors))
    print("警告件数:", len(warnings))

    for error in errors:
        print("ERROR:", error)

    for warning in warnings:
        print("WARNING:", warning)

    print("===== データ構造 =====")

    for fields, count in schemas.items():
        print("件数:", count)
        print("項目:", list(fields))

    print("レポート保存:", REPORT)
    print(f"===== {VERSION} 処理終了 =====")


if __name__ == "__main__":
    main()
