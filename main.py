import os
import json
import re
import math
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from html.parser import HTMLParser


VERSION = "V9.7"


# ==============================
# HTML解析
# ==============================

class RaceParser(HTMLParser):

    def __init__(self):
        super().__init__()
        self.text = []
        self.attributes = []
        self.skip = False

    def handle_starttag(self, tag, attrs):

        if tag in ("script", "style"):
            self.skip = True

        if attrs:

            self.attributes.append({
                "tag": tag,
                "attrs": dict(attrs)
            })

    def handle_endtag(self, tag):

        if tag in ("script", "style"):
            self.skip = False

    def handle_data(self, data):

        if not self.skip:

            text = data.strip()

            if text:
                self.text.append(text)


# ==============================
# 共通処理
# ==============================

def clean(value):

    value = unicodedata.normalize(
        "NFKC", str(value)
    )

    value = value.replace("−", "-")

    return re.sub(r"\s+", "", value)


def number(value):

    try:

        result = float(clean(value))

        return result if math.isfinite(result) else None

    except (ValueError, TypeError):

        return None


def unit_number(value, unit):

    value = clean(value)

    if not value.endswith(unit):
        return None

    return number(value[:-len(unit)])


def parse_st(value):

    value = clean(value)

    match = re.fullmatch(
        r"(F|L)?(\d*\.\d+)",
        value
    )

    if not match:
        return None

    flag = match.group(1)

    st = number(match.group(2))

    if st is None or not 0 <= st <= 1:
        return None

    return {
        "value": -st if flag == "F" else st,
        "status": flag or "normal",
        "raw": value
    }


def fetch_text(url):

    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0"
        }
    )

    with urlopen(
        request,
        timeout=30
    ) as response:

        html = response.read().decode(
            "utf-8",
            errors="replace"
        )

        print("HTTP:", response.status)

    parser = RaceParser()

    parser.feed(html)
    parser.close()

    return parser.text, parser.attributes


def save_json(filename, data):

    with open(
        filename,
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


def find_index(values, label, start=0):

    for i in range(start, len(values)):

        if values[i] == label:
            return i

    return None


def value_after(values, label):

    index = find_index(values, label)

    if index is None:
        return None

    if index + 1 >= len(values):
        return None

    return values[index + 1]


# ==============================
# V9.7 HTML属性解析
# ==============================

def extract_weather_codes(attributes):

    wind_codes = set()

    direction_codes = set()

    weather_codes = set()

    for item in attributes:

        classes = (
            item["attrs"].get("class") or ""
        ).split()

        if "weather1_bodyUnitImage" not in classes:
            continue

        for value in classes:

            wind = re.fullmatch(
                r"is-wind(\d+)",
                value
            )

            direction = re.fullmatch(
                r"is-direction(\d+)",
                value
            )

            weather = re.fullmatch(
                r"is-weather(\d+)",
                value
            )

            if wind:
                wind_codes.add(
                    int(wind.group(1))
                )

            if direction:
                direction_codes.add(
                    int(direction.group(1))
                )

            if weather:
                weather_codes.add(
                    int(weather.group(1))
                )

    return {

        "wind_direction_code": (
            next(iter(wind_codes))
            if len(wind_codes) == 1
            else None
        ),

        "water_direction_code": (
            next(iter(direction_codes))
            if len(direction_codes) == 1
            else None
        ),

        "weather_code": (
            next(iter(weather_codes))
            if len(weather_codes) == 1
            else None
        )
    }


def html_diagnostics(attributes):

    keywords = [

        "wind",
        "weather",
        "direction",
        "propeller",
        "parts",
        "風向",
        "部品",
        "プロペラ"
    ]

    matched = []

    for item in attributes:

        values = " ".join(
            str(v)
            for v in item["attrs"].values()
        ).lower()

        if any(
            word in values
            for word in keywords
        ):

            matched.append(item)

    return {

        "status": "success",

        "attribute_count": len(attributes),

        "matched_count": len(matched),

        "attributes": matched
    }


# ==============================
# 開催情報設定
# ==============================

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


# ==============================
# 入力チェック
# ==============================

if not re.fullmatch(r"[0-9]{8}", today):

    raise ValueError("開催日の形式が不正です")

datetime.strptime(today, "%Y%m%d")

if not 1 <= int(stadium) <= 24:

    raise ValueError("開催場番号が不正です")

if not 1 <= race_no <= 12:

    raise ValueError("レース番号が不正です")

stadium = f"{int(stadium):02d}"

stadium_name = stadium_names[int(stadium) - 1]

print(f"===== データ取得 {VERSION} =====")

print("対象日:", today)

print("会場:", stadium_name)

print("レース:", f"{race_no}R")


# ==============================
# 出走表取得
# ==============================

base_url = "https://www.boatrace.jp/owpc/pc/race"

query = (
    f"?rno={race_no}"
    f"&jcd={stadium}"
    f"&hd={today}"
)

url = f"{base_url}/racelist{query}"

print("出走表URL:", url)

texts, race_attributes = fetch_text(url)

print("取得テキスト数:", len(texts))


# ==============================
# 選手データ構造化
# ==============================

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

    try:

        boat = int(clean(texts[boat_index]))

    except (ValueError, TypeError):

        continue

    if not 1 <= boat <= 6:
        continue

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
        boat,
        racer["name"]
    )


