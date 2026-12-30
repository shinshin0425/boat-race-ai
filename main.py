import json
import re
import unicodedata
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
            text = unicodedata.normalize(
                "NFKC", data
            )

            text = " ".join(text.split())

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

print("===== データ取得 V7 =====")
print("対象日:", today)
print("会場: 芦屋")
print("レース: 1R")

request = Request(
    url,
    headers={"User-Agent": "Mozilla/5.0"}
)

with urlopen(request, timeout=30) as response:
    html = response.read().decode(
        "utf-8", errors="replace"
    )
    print("HTTP:", response.status)

parser = RaceParser()
parser.feed(html)

texts = parser.text

print("取得テキスト数:", len(texts))

racers = []

for i in range(2, len(texts) - 18):

    grade = texts[i]

    if grade not in ["A1", "A2", "B1", "B2"]:
        continue

    print("級別発見:", i, grade)
    print("前方データ:", repr(texts[i-2:i]))
    print("後方データ:", repr(texts[i+1:i+7]))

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
        print("登録番号の認識失敗")
        continue

    boat = texts[boat_index]

    if boat not in ["1", "2", "3", "4", "5", "6"]:
        print("艇番の認識失敗:", repr(boat))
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

racers.sort(key=lambda x: x["boat"])

valid = (
    [r["boat"] for r in racers]
    == [1, 2, 3, 4, 5, 6]
)

result = {
    "version": "V7",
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
else:
    print("構造化未完了")
    print("===== 原因調査用データ =====")

    for i, text in enumerate(texts):
        if re.search(r"[0-9]{4}", text):
            print(i, repr(text))

    raise RuntimeError(
        f"取得選手数が不正です: {len(racers)}"
    )
