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
            text = data.strip()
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

print("選手データ構造化テスト")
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
    text = " ".join(text.split())

    match = re.fullmatch(r"(\d{4})\s*/", text)

    if match:
        texts.append(match.group(1))
        texts.append("/")
    else:
        texts.append(text)

print("取得テキスト数:", len(texts))

racers = []

print("===== 診断開始 =====")

for i in range(1, len(texts) - 20):

    if texts[i] == "3514":
        print("登録番号:", repr(texts[i]))
        print("艇番:", repr(texts[i - 1]))
        print("区切り:", repr(texts[i + 1]))
        print("級別:", repr(texts[i + 2]))
        print(
            "正規表現:",
            bool(re.fullmatch(r"\d{4}", texts[i]))
        )

print("===== 診断終了 =====")

for i in range(1, len(texts) - 20):

    if not re.fullmatch(r"\d{4}", texts[i]):
        continue

    if texts[i - 1] not in (
        "1", "2", "3", "4", "5", "6"
    ):
        continue

    if texts[i + 1] != "/":
        continue

    if texts[i + 2] not in (
        "A1", "A2", "B1", "B2"
    ):
        continue

    racer = {
        "boat": int(texts[i - 1]),
        "racer_id": int(texts[i]),
        "grade": texts[i + 2],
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

print("取得選手数:", len(racers))

for racer in racers:
    print(json.dumps(
        racer,
        ensure_ascii=False,
        indent=2
    ))

valid = [
    r["boat"] for r in racers
] == list(range(1, 7))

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

print("データ保存完了")

if not valid:
    print("抽出確認用データ:")

    for i, text in enumerate(texts):
        print(i, repr(text))

    raise RuntimeError(
        "6艇分の取得を確認できません"
    )

print("6艇分の構造化成功")
