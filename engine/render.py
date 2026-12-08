"""Slide renderer (approved v2 look). Slide kinds: cover / fact / cta.
Each slide: {kind, photo (local path), kicker, head, sub[], source, blur}."""
import os
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageEnhance, ImageFont, features

assert features.check("raqm"), "Pillow needs libraqm for Hebrew layout"
FONT = os.path.join(os.path.dirname(__file__), "fonts", "Heebo.ttf")
RED = (235, 40, 50)
SIZES = {"cover": (120, 50), "fact": (90, 50), "cta": (88, 48)}
FIX = lambda t: t.replace('"AI', '‏"AI')


def font(size, weight):
    f = ImageFont.truetype(FONT, size, layout_engine=ImageFont.Layout.RAQM)
    f.set_variation_by_name(weight)
    return f


def wrap(draw, text, f, maxw):
    lines, cur = [], ""
    for wd in text.split(" "):
        test = wd if not cur else cur + " " + wd
        if draw.textlength(test, font=f, direction="rtl", language="he") <= maxw:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def photo(path, w, h, blur=0, scale=1.0):
    """The cover-cropped, slightly desaturated photo, optionally oversized by scale for a zoom."""
    W, H = int(w * scale), int(h * scale)
    im = Image.open(path).convert("RGB")
    im = ImageOps.fit(im, (W, H), Image.LANCZOS, centering=(0.5, 0.4))
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    return ImageEnhance.Color(im).enhance(0.85)


def shade(w, h, text_top):
    """Alpha mask of the dark overlay: light at the top, ~232 from just above the text block down."""
    grad = Image.new("L", (1, h))
    start = text_top - 380
    for y in range(h):
        if y < start:
            a = 60
        elif y < text_top - 40:
            a = 60 + int(170 * ((y - start) / (text_top - 40 - start)) ** 1.3)
        else:
            a = 232
        grad.putpixel((0, y), a)
    return grad.resize((w, h))


DARK = (8, 10, 18)


def bg(path, w, h, text_top, blur=0):
    return Image.composite(Image.new("RGB", (w, h), DARK), photo(path, w, h, blur), shade(w, h, text_top))


def layout(s, w, h, bottom_safe, top_safe, brand, mr=84, ml=84, fill=0.7):
    """Fits the text block and returns everything needed to draw it (no drawing here)."""
    kind = s.get("kind", "fact")
    head = FIX(s["head"]); subs = [FIX(p) for p in s.get("sub", [])]
    kicker = s.get("kicker"); source = s.get("source")
    d = ImageDraw.Draw(Image.new("RGB", (w, h)))
    maxw = w - ml - mr - 30; brand_h = 90
    avail = h - top_safe - bottom_safe - brand_h
    hs, ps = SIZES[kind]
    while True:
        hf = font(hs, "Black" if kind == "cover" else "ExtraBold"); pf = font(ps, "Regular")
        hl = wrap(d, head, hf, maxw); hlh = int(hs * 1.18)
        pls = [wrap(d, p, pf, maxw) for p in subs]; plh = int(ps * 1.42)
        kf = font(36, "Bold"); klh = 62 if kicker else 0
        sf = font(30, "Regular"); sls = wrap(d, FIX(source), sf, maxw) if source else []
        slh = (34 + len(sls) * 42) if source else 0
        total = klh + len(hl) * hlh + sum(30 + len(p) * plh for p in pls) + slh
        if total <= avail * fill or hs <= 44:
            break
        hs -= 4; ps = max(34, ps - 1)
    top = h - bottom_safe - brand_h - total - 30
    return dict(w=w, h=h, ml=ml, right=w - mr, top=top, bottom_safe=bottom_safe, brand=brand,
                kicker=kicker, kf=kf, klh=klh, hl=hl, hf=hf, hlh=hlh, pls=pls, pf=pf, plh=plh,
                sls=sls, sf=sf, blur=s.get("blur", 0))


def head_words(L):
    return sum(len(line.split(" ")) for line in L["hl"])


def draw_text(d, L, words=None, subs=None):
    """Draws kicker, heading, sub lines, source and the brand footer.
    words: how many heading words to show (None = all). subs: how many sub lines to show (None = all,
    the source line comes with the last one). Partial lines keep their final position: a right-anchored
    RTL prefix sits exactly where it sits in the full line."""
    right, y, hlh = L["right"], L["top"], L["hlh"]
    if L["kicker"]:
        d.text((right, y), L["kicker"], font=L["kf"], fill=RED, anchor="ra", direction="rtl", language="he"); y += L["klh"]
    d.rectangle([right + 14, y + int(hlh * .16), right + 22, y + len(L["hl"]) * hlh - int(hlh * .16)], fill=RED)
    left = head_words(L) if words is None else words
    for line in L["hl"]:
        ws = line.split(" ")
        if left > 0:
            d.text((right, y), " ".join(ws[:left]), font=L["hf"], fill=(255, 255, 255), anchor="ra", direction="rtl", language="he")
        left -= len(ws); y += hlh
    all_sub = [ln for p in L["pls"] for ln in p]
    shown = len(all_sub) if subs is None else subs
    k = 0
    for p in L["pls"]:
        y += 30
        for line in p:
            if k < shown:
                d.text((right, y), line, font=L["pf"], fill=(228, 228, 232), anchor="ra", direction="rtl", language="he")
            k += 1; y += L["plh"]
    if L["sls"] and shown >= len(all_sub):
        y += 34
        for line in L["sls"]:
            d.text((right, y), line, font=L["sf"], fill=(165, 168, 178), anchor="ra", direction="rtl", language="he"); y += 42
    by = L["h"] - L["bottom_safe"] - 40; bf = font(34, "Black")
    tw = d.textlength(L["brand"], font=bf, direction="rtl", language="he")
    d.text((right, by), L["brand"], font=bf, fill=(255, 255, 255), anchor="rm", direction="rtl", language="he")
    cx = right - tw - 22
    d.ellipse([cx - 9, by - 9, cx + 9, by + 9], fill=RED)
    d.line([L["ml"], by, cx - 26, by], fill=(255, 255, 255), width=2)


def render(s, idx, w, h, bottom_safe, top_safe, outdir, brand, mr=84, ml=84, fill=0.7):
    L = layout(s, w, h, bottom_safe, top_safe, brand, mr, ml, fill)
    img = bg(s["photo"], w, h, L["top"], L["blur"])
    draw_text(ImageDraw.Draw(img), L)
    os.makedirs(outdir, exist_ok=True)
    img.save(os.path.join(outdir, f"{idx:02d}.jpg"), quality=92)


def run(slides, out, brand, reel=False):
    """Renders every slide in both formats: feed 4:5 and story 9:16.
    reel=True also renders reel_9x16: same right margin (84) as the carousels so the text stays flush right,
    and the block is lifted so it ends around y=1060, above the like/comment/share rail and the caption
    (changed 2026-12-08: the 200 px right margin made the text look off-center in the feed)."""
    for i, s in enumerate(slides, 1):
        render(s, i, 1080, 1350, 70, 120, os.path.join(out, "feed_4x5"), brand)
        render(s, i, 1080, 1920, 420, 260, os.path.join(out, "story_9x16"), brand)
        if reel:
            render(s, i, 1080, 1920, 820, 230, os.path.join(out, "reel_9x16"), brand, mr=84, ml=84, fill=0.75)
