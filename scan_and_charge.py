import re
import cv2
import easyocr
import requests

API_URL = "http://127.0.0.1:8000/toll/scan"
IMAGE_PATH = "images/car1.jpeg"

DICT_CHAR_TO_INT = {'O': '0', 'I': '1', 'J': '3', 'A': '4', 'G': '6', 'S': '5', 'Z': '2'}
DICT_INT_TO_CHAR = {'0': 'O', '1': 'I', '3': 'J', '4': 'A', '6': 'G', '5': 'S', '2': 'Z'}


def clean_indian_plate(raw_text):
    text = re.sub(r'[^A-Z0-9]', '', raw_text.upper())
    if len(text) == 11:
        text = text[:10]
    if len(text) == 10:
        chars = list(text)
        for i in [0, 1, 4, 5]:
            if chars[i] in DICT_INT_TO_CHAR:
                chars[i] = DICT_INT_TO_CHAR[chars[i]]
        for i in [2, 3, 6, 7, 8, 9]:
            if chars[i] in DICT_CHAR_TO_INT:
                chars[i] = DICT_CHAR_TO_INT[chars[i]]
        return ''.join(chars)
    return text


def is_valid_plate(plate):
    return bool(re.match(r'^[A-Z]{2}[0-9]{2}[A-Z]{1,2}[0-9]{4}$', plate))


# 1. Read image and run OCR
reader = easyocr.Reader(['en'], gpu=False)
img = cv2.imread(IMAGE_PATH)
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
enhanced = cv2.convertScaleAbs(gray, alpha=1.5, beta=10)
results = reader.readtext(enhanced)

# 2. Extract plate and call FastAPI toll endpoint
detected_plate = None
for (_, text, _) in results:
    cleaned = clean_indian_plate(text)
    if is_valid_plate(cleaned):
        detected_plate = cleaned
        break

if not detected_plate:
    print("No valid Indian number plate detected.")
    exit()

print(f"Detected Plate: {detected_plate}")
response = requests.post(API_URL, json={"plate_number": detected_plate})
print("API Response:", response.status_code, response.json())