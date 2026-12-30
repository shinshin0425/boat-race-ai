import json
from datetime import datetime, timezone
from urllib.request import Request, urlopen

url = "https://www.boatrace.jp/"

result = {
    "created_at": datetime.now(timezone.utc).isoformat(),
    "status": "connection_test"
}

print("ボートレースデータ取得テスト")

try:
    request = Request(url)

    with urlopen(request, timeout=30) as response:
        data = response.read()
        result["http_status"] = response.status
        result["data_size"] = len(data)

    print("接続成功")
    print("取得サイズ:", len(data))

except Exception as e:
    result["error"] = str(e)
    print("接続失敗:", e)

with open("prediction.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print("テスト結果を保存しました")