racers.sort(key=lambda x: x["boat"])


# ==============================
# 出走表品質チェック
# ==============================

missing_fields = []

validation_errors = []

boats = [r["boat"] for r in racers]

racer_ids = [r["racer_id"] for r in racers]


def add_error(boat, field, value, reason):

    validation_errors.append({

        "boat": boat,

        "field": field,

        "value": value,

        "reason": reason
    })


if len(racers) != 6:

    add_error(
        None,
        "racer_count",
        len(racers),
        "選手数異常"
    )


if boats != [1, 2, 3, 4, 5, 6]:

    add_error(
        None,
        "boats",
        boats,
        "艇番異常"
    )


if len(racer_ids) != len(set(racer_ids)):

    add_error(
        None,
        "racer_id",
        racer_ids,
        "登録番号重複"
    )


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


rate_pairs = [

    ("national_2rate", "national_3rate"),

    ("local_2rate", "local_3rate"),

    ("motor_2rate", "motor_3rate"),

    ("boat_2rate", "boat_3rate")
]


for racer in racers:

    boat = racer["boat"]

    for key, value in racer.items():

        if value is None or value == "":

            missing_fields.append({

                "boat": boat,

                "field": key
            })


    if racer["grade"] not in ["A1", "A2", "B1", "B2"]:

        add_error(
            boat,
            "grade",
            racer["grade"],
            "級別異常"
        )


    for field, pattern in [

        ("flying", r"F[0-9]+"),

        ("late", r"L[0-9]+")
    ]:

        if not re.fullmatch(pattern, racer[field]):

            add_error(
                boat,
                field,
                racer[field],
                "表記異常"
            )


    for field, limits in numeric_ranges.items():

        value = racer.get(field)

        if value is None:
            continue

        if not limits[0] <= value <= limits[1]:

            add_error(
                boat,
                field,
                value,
                "範囲外"
            )


    for field in ["motor_number", "boat_number"]:

        value = racer.get(field)

        if value is None:
            continue

        if value <= 0 or not value.is_integer():

            add_error(
                boat,
                field,
                value,
                "番号異常"
            )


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


print("===== 出走表品質チェック =====")

print("取得選手数:", len(racers))

print("取得艇番:", boats)

print("欠損項目数:", len(missing_fields))

print("異常値数:", len(validation_errors))

print("検証結果:", validation["status"])


# ==============================
# 基本JSON作成
# ==============================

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


save_json("prediction.json", result)


