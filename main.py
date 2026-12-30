import os
import json
import re
import math
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from html.parser import HTMLParser


VERSION = "V9.4"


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
        result = float(clean(value))

        if not math.isfinite(result):
            return None

        return result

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

    if not match:
        continue

    boat_raw = clean(texts[boat_index])

    try:
        boat = int(boat_raw)

    except (ValueError, TypeError):
        continue

    if not 1 <= boat <= 6:
        continue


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


# ==============================
# V9.4 データ品質チェック
# ==============================

missing_fields = []
validation_errors = []

boats = [r["boat"] for r in racers]

racer_ids = [
    r["racer_id"] for r in racers
]


def add_error(boat, field, value, reason):

    validation_errors.append({
        "boat": boat,
        "field": field,
        "value": value,
        "reason": reason
    })


# 選手数チェック

if len(racers) != 6:

    add_error(
        None,
        "racer_count",
        len(racers),
        "選手数が6人ではありません"
    )


# 艇番チェック

if boats != [1, 2, 3, 4, 5, 6]:

    add_error(
        None,
        "boats",
        boats,
        "艇番が正常ではありません"
    )


# 登録番号重複チェック

if len(racer_ids) != len(set(racer_ids)):

    add_error(
        None,
        "racer_id",
        racer_ids,
        "登録番号が重複しています"
    )


# 数値範囲設定

numeric_ranges = {

    "average_st": (0, 1),

    "national_win_rate": (0, 10),
    "local_win_rate": (0, 10),

    "national_2rate": (0, 100),
    "national_3rate": (0, 100),

    "local_2rate": (0, 100),
    "local_3rate": (0, 100),

    "motor_2rate": (0, 100),
    "motor_3rate": (0, 100),

    "boat_2rate": (0, 100),
    "boat_3rate": (0, 100)
}


# 連対率整合性チェック対象

rate_pairs = [

    ("national_2rate", "national_3rate"),

    ("local_2rate", "local_3rate"),

    ("motor_2rate", "motor_3rate"),

    ("boat_2rate", "boat_3rate")
]


# 各選手のデータチェック

for racer in racers:

    boat = racer["boat"]


    # 欠損チェック

    for key, value in racer.items():

        if value is None or value == "":

            missing_fields.append({
                "boat": boat,
                "field": key
            })


    # 級別チェック

    if racer["grade"] not in [
        "A1", "A2", "B1", "B2"
    ]:

        add_error(
            boat,
            "grade",
            racer["grade"],
            "級別が不正です"
        )


    # F・Lチェック

    for field, pattern in [
        ("flying", r"F[0-9]+"),
        ("late", r"L[0-9]+")
    ]:

        if not re.fullmatch(
            pattern, racer[field]
        ):

            add_error(
                boat,
                field,
                racer[field],
                "表記形式が不正です"
            )


    # 数値範囲チェック

    for field, limits in numeric_ranges.items():

        value = racer.get(field)

        if value is None:
            continue

        minimum, maximum = limits

        if not minimum <= value <= maximum:

            add_error(
                boat,
                field,
                value,
                "数値が設定範囲外です"
            )


    # モーター・ボート番号チェック

    for field in [
        "motor_number",
        "boat_number"
    ]:

        value = racer.get(field)

        if value is None:
            continue

        if value <= 0 or not value.is_integer():

            add_error(
                boat,
                field,
                value,
                "正の整数ではありません"
            )


    # 2連率・3連率整合性チェック

    for rate2, rate3 in rate_pairs:

        value2 = racer.get(rate2)
        value3 = racer.get(rate3)

        if value2 is None or value3 is None:
            continue

        if value2 > value3:

            add_error(
                boat,
                rate2,
                value2,
                f"{rate3}を超えています"
            )


# 最終検証結果

valid = (

    len(racers) == 6

    and boats == [1, 2, 3, 4, 5, 6]

    and not missing_fields

    and not validation_errors
)


validation = {

    "status": "PASS" if valid else "FAIL",

    "racer_count": len(racers),

    "boats": boats,

    "missing_count": len(missing_fields),

    "error_count": len(validation_errors),

    "missing_fields": missing_fields,

    "errors": validation_errors
}


# JSONデータ作成

result = {

    "version": VERSION,

    "date": today,

    "stadium": stadium_name,

    "stadium_code": stadium,

    "race_number": race_no,

    "status": "success" if valid else "incomplete",

    "missing_fields": missing_fields,

    "validation": validation,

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
        indent=2,
        allow_nan=False
    )


# 取得結果表示

print("===== 取得結果 =====")

for racer in racers:

    print(json.dumps(
        racer,
        ensure_ascii=False,
        indent=2
    ))


# 品質チェック結果表示

print("===== データ品質チェック =====")

print("取得選手数:", len(racers))

print("取得艇番:", boats)

print(
    "登録番号重複:",
    "なし"
    if len(racer_ids) == len(set(racer_ids))
    else "あり"
)

print("欠損項目数:", len(missing_fields))

print("異常値・整合性エラー数:", len(validation_errors))

print("欠損項目:", missing_fields)

print("異常データ:", validation_errors)

print("検証結果:", validation["status"])

print("JSON保存完了")


# 最終判定

if valid:

    print("6艇分の構造化成功")

    print("データ品質チェック成功")

    print(f"===== {VERSION} 正常終了 =====")

else:

    print("データ品質チェック失敗")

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

        f"欠損項目={len(missing_fields)}, "

        f"異常値={len(validation_errors)}"
    )
