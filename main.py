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

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = False

    def handle_data(self, data):
        if not self.skip:
            text = " ".join(data.split())
            if text:
                self.text.append(text)


def number(value):
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


today = datetime.now(
    ZoneInfo("Asia/Tokyo")
).strftime("%Y%m%d")

url = (
    "https://www.boatrace.jp/owpc/pc/race/racelist"
    f"?rno=1&jcd=21&hd={today}"
)

print("===== データ取得テスト V4 =====")
print("対象日:", today)
print("対象会場: 芦屋")
print("対象レース: 1R")

request = Request(url)

with urlopen(request, timeout=30) as response:
    html = response.read().decode(
        "utf-8", errors="replace"
    )

parser = RaceParser()
parser.feed(html)

texts = []

for text in parser.text:

    match = re.fullmatch(r"([0-9]{4})\s*/", text)

    if match:
        texts.extend([match.group(1), "/"])
    else:
        texts.append(text)

print("取得テキスト数:", len(texts))

racers = []

for i in range(1, len(texts) - 20):

    boat = texts[i - 1]
    racer_id = texts[i]
    separator = texts[i + 1]
    grade = texts[i + 2]

    if (
        len(racer_id) == 4
        and racer_id.isascii()
        and racer_id.isdigit()
        and boat in ["1", "2", "3", "4", "5", "6"]
        and separator == "/"
        and grade in ["A1", "A2", "B1", "B2"]
    ):

        print("選手発見:", boat, racer_id, grade)

        racer = {
            "boat": int(boat),
            "racer_id": int(racer_id),
            "grade": grade,
            "name": texts[i + 3],
            "branch": texts[i + 4],
            "age_weight": texts[i + 5],
            "flying": texts[i + 6],
            "late": texts[i + 7],
            "average_st": number(texts[i + 8]),
            "national_win_rate": number(texts[i + 9]),
            "national_2rate": number(texts[i + 10]),
            "national_3rate": number(texts[i + 11]),
            "local_win_rate": number(texts[i + 12]),
            "local_2rate": number(texts[i + 13]),
            "local_3rate": number(texts[i + 14]),
            "motor_number": number(texts[i + 15]),
            "motor_2rate": number(texts[i + 16]),
            "motor_3rate": number(texts[i + 17]),
            "boat_number": number(texts[i + 18]),
            "boat_2rate": number(texts[i + 19]),
            "boat_3rate": number(texts[i + 20])
        }

        racers.append(racer)

racers.sort(key=lambda x: x["boat"])

print("===== 取得結果 =====")
print("取得選手数:", len(racers))

for racer in racers:
    print(json.dumps(
        racer,
        ensure_ascii=False,
        indent=2
    ))

valid = (
    [r["boat"] for r in racers]
    == [1, 2, 3, 4, 5, 6]
)

result = {
    "date": today,
    "stadium": "芦屋",
    "race_number": 1,
    "status": "success" if valid else "incomplete",
    "racers": racers
}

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

print("JSON保存完了")

if not valid:
    raise RuntimeError(
        f"取得選手数が不正です: {len(racers)}"
    )

print("6艇分の構造化成功")