if not valid:

    print("===== 原因調査用データ =====")

    for i, text in enumerate(texts):

        if re.fullmatch(r"[0-9]{4}/?", clean(text)):

            for j in range(

                max(0, i - 2),

                min(len(texts), i + 21)
            ):

                print(j, repr(texts[j]))

    raise RuntimeError(
        "出走表データ品質チェック失敗"
    )


# ==============================
# 直前情報取得
# ==============================

print("\n===== 直前情報取得開始 =====")

before_url = f"{base_url}/beforeinfo{query}"

print("直前情報URL:", before_url)

try:

    before_texts, before_attributes = fetch_text(
        before_url
    )

except Exception as e:

    result["beforeinfo"] = {

        "status": "error",

        "structured": False,

        "error": str(e)
    }

    result["status"] = "incomplete"

    save_json("prediction.json", result)

    raise


print("直前情報テキスト数:", len(before_texts))

data = [clean(t) for t in before_texts]


# ==============================
# V9.7 HTML属性診断
# ==============================

print("===== HTML属性診断開始 =====")

diagnostics = html_diagnostics(
    before_attributes
)

weather_codes = extract_weather_codes(
    before_attributes
)

result["html_diagnostics"] = diagnostics

print(
    "HTML属性総数:",
    diagnostics["attribute_count"]
)

print(
    "該当属性数:",
    diagnostics["matched_count"]
)

print(
    "風向コード:",
    weather_codes["wind_direction_code"]
)

print(
    "水面方向コード:",
    weather_codes["water_direction_code"]
)

print(
    "天候コード:",
    weather_codes["weather_code"]
)

for item in diagnostics["attributes"]:

    print(json.dumps(
        item,
        ensure_ascii=False
    ))

print("===== HTML属性診断終了 =====")


# ==============================
# 診断データ保存
# ==============================

save_json(

    "beforeinfo_debug.json",

    {

        "version": VERSION,

        "date": today,

        "stadium": stadium_name,

        "stadium_code": stadium,

        "race_number": race_no,

        "status": "fetched",

        "text_count": len(before_texts),

        "raw_text": before_texts,

        "weather_codes": weather_codes,

        "html_diagnostics": diagnostics
    }
)


# ==============================
# 直前情報初期化
# ==============================

before_missing = []

before_errors = []

row_positions = {}

start_order = []


for racer in racers:

    racer["beforeinfo"] = {

        "weight": None,

        "adjustment_weight": None,

        "exhibition_time": None,

        "exhibition_st": None,

        "exhibition_st_status": None,

        "exhibition_st_raw": None,

        "exhibition_course": None,

        "tilt": None,

        "propeller_changed": None,

        "parts_exchange": None,

        "maintenance_raw": None,

        "previous_race": None,

        "previous_course": None,

        "previous_st": None,

        "previous_st_status": None,

        "previous_finish": None
    }


# ==============================
# 選手名・艇番照合
# ==============================

print("===== 直前情報選手照合 =====")

table_start = find_index(data, "調整重量")

table_end = find_index(data, "部品交換凡例")

if table_start is not None:

    if table_end is None:

        table_end = find_index(
            data,
            "スタート展示",
            table_start
        )

    if table_end is None:

        table_end = len(data)

    for racer in racers:

        boat = racer["boat"]

        name = clean(racer["name"])

        matches = []

        for i in range(table_start + 1, table_end - 1):

            if (

                data[i] == str(boat)

                and data[i + 1] == name
            ):

                matches.append(i)

        if len(matches) == 1:

            row_positions[boat] = matches[0]

            print("照合成功:", boat, name)

        else:

            before_errors.append({

                "boat": boat,

                "field": "racer_match",

                "reason": "選手照合失敗または重複"
            })


# ==============================
# 直前情報構造化
# ==============================

print("===== 直前情報構造化開始 =====")

positions = sorted(

    row_positions.items(),

    key=lambda item: item[1]
)


