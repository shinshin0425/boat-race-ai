import os
import json
import hashlib
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

VERSION = "V9.9"

ROOT = Path("data")
RACES = ROOT / "races"
QUARANTINE = ROOT / "quarantine"
DATASETS = ROOT / "datasets"

FILES = [
    "prediction.json",
    "beforeinfo_debug.json",
    "result.json",
    "raceresult_debug.json"
]


# ==============================
# 共通処理
# ==============================

def now():

    return datetime.now(
        ZoneInfo("Asia/Tokyo")
    ).isoformat()


def load_json(path):

    path = Path(path)

    if not path.exists():
        return None

    with path.open(
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)


def save_json(path, data):

    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    with temporary.open(
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        )

    temporary.replace(path)


def fingerprint(data):

    text = json.dumps(
        data,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":")
    )

    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


def race_key(data):

    date = str(data["date"])

    datetime.strptime(
        date,
        "%Y%m%d"
    )

    stadium = int(
        data["stadium_code"]
    )

    race = int(
        data["race_number"]
    )

    if not 1 <= stadium <= 24:

        raise ValueError(
            "開催場番号異常"
        )

    if not 1 <= race <= 12:

        raise ValueError(
            "レース番号異常"
        )

    return (
        date,
        f"{stadium:02d}",
        f"{race:02d}"
    )


def race_id(key):

    return "_".join(key)


def validation_pass(data):

    return (
        isinstance(data, dict)
        and data.get("status") == "success"
        and data.get(
            "validation", {}
        ).get("status") == "PASS"
    )


# ==============================
# 品質検証
# ==============================

def validate_pair(prediction, result):

    errors = []

    if not validation_pass(prediction):

        errors.append(
            "出走表品質チェック未通過"
        )

    beforeinfo = prediction.get(
        "beforeinfo", {}
    )

    if not validation_pass(beforeinfo):

        errors.append(
            "直前情報品質チェック未通過"
        )

    if not validation_pass(result):

        errors.append(
            "確定結果品質チェック未通過"
        )

    if not result:

        return errors

    if race_key(prediction) != race_key(result):

        errors.append(
            "レース識別情報不一致"
        )

    pre_racers = prediction.get(
        "racers", []
    )

    post_racers = result.get(
        "racers", []
    )

    pre_map = {
        r["boat"]: r["racer_id"]
        for r in pre_racers
    }

    post_map = {
        r["boat"]: r["racer_id"]
        for r in post_racers
    }

    if (
        len(pre_racers) != 6
        or sorted(pre_map) != list(range(1, 7))
    ):

        errors.append(
            "出走表選手数異常"
        )

    if (
        len(post_racers) != 6
        or sorted(post_map) != list(range(1, 7))
    ):

        errors.append(
            "確定結果選手数異常"
        )

    if pre_map != post_map:

        errors.append(
            "選手登録番号不一致"
        )

    order = result.get(
        "finish_order", []
    )

    if sorted(order) != list(range(1, 7)):

        errors.append(
            "確定着順異常"
        )

    return errors


# ==============================
# データ蓄積
# ==============================

def archive():

    prediction = load_json(
        "prediction.json"
    )

    result = load_json(
        "result.json"
    )

    if prediction is None:

        raise RuntimeError(
            "prediction.json がありません"
        )

    key = race_key(prediction)

    identifier = race_id(key)

    errors = validate_pair(
        prediction,
        result
    )

    valid = not errors

    target = (
        RACES if valid else QUARANTINE
    ).joinpath(*key)

    payload = {}

    for filename in FILES:

        data = load_json(filename)

        if data is not None:

            if race_key(data) != key:

                raise RuntimeError(
                    f"レース不一致: {filename}"
                )

            payload[filename] = data

    digest = fingerprint(payload)

    # 不完全データは取得内容ごとに分離
    if not valid:

        target = target / digest

    manifest_path = (
        target / "manifest.json"
    )

    previous = load_json(
        manifest_path
    )

    if (
        previous
        and previous.get("fingerprint") == digest
    ):

        print("重複データ: 保存済み")

        return {
            "race_id": identifier,
            "status": "duplicate",
            "quality": (
                "PASS" if valid else "INCOMPLETE"
            ),
            "path": str(target),
            "errors": errors
        }

    # 正常データの更新前に旧版を保持
    if valid and previous:

        old_digest = previous["fingerprint"]

        history = (
            ROOT
            / "history"
        ).joinpath(*key, old_digest)

        for filename in FILES + ["manifest.json"]:

            old_data = load_json(
                target / filename
            )

            if old_data is not None:

                save_json(
                    history / filename,
                    old_data
                )

    for filename, data in payload.items():

        save_json(
            target / filename,
            data
        )

    manifest = {
        "archive_version": VERSION,
        "race_id": identifier,
        "date": key[0],
        "stadium_code": key[1],
        "race_number": int(key[2]),
        "archived_at": now(),
        "quality": (
            "PASS" if valid else "INCOMPLETE"
        ),
        "fingerprint": digest,
        "files": sorted(payload),
        "errors": errors
    }

    save_json(
        manifest_path,
        manifest
    )

    return {
        "race_id": identifier,
        "status": "saved",
        "quality": manifest["quality"],
        "path": str(target),
        "errors": errors
    }


