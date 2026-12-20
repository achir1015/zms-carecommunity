"""產生程式圖示：web/assets/icon.png（1024）、icon-256／180／512、packaging/icon.ico。

資料助秘系列的圓角方塊（這套用長照綠），中間是一個白色對話泡泡，裡面是被雙手捧著的愛心（照顧），
旁邊三個小人頭代表社群；上方「長照社群」標題列，左下角「資料助秘」標籤（不使用 LINE 商標圖形）。
字型 tools/fonts/NotoSansTC-VF.ttf（思源黑體，OFL）。
"""
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = 1024


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def font(size, weight="Black"):
    for p in (os.path.join(HERE, "tools", "fonts", "NotoSansTC-VF.ttf"), r"C:\Windows\Fonts\msjhbd.ttc"):
        try:
            f = ImageFont.truetype(p, size)
            try:
                f.set_variation_by_name(weight)
            except Exception:
                pass
            return f
        except Exception:
            continue
    return ImageFont.load_default()


def shadow(img, draw_fn, blur=16, alpha=110, offset=(8, 14)):
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(sh), offset, (0, 20, 60, alpha))
    return Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(blur)))


def main():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    grad = Image.new("RGBA", (S, S))
    gd = ImageDraw.Draw(grad)
    for y in range(S):
        gd.line([(0, y), (S, y)], fill=lerp((72, 196, 128), (14, 92, 56), y / S) + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([40, 40, S - 40, S - 40], radius=220, fill=255)
    img.paste(grad, (0, 0), mask)
    gloss = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(gloss).ellipse([-200, -520, S + 200, 420], fill=(255, 255, 255, 40))
    img = Image.alpha_composite(img, Image.composite(gloss, Image.new("RGBA", (S, S)), mask))

    # 白色對話泡泡
    def bub(dd, o, f):
        dd.rounded_rectangle([140 + o[0], 290 + o[1], 884 + o[0], 800 + o[1]], radius=150, fill=f)
        dd.polygon([(260 + o[0], 760 + o[1]), (420 + o[0], 780 + o[1]), (200 + o[0], 905 + o[1])], fill=f)
    img = shadow(img, bub, blur=24)
    d = ImageDraw.Draw(img)
    bub(d, (0, 0), (255, 255, 255, 255))

    # 愛心
    hx, hy, r = 512, 520, 92
    heart = (255, 112, 112, 255)
    d.ellipse([hx - 2 * r + 10, hy - r, hx + 10, hy + r], fill=heart)
    d.ellipse([hx - 10, hy - r, hx + 2 * r - 10, hy + r], fill=heart)
    d.polygon([(hx - 2 * r + 18, hy + 30), (hx + 2 * r - 18, hy + 30), (hx, hy + 2 * r + 20)], fill=heart)
    d.ellipse([hx - 140, hy - 60, hx - 95, hy - 15], fill=(255, 255, 255, 150))
    # 捧著愛心的雙手（兩道綠色弧形）
    green = (30, 142, 90, 255)
    d.arc([hx - 250, hy - 80, hx + 30, hy + 260], start=95, end=200, fill=green, width=46)
    d.arc([hx - 30, hy - 80, hx + 250, hy + 260], start=-20, end=85, fill=green, width=46)
    # 三個小人頭（社群）
    for cx, col in ((300, (255, 190, 60)), (724, (80, 160, 255))):
        d.ellipse([cx - 44, 380, cx + 44, 468], fill=col + (255,))
        d.pieslice([cx - 70, 470, cx + 70, 610], 180, 360, fill=col + (255,))

    # 標題列
    img = shadow(img, lambda dd, o, f: dd.rounded_rectangle([170 + o[0], 96 + o[1], 854 + o[0], 236 + o[1]], radius=50, fill=f), blur=14, alpha=90)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([170, 96, 854, 236], radius=50, fill=(12, 70, 42, 255), outline=(180, 240, 200, 255), width=6)
    d.text((512, 162), "長照社群", font=font(100), fill=(255, 255, 255, 255), anchor="mm")
    # 右下「資料助秘」
    d.rounded_rectangle([554, 880, 928, 960], radius=34, fill=(255, 255, 255, 240))
    d.text((741, 919), "資料助秘", font=font(54), fill=(20, 110, 66, 255), anchor="mm")

    out = os.path.join(HERE, "web", "assets")
    os.makedirs(out, exist_ok=True)
    img.save(os.path.join(out, "icon.png"))
    for n in (512, 256, 192, 180, 57):
        img.resize((n, n), Image.LANCZOS).save(os.path.join(out, "icon-%d.png" % n))
    os.makedirs(os.path.join(HERE, "packaging"), exist_ok=True)
    img.save(os.path.join(HERE, "packaging", "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("ok")


if __name__ == "__main__":
    main()
