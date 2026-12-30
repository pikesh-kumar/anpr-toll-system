import re
import cv2
import easyocr

# Character maps for common OCR mistakes on Indian plates
DICT_CHAR_TO_INT = {'O': '0', 'I': '1', 'J': '3', 'A': '4', 'G': '6', 'S': '5', 'Z': '2'}
DICT_INT_TO_CHAR = {'0': 'O', '1': 'I', '3': 'J', '4': 'A', '6': 'G', '5': 'S', '2': 'Z'}


def clean_indian_plate(raw_text):
    """Clean OCR text and fix common character/digit confusions."""
    text = re.sub(r'[^A-Z0-9]', '', raw_text.upper())

    # If trailing border noise was read (e.g., 11 chars), keep first 10
    if len(text) == 11 and text[:10]:
        text = text[:10]

    # Standard 10-char Indian format: LL DD LL DDDD (e.g., MH20DV2366)
    if len(text) == 10:
        chars = list(text)
        # Letter positions: 0, 1, 4, 5
        for i in [0, 1, 4, 5]:
            if chars[i] in DICT_INT_TO_CHAR:
                chars[i] = DICT_INT_TO_CHAR[chars[i]]
        # Digit positions: 2, 3, 6, 7, 8, 9
        for i in [2, 3, 6, 7, 8, 9]:
            if chars[i] in DICT_CHAR_TO_INT:
                chars[i] = DICT_CHAR_TO_INT[chars[i]]
        return ''.join(chars)

    return text


def is_valid_plate(plate):
    """Check standard Indian plate regex."""
    pattern = r'^[A-Z]{2}[0-9]{2}[A-Z]{1,2}[0-9]{4}$'
    return bool(re.match(pattern, plate))


# 1. Initialize OCR reader
reader = easyocr.Reader(['en'], gpu=False)

# 2. Load image
image_path = 'images/car1.jpeg'
img = cv2.imread(image_path)

if img is None:
    print(f"Error: Could not open or find '{image_path}'.")
    exit()

# 3. Run OCR on grayscale enhanced image
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
enhanced = cv2.convertScaleAbs(gray, alpha=1.5, beta=10)
results = reader.readtext(enhanced)

print("\n--- Plate Extraction Results ---")
found_plate = None
for (bbox, text, prob) in results:
    cleaned = clean_indian_plate(text)
    if is_valid_plate(cleaned):
        found_plate = cleaned
        print(f"Raw: {text}  ->  Cleaned Plate: {cleaned}  (Confidence: {prob:.2f})")
        top_left = tuple(map(int, bbox[0]))
        bottom_right = tuple(map(int, bbox[2]))
        cv2.rectangle(img, top_left, bottom_right, (0, 255, 0), 2)
        cv2.putText(img, cleaned, (top_left[0], top_left[1] - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)

if not found_plate:
    print("No valid Indian number plate pattern matched.")

cv2.imwrite('output_car1.jpg', img)
print("Saved result image to 'output_car1.jpg'.")