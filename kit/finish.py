"""Checks the pictures, then saves them to GitHub. Run it once for each job:

    python -m kit.finish ID VERSION "one sentence about the idea" ["one sentence, only if the title may have a typo"]

It expects weekly/ID/vVERSION/wide.jpg, square.jpg and notes.md. done.json is what tells the church's sheet to send the email.
"""
import json, os, re, subprocess, sys, time
from PIL import Image


def git(*a, check=True):
    return subprocess.run(('git',) + a, check=check)


def main():
    job, version, idea = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    if not re.fullmatch(r'\d{4}-\d\d-\d\d-[0-9a-z]+-[0-9a-f]{10}', job) or not 1 <= version <= 12:
        sys.exit('That is not a job ID and version from the request.')
    folder = f'weekly/{job}/v{version}'
    for name, size in (('wide', (1920, 1080)), ('square', (1400, 1400))):
        path = f'{folder}/{name}.jpg'
        im = Image.open(path)
        if im.format != 'JPEG' or im.size != size:
            sys.exit(f'{path} must be a {size[0]}x{size[1]} JPG. It is {im.format} {im.size}.')
        if os.path.getsize(path) > 500000:
            sys.exit(f'{path} is over 500 KB. Save it with kit.art.save().')
    if not os.path.exists(f'{folder}/notes.md'):
        sys.exit(f'Write {folder}/notes.md first.')
    with open(f'{folder}/done.json', 'w') as f:
        json.dump({'idea': idea[:300], 'title_check': (sys.argv[4] if len(sys.argv) > 4 else '')[:200]}, f)
    git('add', folder)
    git('commit', '-m', f'Artwork {job} version {version}')
    for wait in (0, 3, 8, 15, 30):
        time.sleep(wait)
        if git('push', 'origin', 'HEAD:main', check=False).returncode == 0:
            print('Saved to GitHub. The email goes out within about 10 minutes.')
            return
        git('fetch', 'origin', 'main', check=False)
        git('rebase', 'origin/main', check=False)
    sys.exit('GitHub did not accept the pictures.')


if __name__ == '__main__':
    main()
