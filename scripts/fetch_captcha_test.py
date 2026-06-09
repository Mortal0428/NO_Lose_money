import base64
import json
from urllib.request import Request, urlopen

import ddddocr

url = "http://oa.wytsoft.com/api/Login/captchCode"
request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
with urlopen(request, timeout=10) as response:
    raw = response.read().decode("utf-8")
    print("status:", response.status)
    print("headers:", dict(response.headers))

data = json.loads(raw)
img = base64.b64decode(data["data"])
ocr = ddddocr.DdddOcr(show_ad=False)
print("ocr:", ocr.classification(img))
try:
    probability = ocr.classification(img, probability=True)
    print("probability:", json.dumps(probability, ensure_ascii=False)[:2000])
except Exception as exc:
    print("probability_failed:", repr(exc))

with open("E:/no_lose/scripts/captcha_current.png", "wb") as file:
    file.write(img)
print("saved:", "E:/no_lose/scripts/captcha_current.png", len(img))