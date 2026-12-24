"""
Icon generator script for MeetTime.
Generates modern, crisp application icons (app_icon.ico and icon.png).
"""
import os
from PIL import Image, ImageDraw, ImageFont

def generate_icons():
    assets_dir = os.path.dirname(os.path.abspath(__file__))
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    images = []

    for size in sizes:
        w, h = size
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Rounded rectangle background with modern purple-blue gradient
        # Let's draw rounded rectangle
        radius = int(w * 0.22)
        
        # Super-sampled gradient
        for y in range(h):
            ratio = y / h
            r = int(79 + (37 - 79) * ratio)   # #4F46E5 (Indigo) to #2563EB (Blue)
            g = int(70 + (99 - 70) * ratio)
            b = int(229 + (235 - 229) * ratio)
            draw.line([(0, y), (w, y)], fill=(r, g, b, 255))

        # Create mask for smooth rounded corners
        mask = Image.new("L", (w, h), 0)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
        
        # Apply mask
        img.putalpha(mask)
        draw = ImageDraw.Draw(img)

        # Draw Video Camera symbol (Google Meet style)
        # Main camera body
        cam_x0 = int(w * 0.20)
        cam_y0 = int(h * 0.28)
        cam_x1 = int(w * 0.62)
        cam_y1 = int(h * 0.72)
        cam_r = max(2, int(w * 0.08))
        draw.rounded_rectangle([cam_x0, cam_y0, cam_x1, cam_y1], radius=cam_r, fill=(255, 255, 255, 245))

        # Camera lens triangle
        lens_x0 = int(w * 0.64)
        lens_y0 = int(h * 0.36)
        lens_x1 = int(w * 0.82)
        lens_y1 = int(h * 0.26)
        lens_x2 = int(w * 0.82)
        lens_y2 = int(h * 0.74)
        lens_y3 = int(h * 0.64)
        draw.polygon([(lens_x0, lens_y0), (lens_x1, lens_y1), (lens_x2, lens_y2), (lens_x0, lens_y3)], fill=(255, 255, 255, 245))

        # Draw a stylish clock indicator badge on the bottom-right
        clock_cx = int(w * 0.72)
        clock_cy = int(h * 0.72)
        clock_r = int(w * 0.20)
        if w >= 32:
            # Circle background
            draw.ellipse([clock_cx - clock_r, clock_cy - clock_r, clock_cx + clock_r, clock_cy + clock_r], fill=(16, 185, 129, 255), outline=(255, 255, 255, 255), width=max(1, int(w * 0.03)))
            # Clock hands
            hand_len1 = int(clock_r * 0.55)
            hand_len2 = int(clock_r * 0.7)
            # Center to 12 o'clock
            draw.line([(clock_cx, clock_cy), (clock_cx, clock_cy - hand_len1)], fill=(255, 255, 255, 255), width=max(1, int(w * 0.04)))
            # Center to 3 o'clock
            draw.line([(clock_cx, clock_cy), (clock_cx + hand_len2, clock_cy)], fill=(255, 255, 255, 255), width=max(1, int(w * 0.04)))

        images.append(img)

    # Save highest res as PNG
    png_path = os.path.join(assets_dir, "icon.png")
    images[0].save(png_path, format="PNG")
    
    # Save multi-size ICO
    ico_path = os.path.join(assets_dir, "app_icon.ico")
    images[0].save(ico_path, format="ICO", sizes=[(s[0], s[1]) for s in sizes])
    print(f"Generated {ico_path} and {png_path} successfully!")

if __name__ == "__main__":
    generate_icons()
