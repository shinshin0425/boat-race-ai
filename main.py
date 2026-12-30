import os
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from html.parser import HTMLParser


class RaceParser(HTMLParser):

    def __init__(self):
        super().__init__()
        self.text = []
        self.skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip = True

    def handle_endtag(self, tag, attrs=None):
        if tag in ("script", "style"):
            self.skip = False

    def handle_data(self, data):
        if not self.skip:
            text = data.strip()
            if text:
                self.text.append(text)


def number(value):
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


# 開催日・開催場・レース番号

today = os.getenv("RACE_DATE") or datetime.now(
    ZoneInfo("Asia/Tokyo")
).strftime("%Y%m%d")

stadium = os.getenv("STADIUM") or "21"

race_no = int(
    os.getenv("RACE_NUMBER")
    or os.getenv("RACE_NO")
    or "1"
)

stadium_names = [
    "桐生", "戸田", "江戸川", "平和島",
    "多摩川", "浜名湖", "蒲郡", "常滑",
    "津", "三国", "びわこ", "住之江",
    "尼崎", "鳴門", "丸亀", "児島",
    "宮島", "徳山", "下関", "若松",
    "芦屋", "福岡", "唐津", "大村"
]

if not re.fullmatch(r"[0-9]{8}", today):
    raise ValueError("開催日の形式が不正です")

datetime.strptime(today, "%Y%m%d")

if not 1 <= int(stadium) <= 24:
    raise ValueError("開催場番号が不正です")

if not 1 <= race_no <= 12:
    raise ValueError("レース番号が不正です")

stadium = stadium.zfill(2)
stadium_name = stadium_names[int(stadium) - 1]


# 公式サイトからデータ取得

url = (
    "https://www.boatrace.jp/owpc/pc/race/racelist"
    f"?rno={race_no}&jcd={stadium}&hd={today}"
)

print("===== データ取得 V9.1 =====")
print("対象日:", today)
print("会場:", stadium_name)
print("レース:", f"{race_no}R")
print("取得URL:", url)

request = Request(
    url,
    headers={"User-Agent": "Mozilla/5.0"}
)

with urlopen(request, timeout=30) as response:
    html = response.read().decode(
        "utf-8", errors="replace"
    )
    print("HTTP:", response.status)


# HTML解析

parser = RaceParser()
parser.feed(html)

texts = parser.text

print("取得テキスト数:", len(texts))


# 詳細診断

print("===== 詳細診断 =====")

for idx, value in enumerate(texts):
    if 130 <= idx <= 180:
        print(idx, repr(value))

print("===== 詳細診断終了 =====")


# 選手データ構造化

racers = []

for i in range(2, len(texts) - 18):

    grade = texts[i]

    if grade not in ["A1", "A2", "B1", "B2"]:
        continue

    registration = texts[i - 1]
    boat_index = i - 2

    if registration == "/" and i >= 3:
        registration = texts[i - 2]
        boat_index = i - 3

    match = re.fullmatch(
        r"([0-9]{4})\s*/?",
        registration
    )

    if not match:
        continue

    boat = texts[boat_index]

    if boat not in ["1", "2", "3", "4", "5", "6"]:
        continue

    racer = {
        "boat": int(boat),
        "racer_id": int(match.group(1)),
        "grade": grade,
        "name": texts[i + 1],
        "branch": texts[i + 2],
        "age_weight": texts[i + 3],
        "flying": texts[i + 4],
        "late": texts[i + 5],
        "average_st": number(texts[i + 6]),
        "national_win_rate": number(texts[i + 7]),
        "national_2rate": number(texts[i + 8]),
        "national_3rate": number(texts[i + 9]),
        "local_win_rate": number(texts[i + 10]),
        "local_2rate": number(texts[i + 11]),
        "local_3rate": number(texts[i + 12]),
        "motor_number": number(texts[i + 13]),
        "motor_2rate": number(texts[i + 14]),
        "motor_3rate": number(texts[i + 15]),
        "boat_number": number(texts[i + 16]),
        "boat_2rate": number(texts[i + 17]),
        "boat_3rate": number(texts[i + 18])
    }

    racers.append(racer)

    print(
        "選手取得成功:",
        racer["boat"],
        racer["name"]
    )


# 艇番順に並べ替え

racers.sort(key=lambda x: x["boat"])

valid = (
    [r["boat"] for r in racers]
    == [1, 2, 3, 4, 5, 6]
)


# JSONデータ作成

result = {
    "version": "V9.1",
    "date": today,
    "stadium": stadium_name,
    "stadium_code": stadium,
    "race_number": race_no,
    "status": "success" if valid else "incomplete",
    "racers": racers
}


# JSON保存

with open(
    "prediction.json",
    "w",
    encoding="utf-8"
) as f:
    json.dump(
        result,
        f,
        ensure_ascii=False,
        indent=2
    )


# 結果表示

print("===== 取得結果 =====")

for racer in racers:
    print(json.dumps(
        racer,
        ensure_ascii=False,
        indent=2
    ))

print("取得選手数:", len(racers))
print("JSON保存完了")

if valid:
    print("6艇分の構造化成功")
    print("===== V9.1 正常終了 =====")

else:
    print("構造化未完了")
    print("===== 原因調査用データ =====")

    for i, text in enumerate(texts):
        if re.search(r"[0-9]{4}", text):
            print(i, repr(text))

    raise RuntimeError(
        f"取得選手数が不正です: {len(racers)}"
    )
