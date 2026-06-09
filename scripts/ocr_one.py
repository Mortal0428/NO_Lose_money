import base64, ddddocr, re, sys
b64 = open(sys.argv[1], "r").read().strip().strip('"')
img = base64.b64decode(b64)
ocr = ddddocr.DdddOcr(show_ad=False)
text = ocr.classification(img)
print(re.sub(r"\D", "", text))