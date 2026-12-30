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

print("===== データ取得 V6 =====")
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

racers = []

for i in range(1, len(texts) - 19):

    match = re.fullmatch(
        r"([0-9]{4})\s*/",
        texts[i]
    )

    if not match:
        continue

    boat = texts[i - 1]
    grade = texts[i + 1]

    if boat not in ["1", "2", "3", "4", "5", "6"]:
        continue

    if grade not in ["A1", "A2", "B1", "B2"]:
        continue

    racer = {
        "boat": int(boat),
        "racer_id": int(match.group(1)),
        "grade": grade,
        "name": texts[i + 2],
        "branch": texts[i + 3],
        "age_weight": texts[i + 4],
        "flying": texts[i + 5],
        "late": texts[i + 6],
        "average_st": number(texts[i + 7]),
        "national_win_rate": number(texts[i + 8]),
        "national_2rate": number(texts[i + 9]),
        "national_3rate": number(texts[i + 10]),
        "local_win_rate": number(texts[i + 11]),
        "local_2rate": number(texts[i + 12]),
        "local_3rate": number(texts[i + 13]),
        "motor_number": number(texts[i + 14]),
        "motor_2rate": number(texts[i + 15]),
        "motor_3rate": number(texts[i + 16]),
        "boat_number": number(texts[i + 17]),
        "boat_2rate": number(texts[i + 18]),
        "boat_3rate": number(texts[i + 19])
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
    "version": "V6",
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

if valid:
    print("6艇分の構造化成功")
else:
    raise RuntimeError(
        f"取得選手数が不正です: {len(racers)}"
    )
