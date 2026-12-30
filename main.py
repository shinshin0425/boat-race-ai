import json
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from html.parser import HTMLParser

class RaceParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []
        self.links = []

    def handle_data(self, data):
        text = data.strip()
        if text:
            self.text.append(text)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)

today = datetime.now(ZoneInfo("Asia/Tokyo"))
date = today.strftime("%Y%m%d")

url = (
    "https://www.boatrace.jp/owpc/pc/race/racelist"
    "?rno=1&jcd=21&hd=" + date
)

print("出走表取得テスト")
print("対象日:", date)
print("対象会場: 芦屋")
print("対象レース: 1R")

request = Request(url)

with urlopen(request, timeout=30) as response:
    data = response.read()
    encoding = response.headers.get_content_charset() or "utf-8"
    html = data.decode(encoding, errors="replace")

parser = RaceParser()
parser.feed(html)

result = {
    "date": date,
    "stadium": "芦屋",
    "race_number": 1,
    "data_size": len(data),
    "text": parser.text,
    "links": parser.links
}

print("ページ取得成功")
print("データ容量:", len(data))
print("取得内容:")

for text in parser.text[:300]:
    print(text)

with open("prediction.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print("データ保存完了")
