import json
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

today = datetime.now(
    ZoneInfo("Asia/Tokyo")
).strftime("%Y%m%d")

url = (
    "https://www.boatrace.jp/owpc/pc/race/racelist"
    f"?rno=1&jcd=21&hd={today}"
)

print("出走表データ抽出テスト")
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

print("ページ取得成功")
print("取得テキスト数:", len(parser.text))

for text in parser.text:
    print(text)

result = {
    "date": today,
    "stadium": "芦屋",
    "race_number": 1,
    "status": "extraction_test",
    "text": parser.text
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
