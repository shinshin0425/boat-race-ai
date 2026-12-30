import os
import sys
import json
import time
import subprocess
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

VERSION = "V9.9.1"

# ==============================
# 一括取得設定
# ==============================

today = os.getenv("RACE_DATE") or datetime.now(
    ZoneInfo("Asia/Tokyo")
).strftime("%Y%m%d")

stadium = f"{int(os.getenv('STADIUM') or '21'):02d}"

start_race = int(os.getenv("START_RACE") or "1")
end_race = int(os.getenv("END_RACE") or "12")

wait_seconds = 5

datetime.strptime(today, "%Y%m%d")

if not 1 <= int(stadium) <= 24:
    raise ValueError("開催場番号異常")

if not 1 <= start_race <= end_race <= 12:
    raise ValueError("レース範囲異常")

saved = []
skipped = []
failed = []

print(f"===== {VERSION} 一括取得開始 =====")
print("対象日:", today)
print("開催場:", stadium)
print("開始レース:", start_race)
print("終了レース:", end_race)

# ==============================
# 共通処理
# ==============================

def run_script(filename, env):

    completed = subprocess.run(
        [sys.executable, filename],
        env=env,
        timeout=180
    )

    return completed.returncode == 0


def load_json(path):

    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ==============================
# 一括取得開始
# ==============================

for race_no in range(start_race, end_race + 1):

    race_id = f"{today}_{stadium}_{race_no:02d}"

    print(f"\n===== {race_no}R 処理開始 =====")

    env = os.environ.copy()

    env["RACE_DATE"] = today
    env["STADIUM"] = stadium
    env["RACE_NUMBER"] = str(race_no)
    env["RACE_NO"] = str(race_no)

    try:

        # 古い取得ファイルの混入防止

        for filename in [
            "prediction.json",
            "result.json",
            "beforeinfo_debug.json",
            "raceresult_debug.json"
        ]:

            Path(filename).unlink(missing_ok=True)

        # レース情報取得

        if not run_script("main.py", env):

            raise RuntimeError("main.py 実行失敗")

        prediction = load_json("prediction.json")
        result = load_json("result.json")

        # 対象レース照合

        for data in [prediction, result]:

            if (
                data.get("date") != today
                or data.get("stadium_code") != stadium
                or data.get("race_number") != race_no
            ):

                raise RuntimeError("レース情報不一致")

        # 品質チェック

        if (
            prediction.get("status") != "success"
            or result.get("status") != "success"
            or result.get("validation", {}).get("status")
            != "PASS"
        ):

            skipped.append({
                "race_id": race_id,
                "reason": "データ未確定または品質不足"
            })

            print("保存対象外:", race_id)

            continue

        # データ蓄積

        if not run_script("archive.py", env):

            raise RuntimeError("archive.py 実行失敗")

        saved.append(race_id)

        print("蓄積処理成功:", race_id)

    except Exception as e:

        failed.append({
            "race_id": race_id,
            "error": str(e)
        })

        print("処理失敗:", race_id)
        print("原因:", str(e))

    finally:

        if race_no < end_race:

            print("通信待機:", wait_seconds, "秒")

            time.sleep(wait_seconds)


# ==============================
# 最終結果
# ==============================

summary = {
    "version": VERSION,
    "date": today,
    "stadium_code": stadium,
    "start_race": start_race,
    "end_race": end_race,
    "total": end_race - start_race + 1,
    "processed_count": len(saved),
    "skipped_count": len(skipped),
    "failed_count": len(failed),
    "processed": saved,
    "skipped": skipped,
    "failed": failed
}

with open(
    "batch_summary.json",
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        summary,
        f,
        ensure_ascii=False,
        indent=2
    )

print("\n===== 一括取得結果 =====")

print(json.dumps(
    summary,
    ensure_ascii=False,
    indent=2
))

print("処理成功:", len(saved))
print("保存対象外:", len(skipped))
print("処理失敗:", len(failed))

print("batch_summary.json 保存完了")

print(f"===== {VERSION} 処理終了 =====")
