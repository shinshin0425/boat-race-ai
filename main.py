import os
import json
import re
import math
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from html.parser import HTMLParser

VERSION = "V9.9.5"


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

    temporary = filename + ".tmp"

    with open(
        temporary,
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

    os.replace(temporary, filename)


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


def print_json(data):

    print(json.dumps(
        data,
        ensure_ascii=False,
        indent=2
    ))


# ==============================
# HTML属性解析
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
                r"is-wind(\d+)", value
            )

            direction = re.fullmatch(
                r"is-direction(\d+)", value
            )

            weather = re.fullmatch(
                r"is-weather(\d+)", value
            )

            if wind:
                wind_codes.add(int(wind.group(1)))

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

        if any(word in values for word in keywords):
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

if not re.fullmatch(r"[0-9]{8}", today):
    raise ValueError("開催日の形式が不正です")

datetime.strptime(today, "%Y%m%d")

if not 1 <= int(stadium) <= 24:
    raise ValueError("開催場番号が不正です")

if not 1 <= race_no <= 12:
    raise ValueError("レース番号が不正です")

stadium = f"{int(stadium):02d}"

stadium_name = stadium_names[int(stadium) - 1]

base_url = "https://www.boatrace.jp/owpc/pc/race"

query = (
    f"?rno={race_no}"
    f"&jcd={stadium}"
    f"&hd={today}"
)

metadata = {
    "version": VERSION,
    "date": today,
    "stadium": stadium_name,
    "stadium_code": stadium,
    "race_number": race_no
}

print(f"===== データ取得 {VERSION} =====")
print("対象日:", today)
print("会場:", stadium_name)
print("レース:", f"{race_no}R")


# ==============================
# 出走表取得
# ==============================

url = f"{base_url}/racelist{query}"

print("出走表URL:", url)

try:
    texts, race_attributes = fetch_text(url)
except Exception as e:
    save_json("prediction.json", {
        **metadata, "status": "error", "error": str(e),
        "validation": {"status": "FAIL"}, "racers": []
    })
    raise

print("取得テキスト数:", len(texts))

racers = []
average_st_raw = {}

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

    average_st_raw[boat] = clean(texts[i + 6])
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

    print("選手取得成功:", boat, racer["name"])

racers.sort(key=lambda x: x["boat"])


# ==============================
# 出走表品質チェック
# ==============================

missing_fields = []
reported_missing_fields = []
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
        None, "racer_count",
        len(racers), "選手数異常"
    )

if boats != [1, 2, 3, 4, 5, 6]:

    add_error(
        None, "boats",
        boats, "艇番異常"
    )

