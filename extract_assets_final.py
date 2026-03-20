from PIL import Image
import os

img_path = 'templates/aru_concept.png'
pil_img = Image.open(img_path).convert('RGBA')

# To make white transparent
data = pil_img.getdata()
new_data = []
for item in data:
    if item[0] in list(range(240, 256)) and item[1] in list(range(240, 256)) and item[2] in list(range(240, 256)):
        new_data.append((255, 255, 255, 0))
    else:
        new_data.append(item)
pil_img.putdata(new_data)

# Create static directory if it doesn't exist
os.makedirs('static', exist_ok=True)

# 1. Logo Region (contains icon + ARU text)
# Component 0 is at x=270, y=97
# Component 3 ends at x=638+76=714
# y=97 to 228
logo = pil_img.crop((260, 87, 724, 238))
logo.save('static/aru_logo.png')

# 2. Main Mascot Region
# Component 4: x=348, y=301, w=373, h=316
mascot = pil_img.crop((338, 291, 348+373+10, 301+316+10))
mascot.save('static/aru_mascot.png')

# 3. Favicon Region (The rounded square app icon)
# Component 9: x=526, y=1238, w=178, h=154
favicon_img = pil_img.crop((516, 1228, 526+178+10, 1238+154+10))
favicon_img.save('static/aru_icon.png')
favicon_img.resize((32, 32)).save('static/favicon.ico')

print("Assets generated.")
