import re
import time
import cv2
import easyocr
import requests

API_URL = "http://127.0.0.1:8000/toll/scan"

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


print("Loading EasyOCR... (first time takes a few seconds)")
reader = easyocr.Reader(['en'], gpu=False)

# 1 = MacBook built-in camera
cap = cv2.VideoCapture(1)
if not cap.isOpened():
    print("Error: Could not open camera. Check macOS Camera Permissions for VS Code / Terminal.")
    exit()

print("Auto-ANPR Camera started! Hold plate in front of camera.")
print("Press 'Q' to quit.")

last_scan_time = 0
SCAN_INTERVAL = 2.0  # Har 2 second mein automatically scan karega
status_text = "Auto-Scanning..."

while True:
    ret, frame = cap.read()
    if not ret:
        print("Failed to grab frame.")
        break

    now = time.time()
    if now - last_scan_time >= SCAN_INTERVAL:
        last_scan_time = now
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        enhanced = cv2.convertScaleAbs(gray, alpha=1.5, beta=10)
        results = reader.readtext(enhanced)

        for (_, text, conf) in results:
            cleaned = clean_indian_plate(text)
            print(f"Read: {text} -> Cleaned: {cleaned} (conf: {conf:.2f})")
            if is_valid_plate(cleaned):
                print(f"Detected Plate: {cleaned}")
                try:
                    res = requests.post(API_URL, json={"plate_number": cleaned})
                    data = res.json()
                    print("API Response:", res.status_code, data)
                    status_text = f"{cleaned} -> {data.get('status', 'ERROR')}"
                except Exception as e:
                    print("Backend error (is uvicorn running?):", e)
                    status_text = "Backend Error!"
                break

    display = frame.copy()
    cv2.putText(
        display,
        status_text,
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.9,
        (0, 255, 0),
        2,
    )
    cv2.putText(
        display,
        "Press 'Q' to Quit",
        (20, 75),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (255, 255, 255),
        2,
    )
    cv2.imshow("ANPR Auto Toll Camera", display)

    if (cv2.waitKey(1) & 0xFF) in (ord('q'), ord('Q')):
        break

cap.release()
cv2.destroyAllWindows()