if len(racer_ids) != len(set(racer_ids)):

    add_error(
        None, "racer_id",
        racer_ids, "登録番号重複"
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

            if key == "average_st" and average_st_raw.get(boat) == "-":
                reported_missing_fields.append({"boat": boat, "field": key, "raw": "-"})
                continue

            missing_fields.append({
                "boat": boat,
                "field": key
            })

    for field, pattern in [
        ("flying", r"F[0-9]+"),
        ("late", r"L[0-9]+")
    ]:

        if not re.fullmatch(pattern, racer[field]):

            add_error(
                boat, field,
                racer[field], "表記異常"
            )

    for field, limits in numeric_ranges.items():

        value = racer.get(field)

        if value is None:
            continue

        if not limits[0] <= value <= limits[1]:

            add_error(
                boat, field, value, "範囲外"
            )

    for field in ["motor_number", "boat_number"]:

        value = racer.get(field)

        if value is None:
            continue

        if value <= 0 or not value.is_integer():

            add_error(
                boat, field, value, "番号異常"
            )

    for rate2, rate3 in rate_pairs:

        value2 = racer.get(rate2)
        value3 = racer.get(rate3)

        if value2 is None or value3 is None:
            continue

        if value2 > value3:

            add_error(
                boat, rate2, value2,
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
    "reported_missing_fields": reported_missing_fields,
    "error_count": len(validation_errors),
    "missing_fields": missing_fields,
    "errors": validation_errors
}

result = {
    **metadata,
    "status": "success" if valid else "incomplete",
    "missing_fields": missing_fields,
    "validation": validation,
    "racers": racers
}

save_json("prediction.json", result)

print("===== 出走表品質チェック =====")
print_json(validation)

if not valid:

    print("===== 原因調査用データ =====")

    for i, text in enumerate(texts):

        if re.fullmatch(r"[0-9]{4}/?", clean(text)):

            for j in range(
                max(0, i - 2),
                min(len(texts), i + 21)
            ):

                print(j, repr(texts[j]))

    raise RuntimeError("出走表データ品質チェック失敗")


# ==============================
# 気象情報共通解析
# ==============================

def parse_weather(data, attributes):

    weather = {
        "weather": None,
        "air_temperature": None,
        "water_temperature": None,
        "wind_speed": None,
        "wind_direction": None,
        "wave_height": None,
        "observation_race": None
    }

    weather_index = next(
        (
            i for i, value in enumerate(data)
            if value.startswith("水面気象情報")
        ),
        None
    )

    if weather_index is not None:

        weather_end = find_index(
            data, "スタンド", weather_index
        )

        if weather_end is None:

            weather_end = min(
                len(data), weather_index + 20
            )

        block = data[weather_index:weather_end]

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

            raw = value_after(block, label)

            if raw is not None:

                weather[field] = unit_number(
                    raw, unit
                )

        for value in block:

            if value in [
                "晴", "曇", "曇り", "雨",
                "雪", "霧", "小雨", "快晴"
            ]:

                weather["weather"] = value
                break

    weather.update(
        extract_weather_codes(attributes)
    )

    return weather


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

data = [clean(t) for t in before_texts]

diagnostics = html_diagnostics(
    before_attributes
)

weather_codes = extract_weather_codes(
    before_attributes
)

result["html_diagnostics"] = diagnostics

save_json(
    "beforeinfo_debug.json",
    {
        **metadata,
        "status": "fetched",
        "text_count": len(before_texts),
        "raw_text": before_texts,
        "weather_codes": weather_codes,
        "html_diagnostics": diagnostics
    }
)

print("直前情報テキスト数:", len(before_texts))
print("HTML属性総数:", diagnostics["attribute_count"])
print("該当属性数:", diagnostics["matched_count"])
print_json(weather_codes)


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
# 選手照合
# ==============================

table_start = find_index(data, "調整重量")

table_end = find_index(data, "部品交換凡例")

if table_start is not None:

    if table_end is None:

        table_end = find_index(
            data, "スタート展示", table_start
        )

    if table_end is None:
        table_end = len(data)

    for racer in racers:

        boat = racer["boat"]
        name = clean(racer["name"])

        matches = []

        for i in range(
            table_start + 1, table_end - 1
        ):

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

positions = sorted(
    row_positions.items(),
    key=lambda item: item[1]
)

racer_map = {
    r["boat"]: r for r in racers
}

for index, (boat, start) in enumerate(positions):

    if index + 1 < len(positions):

        end = positions[index + 1][1]

    else:

        end = table_end

    block = data[start:end]

    racer = racer_map[boat]

    info = racer["beforeinfo"]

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

    previous_race = value_after(block, "R")
    previous_course = value_after(block, "進入")
    previous_st = value_after(block, "ST")
    previous_finish = value_after(block, "着順")

    if previous_race is not None:

        if re.fullmatch(
            r"(?:[1-9]|1[0-2])",
            previous_race
        ):

            info["previous_race"] = int(previous_race)

    if previous_course is not None:

        if re.fullmatch(r"[1-6]", previous_course):

            info["previous_course"] = int(previous_course)

    if previous_st is not None:

        parsed = parse_st(previous_st)

        if parsed:

            info["previous_st"] = parsed["value"]

            info["previous_st_status"] = parsed["status"]

    if previous_finish is not None:

        info["previous_finish"] = previous_finish

    course_index = find_index(block, "進入")

    st_index = find_index(block, "ST")

    if course_index is not None and st_index is not None:

        if st_index == course_index + 3:

            candidate = number(
                block[course_index + 2]
            )

            if candidate is not None and 0 <= candidate <= 20:

                info["adjustment_weight"] = candidate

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
# スタート展示
# ==============================

start_index = find_index(data, "スタート展示")

weather_index = None

if start_index is not None:

    for i in range(start_index + 1, len(data)):

        if data[i].startswith("水面気象情報"):

            weather_index = i
            break

if start_index is not None and weather_index is not None:

    block = data[start_index:weather_index]

    st_header = find_index(block, "ST")

    if st_header is not None:

        entries = block[st_header + 1:]

        if len(entries) == 12:

            parsed_entries = []

            for i in range(0, len(entries), 2):

                boat_raw = entries[i]

                if not re.fullmatch(r"[1-6]", boat_raw):
                    continue

                parsed = parse_st(entries[i + 1])

                if parsed is not None:

                    parsed_entries.append(
                        (int(boat_raw), parsed)
                    )

            entry_boats = [
                boat for boat, _ in parsed_entries
            ]

            if sorted(entry_boats) == [1, 2, 3, 4, 5, 6]:

                for course, (boat, parsed) in enumerate(
                    parsed_entries, start=1
                ):

                    info = racer_map[boat]["beforeinfo"]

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
# 直前気象情報
# ==============================

weather = parse_weather(
    data, before_attributes
)

print("===== 水面気象情報 =====")
print_json(weather)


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

ranges = {
    "weight": (30, 100),
    "adjustment_weight": (0, 20),
    "exhibition_time": (5, 10),
    "exhibition_st": (-1, 1),
    "exhibition_course": (1, 6),
    "tilt": (-1, 3)
}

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

weather_ranges = {
    "air_temperature": (-30, 60),
    "water_temperature": (-5, 50),
    "wind_speed": (0, 50),
    "wave_height": (0, 300),
    "observation_race": (1, 12)
}

for field, value in weather.items():

    if value is None:

        optional_missing.append({
            "boat": None,
            "field": f"weather.{field}"
        })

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

html_missing = [
    field for field, value in weather_codes.items()
    if value is None
]

html_validation = {
    "status": "PASS" if not html_missing else "INCOMPLETE",
    "missing_fields": html_missing,
    "weather_codes": weather_codes
}

result["html_diagnostics"]["validation"] = html_validation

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

print("===== 直前情報取得結果 =====")

for racer in racers:

    print(racer["boat"], racer["name"])

    print_json(racer["beforeinfo"])

print("===== レース前情報検証 =====")
print("出走表検証:", validation["status"])
print("直前情報検証:", before_validation["status"])
print("HTML属性検証:", html_validation["status"])
print("直前情報欠損数:", len(before_missing))
print("直前情報異常数:", len(before_errors))
print("展示進入表示順:", start_order)
print("総合判定:", result["status"])
print("prediction.json 保存完了")

if not before_valid:

    print("===== 直前情報診断 =====")

    for index, value in enumerate(before_texts):

        print(index, repr(value))


# ==============================
# V9.9.5 レース結果取得
# ==============================

print("\n===== V9.9.5 結果取得開始 =====")

result_url = f"{base_url}/raceresult{query}"

print("結果ページURL:", result_url)

race_result = {
    **metadata,
    "status": "incomplete",
    "finish_order": [],
    "racers": [],
    "winning_technique": None,
    "payouts": {},
    "weather": {},
    "validation": {}
}

errors = []

techniques = [
    "逃げ",
    "差し",
    "まくり",
    "まくり差し",
    "抜き",
    "恵まれ"
]

try:

    result_texts, result_attributes = fetch_text(
        result_url
    )

    result_data = [
        clean(t) for t in result_texts
    ]

    save_json(
        "raceresult_debug.json",
        {
            **metadata,
            "text_count": len(result_texts),
            "attribute_count": len(result_attributes),
            "raw_text": result_texts,
            "attributes": result_attributes
        }
    )

    print("結果テキスト数:", len(result_texts))

    # ==============================
    # 確定着順
    # ==============================

    finish_start = find_index(
        result_data, "レースタイム"
    )

    finish_end = find_index(
        result_data, "スタート情報"
    )

    result_racers = []

    if (
        finish_start is not None
        and finish_end is not None
        and finish_start < finish_end
    ):

        block = result_data[
            finish_start + 1:finish_end
        ]

        i = 0

        while i + 3 < len(block):

            rank = block[i]
            boat_raw = block[i + 1]
            registration = block[i + 2]
            name = block[i + 3]

            if not (
                re.fullmatch(r"[1-6]", rank)
                and re.fullmatch(r"[1-6]", boat_raw)
                and re.fullmatch(r"\d{4}", registration)
            ):

                errors.append({
                    "field": "finish_row",
                    "raw": block[i:i + 4]
                })

                break

            boat = int(boat_raw)
            racer_id = int(registration)

            race_time = None
            race_time_seconds = None

            i += 4

            if i < len(block):

                time_match = re.fullmatch(
                    r"(\d+)'([0-5]\d)\"(\d)",
                    block[i]
                )

                if time_match:

                    race_time = block[i]

                    race_time_seconds = round(
                        int(time_match.group(1)) * 60
                        + int(time_match.group(2))
                        + int(time_match.group(3)) / 10,
                        1
                    )

                    i += 1

            expected = racer_map.get(boat)

            if (
                expected is None
                or expected["racer_id"] != racer_id
                or clean(expected["name"]) != name
            ):

                errors.append({
                    "boat": boat,
                    "field": "racer_match",
                    "reason": "選手照合不一致"
                })

            result_racers.append({
                "finish": int(rank),
                "boat": boat,
                "racer_id": racer_id,
                "name": name,
                "race_time": race_time,
                "race_time_seconds": race_time_seconds,
                "actual_st": None,
                "actual_st_status": None,
                "actual_st_raw": None
            })

        if i != len(block):

            errors.append({
                "field": "finish_table",
                "reason": "未解析データあり",
                "raw": block[i:]
            })

    else:

        errors.append({
            "field": "finish_table",
            "reason": "結果未公開または構造未対応"
        })

    # ==============================
    # 本番ST
    # ==============================

    start_begin = find_index(
        result_data, "スタート情報"
    )

    start_end = find_index(
        result_data, "勝式"
    )

    start_entries = {}

    if (
        start_begin is not None
        and start_end is not None
        and start_begin < start_end
    ):

        block = result_data[
            start_begin + 1:start_end
        ]

        if len(block) == 12:

            for i in range(0, len(block), 2):

                boat_raw = block[i]
                raw_st = block[i + 1]

                if not re.fullmatch(r"[1-6]", boat_raw):
                    continue

                for technique in sorted(
                    techniques,
                    key=len,
                    reverse=True
                ):

                    if raw_st.endswith(technique):

                        raw_st = raw_st[:-len(technique)]

                        break

                parsed = parse_st(raw_st)

                if parsed:

                    boat = int(boat_raw)

                    if boat in start_entries:

                        errors.append({
                            "boat": boat,
                            "field": "actual_st",
                            "reason": "艇番重複"
                        })

                    start_entries[boat] = parsed

    for racer in result_racers:

        parsed = start_entries.get(
            racer["boat"]
        )

        if parsed:

            racer["actual_st"] = parsed["value"]

            racer["actual_st_status"] = parsed["status"]

            racer["actual_st_raw"] = parsed["raw"]

        else:

            errors.append({
                "boat": racer["boat"],
                "field": "actual_st",
                "reason": "本番ST未取得"
            })

    # ==============================
    # 決まり手
    # ==============================

    technique = value_after(
        result_data, "決まり手"
    )

    if technique in techniques:

        race_result["winning_technique"] = technique

    else:

        errors.append({
            "field": "winning_technique",
            "reason": "決まり手未取得"
        })

    # ==============================
    # 払戻金・人気取得
    # ==============================

    payout_types = {
        "3連単": ("trifecta", 3, "-", True),
        "3連複": ("trio", 3, "=", True),
        "2連単": ("exacta", 2, "-", True),
        "2連複": ("quinella", 2, "=", True),
        "拡連複": ("wide", 2, "=", True),
        "単勝": ("win", 1, None, False),
        "複勝": ("place", 1, None, False)
    }

    payouts = {}

    payout_start = find_index(
        result_data, "勝式"
    )

    payout_end = next(
        (
            i for i, value in enumerate(result_data)
            if value.startswith("水面気象情報")
            and payout_start is not None
            and i > payout_start
        ),
        None
    )

    if payout_start is not None and payout_end is not None:

        payout_block = result_data[
            payout_start + 1:payout_end
        ]

        positions = [
            (i, value)
            for i, value in enumerate(payout_block)
            if value in payout_types
        ]

        for index, (start, label) in enumerate(positions):

            end = (
                positions[index + 1][0]
                if index + 1 < len(positions)
                else len(payout_block)
            )

            block = payout_block[start + 1:end]

            key, count, separator, has_popularity = (
                payout_types[label]
            )

            entries = []

            i = 0

            while i < len(block):

                combination = []

                start_position = i

                for j in range(count):

                    if i >= len(block):
                        break

                    if not re.fullmatch(r"[1-6]", block[i]):
                        break

                    combination.append(int(block[i]))

                    i += 1

                    if j < count - 1:

                        if i >= len(block):
                            break

                        if block[i] != separator:
                            break

                        i += 1

                if (
                    len(combination) != count
                    or len(set(combination)) != count
                    or i >= len(block)
                ):

                    errors.append({
                        "field": f"payouts.{key}",
                        "reason": "組番解析失敗",
                        "raw": block[start_position:]
                    })

                    break

                money = re.fullmatch(
                    r"[¥￥]([\d,]+)",
                    block[i]
                )

                if not money:

                    errors.append({
                        "field": f"payouts.{key}",
                        "reason": "払戻金解析失敗",
                        "raw": block[i:]
                    })

                    break

                amount = int(
                    money.group(1).replace(",", "")
                )

                i += 1

                popularity = None

                if has_popularity:

                    if (
                        i < len(block)
                        and re.fullmatch(r"\d+", block[i])
                    ):

                        popularity = int(block[i])

                        i += 1

                    else:

                        errors.append({
                            "field": f"payouts.{key}",
                            "reason": "人気順位未取得"
                        })

                        break

                entries.append({
                    "combination": combination,
                    "payout_yen": amount,
                    "popularity": popularity
                })

            payouts[key] = entries

    race_result["payouts"] = payouts

    for label, config in payout_types.items():

        key = config[0]

        if not payouts.get(key):

            errors.append({
                "field": f"payouts.{key}",
                "reason": "払戻データ未取得"
            })

    # ==============================
    # 確定時気象情報
    # ==============================

    result_weather = parse_weather(
        result_data,
        result_attributes
    )

    # ==============================
    # 確定結果品質チェック
    # ==============================

    result_racers.sort(
        key=lambda r: r["finish"]
    )

    finish_order = [
        r["boat"] for r in result_racers
    ]

    finish_ranks = [
        r["finish"] for r in result_racers
    ]

    if sorted(finish_order) != [1, 2, 3, 4, 5, 6]:

        errors.append({
            "field": "finish_order",
            "reason": "艇番不足または重複"
        })

    if finish_ranks != [1, 2, 3, 4, 5, 6]:

        errors.append({
            "field": "finish_ranks",
            "reason": "着順異常または特殊結果"
        })

    if sorted(start_entries) != [1, 2, 3, 4, 5, 6]:

        errors.append({
            "field": "actual_st",
            "reason": "本番ST不足"
        })

    # 通常結果における払戻組番との照合

    if len(finish_order) == 6:

        expected_combinations = {
            "trifecta": finish_order[:3],
            "exacta": finish_order[:2],
            "win": finish_order[:1]
        }

        for key, expected in expected_combinations.items():

            entries = payouts.get(key, [])

            if not any(
                entry["combination"] == expected
                for entry in entries
            ):

                errors.append({
                    "field": f"payouts.{key}",
                    "reason": "確定着順との不一致"
                })

    result_valid = not errors

    race_result["racers"] = result_racers

    race_result["finish_order"] = finish_order

    race_result["weather"] = result_weather

    if finish_start is None and finish_end is None:

        race_result["status"] = "unavailable"

    else:

        race_result["status"] = (
            "success"
            if result_valid
            else "incomplete"
        )

    race_result["validation"] = {
        "status": (
            "PASS"
            if result_valid
            else "INCOMPLETE"
        ),
        "racer_count": len(result_racers),
        "error_count": len(errors),
        "errors": errors
    }

    # ==============================
    # 確定結果独立保存
    # ==============================

    save_json(
        "result.json",
        race_result
    )

    print("===== 確定結果構造化 =====")

    print_json(race_result)

    print("確定着順:", finish_order)

    print(
        "決まり手:",
        race_result["winning_technique"]
    )

    print("結果取得選手数:", len(result_racers))

    print("結果異常数:", len(errors))

    print(
        "結果品質チェック:",
        race_result["validation"]["status"]
    )

    print("result.json 保存完了")

    if not result_valid:

        print("===== 結果診断テキスト =====")

        for index, value in enumerate(result_texts):

            print(index, repr(value))

except Exception as e:

    race_result["status"] = "error"

    race_result["error"] = str(e)
    race_result["validation"] = {"status": "ERROR"}

    save_json(
        "result.json",
        race_result
    )

    print("結果取得エラー:", str(e))


# ==============================
# 最終処理結果
# ==============================

print("\n===== 最終処理結果 =====")

print("バージョン:", VERSION)

print("対象日:", today)

print("会場:", stadium_name)

print("レース:", f"{race_no}R")

print("出走表検証:", validation["status"])

print("直前情報検証:", before_validation["status"])

print("HTML属性検証:", html_validation["status"])

print("確定結果状態:", race_result["status"])

print(
    "確定結果検証:",
    race_result["validation"].get("status")
)

print("確定着順:", race_result["finish_order"])

print("保存ファイル:")
print("prediction.json")
print("beforeinfo_debug.json")
print("result.json")
print("raceresult_debug.json")

print(f"===== {VERSION} 処理終了 =====")
