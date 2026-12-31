"""Find free photos on Pixabay.

    python -m kit.photos search "wax seal"            -> photos/wax-seal.jpg (numbered sheet to look at) and a list
    python -m kit.photos get "wax seal" 7             -> photos/12345.jpg (large copy, named by its Pixabay number)
    python -m kit.photos id 12345                     -> the same photo again, for a new version
"""
import io, json, os, re, sys, urllib.parse, urllib.request
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))


def fetch(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'sermon-artwork'}), timeout=60).read()


def find(idea, number=None):
    key = os.environ.get('PIXABAY_KEY')
    if not key:
        sys.exit('PIXABAY_KEY is missing from this environment.')
    q = {'key': key, 'id': number} if number else {'key': key, 'q': idea[:100], 'image_type': 'photo', 'safesearch': 'true', 'min_width': 1900, 'per_page': 30}
    q = urllib.parse.urlencode(q)
    try:
        return json.loads(fetch('https://pixabay.com/api/?' + q))['hits']
    except Exception as e:  # never print the address: it holds the key
        sys.exit('Pixabay did not answer: ' + type(e).__name__ + ' ' + str(getattr(e, 'code', '')))


def main():
    what, idea = sys.argv[1], sys.argv[2]
    slug = re.sub(r'\W+', '-', idea.lower()).strip('-')
    os.makedirs('photos', exist_ok=True)
    hits = find(idea, idea if what == 'id' else None)
    if what in ('get', 'id'):
        hit = hits[int(sys.argv[3]) - 1 if what == 'get' else 0]
        path = f"photos/{hit['id']}.jpg"
        Image.open(io.BytesIO(fetch(hit['largeImageURL']))).convert('RGB').save(path, quality=96)
        print(path, Image.open(path).size, 'by', hit['user'], hit['pageURL'])
        return
    font = ImageFont.truetype(os.path.join(HERE, 'fonts', 'oswald-700.ttf'), 34)
    sheet = Image.new('RGB', (5 * 300, max(1, (len(hits) + 4) // 5) * 210), 'black')
    for i, hit in enumerate(hits):
        im = Image.open(io.BytesIO(fetch(hit['webformatURL']))).convert('RGB')
        im.thumbnail((290, 200))
        x, y = i % 5 * 300 + 5, i // 5 * 210 + 5
        sheet.paste(im, (x, y))
        d = ImageDraw.Draw(sheet); d.rectangle((x, y, x + 46, y + 42), fill='black'); d.text((x + 6, y - 4), str(i + 1), font=font, fill='white')
        print(i + 1, hit['tags'], f"{hit['imageWidth']}x{hit['imageHeight']}")
    sheet.save(f'photos/{slug}.jpg', quality=88)
    print(f'{len(hits)} photos. Look at photos/{slug}.jpg')


if __name__ == '__main__':
    main()