# ==============================
# 分析用データセット生成
# ==============================

def build_dataset():

    rows = []

    seen = set()

    manifests = sorted(
        RACES.glob("*/*/*/manifest.json")
    )

    for manifest_path in manifests:

        folder = manifest_path.parent

        manifest = load_json(
            manifest_path
        )

        prediction = load_json(
            folder / "prediction.json"
        )

        result = load_json(
            folder / "result.json"
        )

        if not prediction or not result:

            continue

        if validate_pair(
            prediction,
            result
        ):

            continue

        identifier = manifest["race_id"]

        if identifier in seen:

            continue

        seen.add(identifier)

        result_map = {
            r["boat"]: r
            for r in result["racers"]
        }

        pre_weather = prediction.get(
            "beforeinfo", {}
        ).get("weather", {})

        for racer in prediction["racers"]:

            boat = racer["boat"]

            actual = result_map[boat]

            features = {
                key: value
                for key, value in racer.items()
                if key != "beforeinfo"
            }

            features["beforeinfo"] = racer.get(
                "beforeinfo", {}
            )

            features["weather"] = pre_weather

            labels = {
                "finish": actual["finish"],
                "race_time_seconds": actual.get(
                    "race_time_seconds"
                ),
                "actual_st": actual.get(
                    "actual_st"
                ),
                "actual_st_status": actual.get(
                    "actual_st_status"
                )
            }

            rows.append({
                "race_id": identifier,
                "date": manifest["date"],
                "stadium_code": manifest[
                    "stadium_code"
                ],
                "race_number": manifest[
                    "race_number"
                ],
                "boat": boat,
                "features": features,
                "labels": labels
            })

    DATASETS.mkdir(
        parents=True,
        exist_ok=True
    )

    dataset_path = (
        DATASETS / "racers.jsonl"
    )

    temporary = dataset_path.with_suffix(
        ".jsonl.tmp"
    )

    with temporary.open(
        "w",
        encoding="utf-8"
    ) as f:

        for row in rows:

            f.write(
                json.dumps(
                    row,
                    ensure_ascii=False,
                    allow_nan=False
                ) + "\n"
            )

    temporary.replace(
        dataset_path
    )

    summary = {
        "version": VERSION,
        "race_count": len(seen),
        "racer_count": len(rows),
        "dataset": str(dataset_path),
        "dataset_fingerprint": fingerprint(rows)
    }

    save_json(
        DATASETS / "summary.json",
        summary
    )

    return summary


# ==============================
# メイン処理
# ==============================

def main():

    print(
        f"===== {VERSION} データ蓄積開始 ====="
    )

    archive_result = archive()

    print(
        "レースID:",
        archive_result["race_id"]
    )

    print(
        "保存状態:",
        archive_result["status"]
    )

    print(
        "品質判定:",
        archive_result["quality"]
    )

    print(
        "保存場所:",
        archive_result["path"]
    )

    print(
        "異常:",
        archive_result["errors"]
    )

    summary = build_dataset()

    print("===== データ蓄積結果 =====")

    print(
        "累計レース数:",
        summary["race_count"]
    )

    print(
        "累計選手データ数:",
        summary["racer_count"]
    )

    print(
        "データセット:",
        summary["dataset"]
    )

    save_json(
        "archive_summary.json",
        {
            "version": VERSION,
            "archive": archive_result,
            "dataset": summary
        }
    )

    print(
        f"===== {VERSION} 処理終了 ====="
    )


if __name__ == "__main__":

    main()
