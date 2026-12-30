import json
from datetime import datetime, timezone

# 動作確認用のサンプルデータ
# 実際のレース情報ではありません
race = {
    "stadium": "芦屋",
    "race_number": 12,
    "racers": [
        {"boat": 1, "win_rate": 7.2},
        {"boat": 2, "win_rate": 5.8},
        {"boat": 3, "win_rate": 6.5},
        {"boat": 4, "win_rate": 6.9},
        {"boat": 5, "win_rate": 5.5},
        {"boat": 6, "win_rate": 5.2},
    ]
}

# 仮の評価方法
# 勝率が高い順に並べるだけのテストです
ranking = sorted(
    race["racers"],
    key=lambda x: x["win_rate"],
    reverse=True
)

prediction = {
    "stadium": race["stadium"],
    "race_number": race["race_number"],
    "prediction": [
        racer["boat"] for racer in ranking[:3]
    ],
    "created_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "status": "test"
}

print("🚤 AIボートレース予想システム")
print("※サンプルデータによる動作確認")
print("予想:", prediction["prediction"])

with open(
    "prediction.json",
    "w",
    encoding="utf-8"
) as f:
    json.dump(
        prediction,
        f,
        ensure_ascii=False,
        indent=2
    )

print("予想データを保存しました！")
