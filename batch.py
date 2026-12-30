import os
import sys
import json
import time
import subprocess
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

VERSION = "V9.9.4"

RACE_DIR = Path("data/races")

today = os.getenv("RACE_DATE") or datetime.now(
    ZoneInfo("Asia/Tokyo")
).strftime("%Y%m%d")

stadium = f"{int(os.getenv('STADIUM') or '21'):02d}"

start_race = int(os.getenv("START_RACE") or "1")
end_race = int(os.getenv("END_RACE") or "12")

wait_seconds = 5

force = os.getenv("FORCE_UPDATE", "false").lower() == "true"

datetime.strptime(today, "%Y%m%d")

if not 1 <= int(stadium) <= 24:
    raise ValueError("開催場番号異常")

if not 1 <= start_race <= end_race <= 12:
    raise ValueError("レース範囲異常")

saved = []
skipped = []
existing = []
failed = []

FILES = [
    "prediction.json",
    "result.json",
    "beforeinfo_debug.json",
    "raceresult_debug.json",
    "archive_summary.json"
]


def load_json(path):

    with Path(path).open(
        encoding="utf-8"
    ) as f:

        return json.load(f)


def save_json(path, data):

    path = Path(path)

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


def run_script(filename, env):

    completed = subprocess.run(
        [sys.executable, filename],
        env=env,
        timeout=180
    )

    return completed.returncode == 0


def quality_pass(data):

    return (
        isinstance(data, dict)
        and data.get("status") == "success"
        and data.get(
            "validation", {}
        ).get("status") == "PASS"
    )


def identity_pass(data, race_no):

    return (
        str(data.get("date")) == today
        and str(
            data.get("stadium_code")
        ).zfill(2) == stadium
        and str(
            data.get("race_number")
        ) == str(race_no)
    )


def already_saved(race_no):

    folder = RACE_DIR / today / stadium / f"{race_no:02d}"

    try:

        manifest = load_json(
            folder / "manifest.json"
        )

        prediction = load_json(
            folder / "prediction.json"
        )

        result = load_json(
            folder / "result.json"
        )

        return (
            manifest.get("quality") == "PASS"
            and identity_pass(prediction, race_no)
            and identity_pass(result, race_no)
            and quality_pass(prediction)
            and quality_pass(result)
            and quality_pass(
                prediction.get("beforeinfo", {})
            )
        )

    except (
        OSError,
        ValueError,
        TypeError,
        AttributeError
    ):

        return False


def main():

    print(f"===== {VERSION} 一括取得開始 =====")
    print("対象日:", today)
    print("開催場:", stadium)
    print("開始レース:", start_race)
    print("終了レース:", end_race)
    print("強制更新:", force)

    for race_no in range(
        start_race,
        end_race + 1
    ):

        race_id = f"{today}_{stadium}_{race_no:02d}"

        print(f"\n===== {race_no}R 処理開始 =====")

        if not force and already_saved(race_no):

            existing.append(race_id)

            print("保存済み:", race_id)

            continue

        env = os.environ.copy()

        env["RACE_DATE"] = today
        env["STADIUM"] = stadium
        env["RACE_NUMBER"] = str(race_no)
        env["RACE_NO"] = str(race_no)

        try:

            for filename in FILES:

                Path(filename).unlink(
                    missing_ok=True
                )

            if not run_script("main.py", env):

                raise RuntimeError(
                    "main.py 実行失敗"
                )

            prediction = load_json(
                "prediction.json"
            )

            result = load_json(
                "result.json"
            )

            if not identity_pass(
                prediction, race_no
            ):

                raise RuntimeError(
                    "出走表レース情報不一致"
                )

            if not identity_pass(
                result, race_no
            ):

                raise RuntimeError(
                    "結果レース情報不一致"
                )

            if not (
                quality_pass(prediction)
                and quality_pass(result)
                and quality_pass(
                    prediction.get("beforeinfo", {})
                )
            ):

                skipped.append({
                    "race_id": race_id,
                    "reason": "品質不足または未確定"
                })

                print("保存対象外:", race_id)

                continue

            if not run_script("archive.py", env):

                raise RuntimeError(
                    "archive.py 実行失敗"
                )

            archive_summary = load_json(
                "archive_summary.json"
            )

            archive = archive_summary.get(
                "archive", {}
            )

            if (
                archive.get("race_id") != race_id
                or archive.get("quality") != "PASS"
                or archive.get("status")
                not in ("saved", "duplicate")
            ):

                raise RuntimeError(
                    "蓄積品質チェック未通過"
                )

            if not already_saved(race_no):

                raise RuntimeError(
                    "保存ファイル確認失敗"
                )

            saved.append(race_id)

            print("蓄積成功:", race_id)

        except Exception as e:

            failed.append({
                "race_id": race_id,
                "error": str(e)
            })

            print("処理失敗:", race_id)
            print("原因:", str(e))

        finally:

            if race_no < end_race:

                print(
                    "通信待機:",
                    wait_seconds,
                    "秒"
                )

                time.sleep(wait_seconds)

    # 最終品質検証

    validation_status = "FAIL"
    validation_error = None

    Path("validation_report.json").unlink(
        missing_ok=True
    )

    try:

        validation_ok = run_script(
            "validate.py",
            os.environ.copy()
        )

        report = load_json(
            "validation_report.json"
        )

        validation_status = report.get(
            "status", "FAIL"
        )

        if not validation_ok:

            validation_status = "FAIL"

    except Exception as e:

        validation_error = str(e)

    summary = {
        "version": VERSION,
        "date": today,
        "stadium_code": stadium,
        "start_race": start_race,
        "end_race": end_race,
        "total": end_race - start_race + 1,
        "processed_count": len(saved),
        "existing_count": len(existing),
        "skipped_count": len(skipped),
        "failed_count": len(failed),
        "processed": saved,
        "existing": existing,
        "skipped": skipped,
        "failed": failed,
        "validation_status": validation_status,
        "validation_error": validation_error
    }

    save_json(
        "batch_summary.json",
        summary
    )

    print("\n===== 一括取得結果 =====")

    print(json.dumps(
        summary,
        ensure_ascii=False,
        indent=2
    ))

    print("新規処理成功:", len(saved))
    print("保存済み:", len(existing))
    print("保存対象外:", len(skipped))
    print("処理失敗:", len(failed))
    print("最終品質判定:", validation_status)

    print("batch_summary.json 保存完了")

    print(f"===== {VERSION} 処理終了 =====")

    if failed or validation_status != "PASS":
        return 1

    return 0


if __name__ == "__main__":

    raise SystemExit(main())
