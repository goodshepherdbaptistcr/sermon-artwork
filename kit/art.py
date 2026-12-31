"""Small helpers for sermon artwork. Pictures are float32 RGB arrays (0-255), masks are 0-1.

    from kit.art import *
    W, H = 1920, 1080
    bg = fill(W, H, (24, 17, 20))
    title, box = words(W, H, 'THE PROMISES OF', 'cinzel-900', x=64, y=128, w=1792)
    out = over(shadow(bg, title), (255, 243, 222), title)
    save(grain(out), 'wide.jpg')
"""
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')


def load(path):
    return np.array(Image.open(path).convert('RGB')).astype(np.float32)


def fill(W, H, color):
    return np.ones((H, W, 3), np.float32) * np.array(color, np.float32)


def cover(img, W, H, x=.5, y=.5, zoom=1.0):
    """Scale and crop a picture (or mask) to fill the canvas. x, y: which part to keep (0-1)."""
    h, w = img.shape[:2]
    k = max(W / w, H / h) * zoom
    img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    h, w = img.shape[:2]
    left, top = int((w - W) * x), int((h - H) * y)
    return np.clip(img[top:top + H, left:left + W], 0, 255)


def place(img, W, H, x, y, scale=1.0, empty=0):
    """Put a picture (or mask) on an empty canvas with its top left corner at x, y."""
    img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
    out = np.full((H, W) + img.shape[2:], empty, np.float32)
    h, w = img.shape[:2]
    x, y = int(x), int(y)
    y0, y1, x0, x1 = max(0, y), min(H, y + h), max(0, x), min(W, x + w)
    if y1 > y0 and x1 > x0:
        out[y0:y1, x0:x1] = img[y0 - y:y1 - y, x0 - x:x1 - x]
    return out


def _ink(text, font, size, track):
    f = ImageFont.truetype(os.path.join(FONTS, font + '.ttf'), max(1, int(round(size))))
    gap = track * size
    xs, x = [], 0.0
    for i, ch in enumerate(text):
        xs.append(x)
        pair = f.getlength(text[i:i + 2]) - f.getlength(text[i + 1:i + 2]) if i + 1 < len(text) else f.getlength(ch)
        x += pair + gap
    pad = int(size)
    im = Image.new('L', (int(x) + pad * 2, int(size * 2.4)), 0)
    d = ImageDraw.Draw(im)
    for ch, cx in zip(text, xs):
        layer = Image.new('L', im.size, 0)
        ImageDraw.Draw(layer).text((pad + cx, size * .4), ch, font=f, fill=255)
        im = Image.fromarray(np.maximum(np.array(im), np.array(layer)))
    a = np.array(im)
    r, c = np.where(a.max(1) > 127)[0], np.where(a.max(0) > 127)[0]
    return a[r[0]:r[-1] + 1, c[0]:c[-1] + 1].astype(np.float32) / 255


def words(W, H, text, font, x=None, y=0, w=None, h=None, track=0.0):
    """One line of lettering. The visible ink starts exactly at x, y and is exactly w wide or h tall.
    x=None centers it. Returns (mask, (left, top, right, bottom))."""
    a = _ink(text, font, 1400, track)  # drawn very large, then shrunk, so curves stay smooth
    k = w / a.shape[1] if w else h / a.shape[0]
    a = cv2.resize(a, (max(1, round(a.shape[1] * k)), max(1, round(a.shape[0] * k))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    if x is None:
        x = (W - a.shape[1]) / 2
    x, y = int(round(x)), int(round(y))
    return place(a, W, H, x, y), (x, y, x + a.shape[1], y + a.shape[0])


def over(base, color, mask):
    """Lay a color, or another picture, over the base wherever the mask is 1."""
    color = np.array(color, np.float32)
    return base * (1 - mask[..., None]) + color * mask[..., None]


def shadow(base, mask, size=22, strength=.45, dx=0, dy=8):
    m = cv2.GaussianBlur(np.roll(mask.astype(np.float32), (dy, dx), (0, 1)), (0, 0), size)
    return base * (1 - strength * m)[..., None]


def tone(img, stops):
    """Recolor by brightness. stops: [(0, (r,g,b)), (.5, ...), (1, ...)]. Gives any photo a tight, few-color palette."""
    L = np.clip(img @ np.array([.3, .59, .11], np.float32) / 255, 0, 1)
    return np.stack([np.interp(L, [s for s, _ in stops], [c[i] for _, c in stops]) for i in range(3)], -1).astype(np.float32)


def glow(W, H, x, y, rx, ry):
    """A soft oval of light: 1 in the middle, fading to 0."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    return np.exp(-(((xx - x) / rx) ** 2 + ((yy - y) / ry) ** 2))


def biggest(mask, close=0):
    """Keep only the largest solid piece of a mask, with its holes filled. Good for cutting out one object."""
    m = (mask > .5).astype('uint8')
    if close:
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((close, close)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        return mask * 0
    m = (lab == 1 + np.argmax(st[1:, 4])).astype('uint8')
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    out = np.zeros_like(m)
    cv2.drawContours(out, cs, -1, 1, -1)
    return cv2.GaussianBlur(out.astype(np.float32), (0, 0), 1.5)


def grain(img, amount=3, seed=4):
    n = cv2.GaussianBlur(np.random.default_rng(seed).normal(0, amount, img.shape[:2]).astype(np.float32), (0, 0), .8)
    return np.clip(img + n[..., None] * 1.4, 0, 255)


def save(img, path, limit=480000):
    """Saves a JPG under the size limit."""
    im = Image.fromarray(np.clip(img, 0, 255).astype('uint8'))
    for q in range(93, 60, -3):
        im.save(path, quality=q, optimize=True, subsampling=0 if q > 85 else 2)
        if os.path.getsize(path) <= limit:
            break


def phone(paths, out='phone.png'):
    """How the pictures look at the size people see them on a phone. Look at this before finishing."""
    ims = [Image.open(p).convert('RGB') for p in paths]
    ims = [im.resize((int(150 * im.width / im.height), 150), Image.LANCZOS) for im in ims]
    k = Image.new('RGB', (sum(i.width + 14 for i in ims) + 14, 178), 'white')
    x = 14
    for im in ims:
        k.paste(im, (x, 14)); x += im.width + 14
    k.save(out)
