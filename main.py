import json
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from html.parser import HTMLParser

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.title = ""
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data

url = "https://www.boatrace.jp/"

request = Request(url)

with urlopen(request, timeout=30) as response:
    data = response.read()
    encoding = response.headers.get_content_charset() or "utf-8"
    html = data.decode(encoding, errors="replace")

parser = PageParser()
parser.feed(html)

result = {
    "created_at": datetime.now(timezone.utc).isoformat(),
    "status": "page_test",
    "title": parser.title,
    "data_size": len(data),
    "link_count": len(parser.links),
    "links": parser.links
}

print("ページ取得成功")
print("タイトル:", parser.title)
print("データ容量:", len(data))
print("リンク数:", len(parser.links))

with open("prediction.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print("データ保存完了")
