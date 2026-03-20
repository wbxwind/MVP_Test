import cv2
import numpy as np
from PIL import Image

# Read image
img_path = 'templates/aru_concept.png'
image = cv2.imread(img_path)
if image is None:
    print(f"Error reading {img_path}")
    exit(1)

# Convert to grayscale
gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

# Threshold to get non-white pixels
# The background is white (255), so we want pixels < 245
_, thresh = cv2.threshold(gray, 245, 255, cv2.THRESH_BINARY_INV)

# Find contours
contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

# Create a clean PIL image to crop from, converting to RGBA for transparency
pil_img = Image.open(img_path).convert('RGBA')

# To make white transparent:
data = pil_img.getdata()
new_data = []
for item in data:
    # change all white (also shades of whites)
    # to transparent
    if item[0] in list(range(240, 256)) and item[1] in list(range(240, 256)) and item[2] in list(range(240, 256)):
        new_data.append((255, 255, 255, 0))
    else:
        new_data.append(item)
pil_img.putdata(new_data)

boxes = []
for c in contours:
    x, y, w, h = cv2.boundingRect(c)
    # Filter out very small bounding boxes (noise)
    if w > 50 and h > 50:
        boxes.append((x, y, w, h))

# Sort boxes top to bottom, then left to right
boxes.sort(key=lambda b: (b[1], b[0]))
print(f"Found {len(boxes)} components.")

for i, (x, y, w, h) in enumerate(boxes):
    print(f"Component {i}: x={x}, y={y}, w={w}, h={h}")
    # Expand box slightly to not cut off anti-aliased edges
    padding = 10
    crop_x1 = max(0, x - padding)
    crop_y1 = max(0, y - padding)
    crop_x2 = min(pil_img.width, x + w + padding)
    crop_y2 = min(pil_img.height, y + h + padding)
    
    cropped = pil_img.crop((crop_x1, crop_y1, crop_x2, crop_y2))
    cropped.save(f'component_{i}.png')

print("Extraction complete.")