for index, (boat, start) in enumerate(positions):

    if index + 1 < len(positions):

        end = positions[index + 1][1]

    else:

        end = table_end

    block = data[start:end]

    racer = next(

        r for r in racers

        if r["boat"] == boat
    )

    info = racer["beforeinfo"]


    # 体重・展示タイム・チルト

    if len(block) >= 5:

        info["weight"] = unit_number(
            block[2], "kg"
        )

        exhibition = number(block[3])

        tilt = number(block[4])

        if exhibition is not None and 5 <= exhibition <= 10:

            info["exhibition_time"] = exhibition

        if tilt is not None and -1 <= tilt <= 3:

            info["tilt"] = tilt


    # 前走情報

    previous_race = value_after(block, "R")

    previous_course = value_after(block, "進入")

    previous_st = value_after(block, "ST")

    previous_finish = value_after(block, "着順")


    if previous_race is not None:

        if re.fullmatch(
            r"(?:[1-9]|1[0-2])",
            previous_race
        ):

            info["previous_race"] = int(
                previous_race
            )


    if previous_course is not None:

        if re.fullmatch(r"[1-6]", previous_course):

            info["previous_course"] = int(
                previous_course
            )


    if previous_st is not None:

        parsed = parse_st(previous_st)

        if parsed:

            info["previous_st"] = parsed["value"]

            info["previous_st_status"] = parsed["status"]


    if previous_finish is not None:

        info["previous_finish"] = previous_finish


    # 調整重量

    course_index = find_index(block, "進入")

    st_index = find_index(block, "ST")

    if course_index is not None and st_index is not None:

        if st_index == course_index + 3:

            candidate = number(
                block[course_index + 2]
            )

            if candidate is not None and 0 <= candidate <= 20:

                info["adjustment_weight"] = candidate


    # プロペラ変更・部品交換
    # 未確認情報はNoneとして保存

    previous_index = find_index(block, "R")

    if previous_index is not None and previous_index >= 5:

        maintenance = block[5:previous_index]

        info["maintenance_raw"] = maintenance

        if "新" in maintenance:

            info["propeller_changed"] = True

        parts = [

            value for value in maintenance

            if value != "新"
        ]

        if parts:

            info["parts_exchange"] = parts


    print(

        "直前情報取得:",

        boat,

        racer["name"],

        "展示:",

        info["exhibition_time"],

        "チルト:",

        info["tilt"]
    )


# ==============================
# スタート展示構造化
# ==============================

print("===== スタート展示取得 =====")

start_index = find_index(data, "スタート展示")

weather_index = None


if start_index is not None:

    for i in range(start_index + 1, len(data)):

        if data[i].startswith("水面気象情報"):

            weather_index = i

            break


if start_index is not None and weather_index is not None:

    start_block = data[start_index:weather_index]

    st_header = find_index(start_block, "ST")

    if st_header is not None:

        entries = start_block[st_header + 1:]

        if len(entries) == 12:

            parsed_entries = []

            for i in range(0, len(entries), 2):

                boat_raw = entries[i]

                st_raw = entries[i + 1]

                if not re.fullmatch(r"[1-6]", boat_raw):

                    continue

                parsed = parse_st(st_raw)

                if parsed is None:

                    continue

                parsed_entries.append(

                    (int(boat_raw), parsed)
                )

            entry_boats = [

                boat for boat, _ in parsed_entries
            ]

            if sorted(entry_boats) == [1, 2, 3, 4, 5, 6]:

                for course, (boat, parsed) in enumerate(

                    parsed_entries,

                    start=1
                ):

                    racer = next(

                        r for r in racers

                        if r["boat"] == boat
                    )

                    info = racer["beforeinfo"]

                    info["exhibition_st"] = parsed["value"]

                    info["exhibition_st_status"] = parsed["status"]

                    info["exhibition_st_raw"] = parsed["raw"]

                    info["exhibition_course"] = course

                    start_order.append(boat)

                    print(

                        "展示ST取得:",

                        boat,

                        parsed["raw"],

                        "表示順:",

                        course
                    )


