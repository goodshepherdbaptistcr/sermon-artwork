"""Run from the repository root: python weekly/ID/v2/make.py
Photos first: python -m kit.photos id 975095   and 8029036"""
import os, sys
sys.path.insert(0, os.getcwd())
from kit.art import *
HERE = os.path.dirname(os.path.abspath(__file__))
CREAM = (255, 243, 222)
FONT = 'libre-caslon-text-700'
SKY = [(0, (5, 9, 22)), (.35, (17, 32, 66)), (.65, (42, 68, 116)), (1, (92, 122, 168))]

# --- the flag and its pole, cut out of a clear blue sky
photo = load('photos/975095.jpg')
R, G, B = photo[..., 0], photo[..., 1], photo[..., 2]
m = (~((B - R > 25) & (B > 110))).astype('uint8')
yy, xx = np.mgrid[0:m.shape[0], 0:m.shape[1]]
m[(yy > 575) & (xx < 326)] = 0      # tree, and the pole in front of it
m[(yy > 640) & (xx < 500)] = 0
m[xx < 280] = 0
n, lab, st, _ = cv2.connectedComponentsWithStats(m)
m = np.isin(lab, [i for i in range(1, n) if st[i, 4] > 150]).astype('uint8')
POLE = 295.5                          # the pole's middle in the photo
KEEP = cv2.erode(m, np.ones((3, 3), np.uint8)).astype(np.float32)
KEEP[95:, 304:] = (cv2.GaussianBlur(KEEP, (0, 0), 2.2) > .5)[95:, 304:]   # smooth the cut edge
# sky-blue fringe: fill everything outside the solid part with the nearest solid color
_, lb = cv2.distanceTransformWithLabels(1 - cv2.erode(m, np.ones((5, 5), np.uint8)), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
solid = cv2.erode(m, np.ones((5, 5), np.uint8)) > 0
look = np.zeros((lb.max() + 1, 3), np.float32)
look[lb[solid]] = photo[solid]
CLEAN = np.where(solid[..., None], photo, look[lb])


def warp(W, H, M, mask, soft=1.0):
    img = np.clip(cv2.warpAffine(CLEAN, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0, 255)
    a = cv2.warpAffine(cv2.GaussianBlur(mask, (0, 0), soft), M, (W, H), flags=cv2.INTER_LINEAR)
    img = np.clip(img + (img - cv2.GaussianBlur(img, (0, 0), 1.6)) * .45, 0, 255)
    return 255 * (img / 255) ** 1.08, np.clip((a - .5) * (soft * 1.45) + .5, 0, 1)


def flag(W, H, x, top, scale, lift, wide):
    """Pole centered on x, ball at top. lift: how much the wind raises the far end. wide: how far it blows out."""
    M = np.float32([[scale * wide, 0, x - POLE * scale * wide], [-lift * scale, scale, top - 30 * scale + lift * POLE * scale]])
    mask = KEEP.copy(); mask[:, :304] = 0; mask[100:, :313] = 0  # leaves out the real pole
    mask[250:, :318] = 0
    return warp(W, H, M, mask, 2.6)   # smooths the stair steps along the cloth's edge


def ball(W, H, x, top, scale):
    """The gold ball and collar, not slanted like the flag is."""
    mask = KEEP.copy(); mask[:, 307:] = 0; mask[88:] = 0
    return warp(W, H, np.float32([[scale, 0, x - POLE * scale], [0, scale, top - 30 * scale]]), mask)


def pole(W, H, x, top, foot, scale):
    """One straight pole from the collar down into the letter, with the photo's own light on it."""
    strip = photo[92:112, 291:300].mean(0, keepdims=True)
    strip = cv2.resize(strip, (round(11 * scale), 1), interpolation=cv2.INTER_LINEAR)
    w = strip.shape[1]
    a = np.zeros((H, W), np.float32); img = fill(W, H, (0, 0, 0))
    x0, y0 = round(x - w / 2), int(top + 50 * scale)
    a[y0:foot, x0:x0 + w] = 1; img[y0:foot, x0:x0 + w] = strip
    return img, a


def sky(W, H, gx, gy, zoom, x, flip):
    c = load('photos/8029036.jpg')
    c = cover(c[::-1] if flip else c, W, H, x, .3, zoom)
    c = cv2.GaussianBlur(c, (0, 0), 1.2)
    lo, hi = np.percentile(c, 2), np.percentile(c, 98)
    c = np.clip((c - lo) / (hi - lo), 0, 1) * 255
    light = .55 + .6 * glow(W, H, gx, gy, W * .42, H * .42)[..., None]
    return tone(np.clip(c * light, 0, 255), SKY)


def make(W, H, name, lines, stand, px, top, scale, lift, wide, speaker, g):
    """lines: the title, top to bottom. stand: which line the pole stands on."""
    bg = sky(W, H, *g)
    title = np.zeros((H, W), np.float32); boxes = []
    for text, at in lines:
        L, b = words(W, H, text, FONT, track=.018, **at)
        title = np.maximum(title, L); boxes.append(b)
    print(name, boxes)
    fi, fa = flag(W, H, px, top, scale, lift, wide)
    pi, pa = pole(W, H, px, top, boxes[stand][1] + 12, scale)
    bi, ba = ball(W, H, px, top, scale)
    out = shadow(bg, np.maximum(fa, title), 26, .5)
    out = over(out, pi, pa)
    stem = np.zeros((H, W), np.float32)   # the thin rod between the ball and the collar
    sx = round(px - 1.5 * scale); sw = max(2, round(3 * scale))
    stem[int(top + 20 * scale):int(top + 40 * scale), sx - sw // 2:sx - sw // 2 + sw] = 1
    out = over(out, (92, 62, 26), stem)
    out = over(out, bi, ba)
    out = over(out, fi, fa)
    out = over(out, CREAM, title)
    S, b = words(W, H, 'PASTOR  JOSH  WESTALL', FONT, track=.05, **speaker)
    out = over(out, CREAM, S)
    save(grain(out, 2.5), f'{HERE}/{name}.jpg')


only = sys.argv[1:] or ['wide', 'square']   # name one to make just that picture
if 'wide' in only:
    make(1920, 1080, 'wide', [('GOD', dict(x=64, y=150, w=890)), ('BLESS', dict(x=64, y=460, w=890)), ('AMERICA', dict(x=64, y=696, w=1792))], 2,
         1000, 26, 1.12, .42, 1.05, dict(x=66, y=1008, h=28), (1500, 230, 1.0, .5, True))
if 'square' in only:
    make(1400, 1400, 'square', [('GOD BLESS', dict(x=64, y=890, w=1272)), ('AMERICA', dict(x=64, y=1082, w=1272))], 0,
         150, 30, 1.42, .38, 1.17, dict(x=66, y=1310, h=30), (840, 300, 1.0, .5, True))
if len(only) == 2:
    phone([f'{HERE}/wide.jpg', f'{HERE}/square.jpg'], f'{HERE}/phone.png')
