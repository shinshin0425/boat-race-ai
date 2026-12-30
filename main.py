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


today = datetime.now(
    ZoneInfo("Asia/Tokyo")
).strftime("%Y%m%d")

url = (
    "https://www.boatrace.jp/owpc/pc/race/racelist"
    f"?rno=1&jcd=21&hd={today}"
)

print("===== デバッグテスト V5 =====")
print("対象日:", today)
print("会場: 芦屋")
print("レース: 1R")
print("URL:", url)

request = Request(
    url,
    headers={
        "User-Agent": "Mozilla/5.0"
    }
)

with urlopen(request, timeout=30) as response:
    html = response.read().decode(
        "utf-8", errors="replace"
    )
    print("HTTPステータス:", response.status)
    print("取得先:", response.geturl())

parser = RaceParser()
parser.feed(html)

print("取得テキスト数:", len(parser.text))

print("===== 全取得データ =====")

for i, text in enumerate(parser.text):
    print(f"{i:04d}: {text}")

print("===== デバッグ完了 =====")