# ==============================
# 水面気象情報構造化
# ==============================

print("===== 水面気象情報取得 =====")

weather = {

    "weather": None,

    "air_temperature": None,

    "water_temperature": None,

    "wind_speed": None,

    "wind_direction": None,

    "wave_height": None,

    "observation_race": None
}


if weather_index is not None:

    weather_end = find_index(

        data,

        "スタンド",

        weather_index
    )

    if weather_end is None:

        weather_end = min(

            len(data),

            weather_index + 20
        )

    weather_block = data[weather_index:weather_end]

    observation = re.search(

        r"(\d+)R時点",

        data[weather_index]
    )

    if observation:

        weather["observation_race"] = int(
            observation.group(1)
        )


    for label, field, unit in [

        ("気温", "air_temperature", "°C"),

        ("水温", "water_temperature", "°C"),

        ("風速", "wind_speed", "m"),

        ("波高", "wave_height", "cm")
    ]:

        raw = value_after(weather_block, label)

        if raw is not None:

            weather[field] = unit_number(
                raw, unit
            )


    for value in weather_block:

        if value in [

            "晴", "曇り", "曇", "雨",

            "雪", "霧", "小雨", "快晴"
        ]:

            weather["weather"] = value

            break


# V9.7 HTML属性統合

weather.update(weather_codes)


print(json.dumps(

    weather,

    ensure_ascii=False,

    indent=2
))


# ==============================
# 直前情報品質チェック
# ==============================

required_fields = [

    "weight",

    "exhibition_time",

    "exhibition_st",

    "exhibition_course",

    "tilt"
]


optional_missing = []


for racer in racers:

    boat = racer["boat"]

    info = racer["beforeinfo"]

    for field in required_fields:

        if info[field] is None:

            before_missing.append({

                "boat": boat,

                "field": field
            })


    for field, value in info.items():

        if field not in required_fields and value is None:

            optional_missing.append({

                "boat": boat,

                "field": field
            })


    ranges = {

        "weight": (30, 100),

        "adjustment_weight": (0, 20),

        "exhibition_time": (5, 10),

        "exhibition_st": (-1, 1),

        "exhibition_course": (1, 6),

        "tilt": (-1, 3)
    }

    for field, limits in ranges.items():

        value = info.get(field)

        if value is None:
            continue

        if not limits[0] <= value <= limits[1]:

            before_errors.append({

                "boat": boat,

                "field": field,

                "value": value,

                "reason": "数値範囲外"
            })


for field, value in weather.items():

    if value is None:

        optional_missing.append({

            "boat": None,

            "field": f"weather.{field}"
        })


# V9.7 気象数値チェック

weather_ranges = {

    "air_temperature": (-30, 60),

    "water_temperature": (-5, 50),

    "wind_speed": (0, 50),

    "wave_height": (0, 300),

    "observation_race": (1, 12)
}


for field, limits in weather_ranges.items():

    value = weather.get(field)

    if value is None:
        continue

    if not limits[0] <= value <= limits[1]:

        before_errors.append({

            "boat": None,

            "field": f"weather.{field}",

            "value": value,

            "reason": "気象数値範囲外"
        })


before_valid = (

    len(row_positions) == 6

    and sorted(start_order) == [1, 2, 3, 4, 5, 6]

    and not before_missing

    and not before_errors
)


before_validation = {

    "status": "PASS" if before_valid else "INCOMPLETE",

    "matched_racers": len(row_positions),

    "start_order": start_order,

    "missing_count": len(before_missing),

    "error_count": len(before_errors),

    "missing_fields": before_missing,

    "optional_missing_fields": optional_missing,

    "errors": before_errors
}


# ==============================
# HTML属性取得品質チェック
# ==============================

html_missing = [

    field

    for field, value in weather_codes.items()

    if value is None
]


html_validation = {

    "status": "PASS" if not html_missing else "INCOMPLETE",

    "missing_fields": html_missing,

    "weather_codes": weather_codes
}


