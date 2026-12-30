import json
import math
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timezone

VERSION = "V9.9.3"

DATA_DIR = Path("data")
RACE_DIR = DATA_DIR / "races"
DATASET = DATA_DIR / "datasets" / "racers.jsonl"
REPORT = Path("validation_report.json")

RANGES = {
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

RATE_PAIRS = [
    ("national_2rate", "national_3rate"),
    ("local_2rate", "local_3rate"),
    ("motor_2rate", "motor_3rate"),
    ("boat_2rate", "boat_3rate"),
]


def number(value):

    if isinstance(value, bool):
        return None

    try:
        value = float(value)

        if math.isfinite(value):
            return value

    except (ValueError, TypeError, OverflowError):
        pass

    return None


def integer(value):

    value = number(value)

    if value is not None and value.is_integer():
        return int(value)

    return None


def get_racer(row):

    if "features" in row:
        return row["features"]

    if "racer" in row:
        return row["racer"]

    return row


def main():

    print(f"===== {VERSION} 品質検証開始 =====")

    errors = []
    warnings = []
    records = []
    race_groups = defaultdict(list)
    racer_ids = defaultdict(list)
    keys = Counter()
    schemas = Counter()
    feature_schemas = Counter()
    missing_fields = Counter()

    # データセット読み込み

    if not DATASET.exists():

        errors.append(
            "データセットが存在しません"
        )

    else:

        try:

            with DATASET.open(encoding="utf-8") as f:

                for line_no, line in enumerate(f, 1):

                    if not line.strip():
                        continue

                    try:

                        row = json.loads(line)

                        if not isinstance(row, dict):
                            raise ValueError(
                                "辞書形式ではありません"
                            )

                        records.append(row)

                    except (ValueError, TypeError) as e:

                        errors.append(
                            f"JSON異常: {line_no}行目: {e}"
                        )

        except OSError as e:

            errors.append(
                f"データセット読み込み異常: {e}"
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

        racer = get_racer(row)

        if not isinstance(racer, dict):

            errors.append(
                f"{index}: 選手形式異常"
            )

            continue

        feature_schemas[
            tuple(sorted(racer.keys()))
        ] += 1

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

        if not race_id:

            errors.append(
                f"{index}: race_id 不明"
            )

            continue

        race_id = str(race_id)

        boat = integer(
            racer.get("boat", row.get("boat"))
        )

        if boat is None or not 1 <= boat <= 6:

            errors.append(
                f"{race_id}: 艇番異常"
            )

            continue

        prefix = f"{race_id} {boat}号艇"

        # 艇番整合性

        if "boat" in row:

            outer_boat = integer(row["boat"])

            if outer_boat != boat:

                errors.append(
                    f"{prefix}: 艇番不一致"
                )

        keys[(race_id, boat)] += 1
        race_groups[race_id].append(boat)

        # 選手ID確認

        racer_id = racer.get("racer_id")

        if racer_id is None or racer_id == "":

            missing_fields["racer_id"] += 1

            warnings.append(
                f"{prefix}: 選手ID不明"
            )

        else:

            racer_id = integer(racer_id)

            if (
                racer_id is None
                or not 1000 <= racer_id <= 9999
            ):

                errors.append(
                    f"{prefix}: 選手ID異常"
                )

            else:

                racer_ids[race_id].append(
                    racer_id
                )

        # 勝率・連率確認

        valid_values = {}

        for field, limits in RANGES.items():

            minimum, maximum = limits

            raw = racer.get(field)

            if raw is None:

                missing_fields[field] += 1

                warnings.append(
                    f"{prefix}: {field} 欠損"
                )

                continue

            value = number(raw)

            if (
                value is None
                or not minimum <= value <= maximum
            ):

                errors.append(
                    f"{prefix}: {field} 異常"
                )

                continue

            valid_values[field] = value

        # 2連率と3連率の整合性

        for rate2, rate3 in RATE_PAIRS:

            value2 = valid_values.get(rate2)
            value3 = valid_values.get(rate3)

            if value2 is None or value3 is None:
                continue

            if value2 > value3:

                errors.append(
                    f"{prefix}: "
                    f"{rate2} が {rate3} を超過"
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
                f"{race_id} {boat}号艇: "
                f"{count}件重複"
            )

    # 6艇チェック

    for race_id, boats in race_groups.items():

        if sorted(boats) != [1, 2, 3, 4, 5, 6]:

            errors.append(
                f"{race_id}: 艇構成異常 {boats}"
            )

    # 同一レース内の選手ID重複

    for race_id, ids in racer_ids.items():

        for racer_id, count in Counter(ids).items():

            if count > 1:

                errors.append(
                    f"{race_id}: "
                    f"選手ID {racer_id} 重複"
                )

    # 保存レースとの照合

    dataset_ids = set(race_groups)

    for race_id in sorted(
        archived_ids - dataset_ids
    ):

        warnings.append(
            f"{race_id}: "
            "データセットに存在しません"
        )

    for race_id in sorted(
        dataset_ids - archived_ids
    ):

        warnings.append(
            f"{race_id}: "
            "保存フォルダが存在しません"
        )

    if not records:

        errors.append(
            "選手データが0件です"
        )

    # 保存JSONの読み込み検証

    json_count = 0

    for path in sorted(RACE_DIR.rglob("*.json")):

        try:

            with path.open(encoding="utf-8") as f:

                json.load(f)

            json_count += 1

        except (ValueError, OSError) as e:

            errors.append(
                f"{path}: {e}"
            )

    # 品質判定

    if errors:
        status = "FAIL"

    elif warnings:
        status = "WARNING"

    else:
        status = "PASS"

    # レポート生成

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

        "missing_fields": dict(missing_fields),

        "schemas": [
            {
                "fields": list(fields),
                "count": count
            }
            for fields, count in schemas.items()
        ],

        "feature_schemas": [
            {
                "fields": list(fields),
                "count": count
            }
            for fields, count
            in feature_schemas.items()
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

    # 結果表示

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

    print("===== 欠損項目集計 =====")

    if missing_fields:

        for field, count in sorted(
            missing_fields.items()
        ):

            print(field, ":", count)

    else:

        print("欠損項目なし")

    print("===== データ構造 =====")

    for fields, count in schemas.items():

        print("件数:", count)
        print("項目:", list(fields))

    print("===== features構造 =====")

    for fields, count in feature_schemas.items():

        print("件数:", count)
        print("項目:", list(fields))

    print("レポート保存:", REPORT)

    print(f"===== {VERSION} 処理終了 =====")

    return 1 if errors else 0


if __name__ == "__main__":

    raise SystemExit(main())
