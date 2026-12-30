import os
import json
import re
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from html.parser import HTMLParser


VERSION = "V9.3"


class RaceParser(HTMLParser):

    def __init__(self):
        super().__init__()
        self.text = []
        self.skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = False

    def handle_data(self, data):
        if not self.skip:
            text = data.strip()
            if text:
                self.text.append(text)


def clean(value):
    value = unicodedata.normalize("NFKC", str(value))
    return re.sub(r"\s+", "", value)


def number(value):
    try:
        return float(clean(value))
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


# 入力チェック

if not re.fullmatch(r"[0-9]{8}", today):
    raise ValueError("開催日の形式が不正です")

datetime.strptime(today, "%Y%m%d")

if not 1 <= int(stadium) <= 24:
    raise ValueError("開催場番号が不正です")

if not 1 <= race_no <= 12:
    raise ValueError("レース番号が不正です")

stadium = f"{int(stadium):02d}"
stadium_name = stadium_names[int(stadium) - 1]


# 公式サイトからデータ取得

url = (
    "https://www.boatrace.jp/owpc/pc/race/racelist"
    f"?rno={race_no}&jcd={stadium}&hd={today}"
)

print(f"===== データ取得 {VERSION} =====")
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
parser.close()

texts = parser.text

print("取得テキスト数:", len(texts))


# 選手データ構造化

racers = []

print("===== 選手取得開始 =====")

for i in range(2, len(texts) - 18):

    grade = clean(texts[i])

    if grade not in ["A1", "A2", "B1", "B2"]:
        continue

    registration = clean(texts[i - 1])
    boat_index = i - 2

    if registration == "/" and i >= 3:
        registration = clean(texts[i - 2])
        boat_index = i - 3

    match = re.fullmatch(
        r"([0-9]{4})/?",
        registration
    )

    print("級別診断:", grade)
    print("登録番号診断:", repr(registration))
    print("登録番号判定:", bool(match))

    if not match:
        continue


    # V9.3 艇番判定修正

    boat_raw = clean(texts[boat_index])

    print("艇番診断:", repr(boat_raw))

    try:
        boat = int(boat_raw)

    except (ValueError, TypeError):
        print("除外理由: 艇番変換失敗")
        continue

    if not 1 <= boat <= 6:
        print("除外理由: 艇番範囲外")
        continue

    print("艇番判定成功:", boat)


    # 選手情報

    racer = {
        "boat": boat,
        "racer_id": int(match.group(1)),
        "grade": grade,
        "name": clean(texts[i + 1]),
        "branch": clean(texts[i + 2]),
        "age_weight": clean(texts[i + 3]),
        "flying": clean(texts[i + 4]),
        "late": clean(texts[i + 5]),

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


# 取得データ確認

valid = (
    [r["boat"] for r in racers]
    == [1, 2, 3, 4, 5, 6]
)

missing_fields = []

for racer in racers:
    for key, value in racer.items():
        if value is None or value == "":
            missing_fields.append({
                "boat": racer["boat"],
                "field": key
            })

valid = valid and not missing_fields


# JSONデータ作成

result = {
    "version": VERSION,
    "date": today,
    "stadium": stadium_name,
    "stadium_code": stadium,
    "race_number": race_no,
    "status": "success" if valid else "incomplete",
    "missing_fields": missing_fields,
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
print("取得艇番:", [r["boat"] for r in racers])
print("欠損項目:", missing_fields)
print("JSON保存完了")


# 最終判定

if valid:

    print("6艇分の構造化成功")
    print(f"===== {VERSION} 正常終了 =====")

else:

    print("構造化未完了")
    print("===== 原因調査用データ =====")

    for i, text in enumerate(texts):

        if re.fullmatch(
            r"[0-9]{4}/?",
            clean(text)
        ):

            start = max(0, i - 2)
            end = min(len(texts), i + 21)

            for j in range(start, end):
                print(j, repr(texts[j]))

    raise RuntimeError(
        f"取得データ不正: "
        f"選手数={len(racers)}, "
        f"欠損項目={len(missing_fields)}"
    )