result["html_diagnostics"]["validation"] = html_validation


# ==============================
# JSON統合
# ==============================

result["beforeinfo"] = {

    "status": "success" if before_valid else "incomplete",

    "structured": before_valid,

    "text_count": len(before_texts),

    "weather": weather,

    "validation": before_validation,

    "raw_text": before_texts
}


result["status"] = (

    "success"

    if valid and before_valid

    else "incomplete"
)


save_json("prediction.json", result)


# ==============================
# 取得結果表示
# ==============================

print("===== 直前情報取得結果 =====")


for racer in racers:

    print(

        racer["boat"],

        racer["name"]
    )

    print(json.dumps(

        racer["beforeinfo"],

        ensure_ascii=False,

        indent=2
    ))


# ==============================
# 最終結果
# ==============================

print("===== 最終処理結果 =====")

print("バージョン:", VERSION)

print("取得選手数:", len(racers))

print("取得艇番:", boats)

print("出走表検証:", validation["status"])

print("直前情報照合数:", len(row_positions))

print("展示進入表示順:", start_order)

print("直前情報欠損数:", len(before_missing))

print("直前情報異常値数:", len(before_errors))

print("直前情報欠損項目:", before_missing)

print("直前情報異常データ:", before_errors)

print("任意項目未取得:", optional_missing)

print("直前情報検証:", before_validation["status"])

print("HTML属性検証:", html_validation["status"])

print("HTML属性欠損:", html_missing)

print("風向コード:", weather["wind_direction_code"])

print("水面方向コード:", weather["water_direction_code"])

print("天候コード:", weather["weather_code"])

print("総合判定:", result["status"])

print("JSON保存完了")


if before_valid:

    print("6艇分の直前情報構造化成功")

    print(f"===== {VERSION} 正常終了 =====")

else:

    print("直前情報が未公開または解析不完全です")

    print("===== 直前情報診断データ =====")

    for index, value in enumerate(before_texts):

        print(index, repr(value))

    print(f"===== {VERSION} 不完全終了 =====")
# ==============================
# V9.8.1 レース結果取得診断
# ==============================

print("\n===== V9.8.1 結果取得診断開始 =====")

result_url = f"{base_url}/raceresult{query}"

print("結果ページURL:", result_url)

try:

    result_texts, result_attributes = fetch_text(
        result_url
    )

    print("結果テキスト数:", len(result_texts))

    print("HTML属性数:", len(result_attributes))

    print("===== 結果ページテキスト =====")

    for index, value in enumerate(result_texts):

        print(index, repr(value))

    keywords = [
        "result",
        "start",
        "time",
        "course",
        "着順",
        "決まり手",
        "進入"
    ]

    matched = []

    for item in result_attributes:

        values = " ".join(
            str(v)
            for v in item["attrs"].values()
        ).lower()

        if any(
            word in values
            for word in keywords
        ):

            matched.append(item)

    result_diagnostics = {

        "version": "V9.8.1",

        "date": today,

        "stadium": stadium_name,

        "stadium_code": stadium,

        "race_number": race_no,

        "status": "fetched",

        "text_count": len(result_texts),

        "attribute_count": len(result_attributes),

        "matched_count": len(matched),

        "raw_text": result_texts,

        "attributes": matched
    }

    save_json(
        "raceresult_debug.json",
        result_diagnostics
    )

    result["race_result_diagnostics"] = (
        result_diagnostics
    )

    save_json("prediction.json", result)

    print("===== 結果HTML属性診断 =====")

    for item in matched:

        print(json.dumps(
            item,
            ensure_ascii=False
        ))

    print("結果診断データ保存完了")

    print("===== V9.8.1 診断成功 =====")

except Exception as e:

    print("結果取得エラー:", str(e))

    result["race_result_diagnostics"] = {

        "status": "error",

        "error": str(e)
    }

    save_json("prediction.json", result)

    print("===== V9.8.1 診断失敗 =====")
