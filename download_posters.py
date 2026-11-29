"""Download explicitly approved poster IDs, using the published catalog rows."""
import io
import re
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
PATTERN = re.compile(r'/images/posters/kp/([1-9][0-9]*)\.jpg')
HOSTS = {'kinopoiskapiunofficial.tech', 'st.kp.yandex.net', 'avatars.mds.yandex.net'}
LIMIT = 12 * 1024 * 1024


def poster_id(url):
    try:
        u = urlsplit(url)
        if u.scheme != 'https' or u.netloc != 'kinopoiskapiunofficial.tech':
            return None
        m = PATTERN.fullmatch(u.path)
        return m[1] if m and not u.query and not u.fragment else None
    except ValueError:
        return None


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urlsplit(newurl)
        if u.scheme != 'https' or u.netloc not in HOSTS:
            raise ValueError('Unexpected redirect destination')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def prepare_posters(rows, root=ROOT):
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = 30_000_000
    approval = root / 'poster-approved-ids.txt'
    approved = set()
    if approval.exists():
        for line in approval.read_text(encoding='utf-8').splitlines():
            line = line.split('#', 1)[0].strip()
            if line:
                if not re.fullmatch(r'[1-9][0-9]*', line):
                    raise ValueError('Invalid approved poster ID: ' + line)
                approved.add(line)
    cache = root / '.poster-cache'
    cache.mkdir(exist_ok=True)
    opener = urllib.request.build_opener(SafeRedirect())
    result = {}
    for category, row in rows:
        url = row.get('Постер', '')
        kp = poster_id(url)
        if not kp or kp not in approved:
            continue
        target = cache / (kp + '.webp')
        try:
            if target.exists():
                try:
                    with Image.open(target) as im:
                        if im.format != 'WEBP' or im.width > 500 or im.height > 750:
                            raise ValueError('Invalid cached image')
                        im.load()
                except Exception:
                    target.unlink()
            if not target.exists():
                req = urllib.request.Request(url, headers={'User-Agent': 'SCREENCAPS catalog builder'})
                with opener.open(req, timeout=15) as response:
                    if response.status != 200 or response.headers.get_content_type() not in {'image/jpeg', 'image/png', 'image/webp'}:
                        raise ValueError('Unexpected image response')
                    data = response.read(LIMIT + 1)
                if len(data) > LIMIT:
                    raise ValueError('Image too large')
                with Image.open(io.BytesIO(data)) as im:
                    im = ImageOps.exif_transpose(im).convert('RGB')
                    im.thumbnail((500, 750), Image.Resampling.LANCZOS)
                    tmp = target.with_suffix('.tmp')
                    im.save(tmp, 'WEBP', quality=78, method=4)
                    tmp.replace(target)
                print('Poster downloaded:', kp)
            result[row['ID']] = target
        except Exception as exc:
            print('Poster unavailable:', kp, type(exc).__name__)
    print('Approved posters available:', len(result), 'of', len(rows))
    return result
# ==========================================
# SCREENCAPS — постеры с Яндекс Диска
# Тестовый режим: три изображения
# ==========================================

import json
import hashlib
from urllib.parse import urlencode

YANDEX_DISK = 'https://disk.yandex.ru/d/uzo-5Se_dl2cMw'

YANDEX_API = (
    'https://cloud-api.yandex.net/v1/disk/public/resources'
)

YANDEX_TEST_IDS = {
    'M00001',
    'MS00001',
    'MS00013',
}

YANDEX_TEST_MODE = False


def yandex_request(path='/', download=False, **params):

    endpoint = YANDEX_API

    if download:
        endpoint += '/download'

    url = endpoint + '?' + urlencode({
        'public_key': YANDEX_DISK,
        'path': path,
        **params
    })

    request = urllib.request.Request(
        url,
        headers={
            'User-Agent': 'SCREENCAPS catalog builder'
        }
    )

    with urllib.request.urlopen(
        request, timeout=30
    ) as response:
        return json.loads(response.read())


def yandex_list_posters():

    result = {}
    visited = set()

    def scan(path):

        if path in visited:
            raise ValueError(
                'Duplicate directory: ' + path
            )

        visited.add(path)

        offset = 0

        while True:

            data = yandex_request(
                path,
                limit=100,
                offset=offset
            )

            embedded = data['_embedded']
            items = embedded['items']

            for item in items:

                name = item['name']
                child = path.rstrip('/') + '/' + name

                if item['type'] == 'dir':

                    scan(child)
                    continue

                if not re.fullmatch(
                    r'(?:MS|F|S|M|D)\d{5}\.(jpg|jpeg|png|webp)',
                    name,
                    re.I
                ):
                    continue

                ident = Path(name).stem.upper()

                if ident in result:
                    raise ValueError(
                        'Duplicate poster ID: ' + ident
                    )

                result[ident] = {
                    'path': child,
                    'size': item.get('size'),
                    'sha256': item.get('sha256'),
                    'md5': item.get('md5'),
                    'modified': item.get('modified'),
                }

            offset += len(items)

            if (
                not items
                or offset >= embedded['total']
            ):
                break

    scan('/')

    return result


def yandex_safe_url(url):

    parsed = urlsplit(url)
    host = parsed.hostname or ''

    allowed = (
        host == 'yandex.ru'
        or host.endswith('.yandex.ru')
        or host == 'yandex.net'
        or host.endswith('.yandex.net')
    )

    return (
        parsed.scheme == 'https'
        and allowed
        and not parsed.username
        and not parsed.password
        and parsed.port in (None, 443)
    )


class YandexSafeRedirect(
    urllib.request.HTTPRedirectHandler
):

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):

        if not yandex_safe_url(newurl):
            raise ValueError(
                'Unexpected download redirect'
            )

        return super().redirect_request(
            req, fp, code, msg, headers, newurl
        )


def valid_yandex_cache(target):

    from PIL import Image

    try:

        with Image.open(target) as im:

            if (
                im.format != 'WEBP'
                or im.width > 500
                or im.height > 750
            ):
                return False

            im.load()

        return True

    except Exception:
        return False


def prepare_yandex_posters(rows, root=ROOT):

    from PIL import Image, ImageOps

    Image.MAX_IMAGE_PIXELS = 30_000_000

    cache = root / '.poster-cache' / 'yandex'
    cache.mkdir(parents=True, exist_ok=True)

    result = {}
    downloaded = 0
    cached = 0
    failed = 0

    catalog_ids = {
        row['ID']
        for _, row in rows
    }

    selected = (
        catalog_ids & YANDEX_TEST_IDS
        if YANDEX_TEST_MODE
        else catalog_ids
    )

    print('====================')
    print('YANDEX POSTERS')
    print('Test mode:', YANDEX_TEST_MODE)

    try:

        files = yandex_list_posters()

    except Exception as exc:

        print(
            'Yandex inventory unavailable:',
            type(exc).__name__
        )

        files = None

    if files is not None:
        print('Images on Yandex Disk:', len(files))

    opener = urllib.request.build_opener(
        YandexSafeRedirect()
    )

    for ident in sorted(selected):

        if not re.fullmatch(
            r'(?:MS|F|S|M|D)\d{5}', ident
        ):
            continue

        target = cache / (ident + '.webp')
        metadata = cache / (ident + '.json')

        if files is None:

            if valid_yandex_cache(target):
                result[ident] = target
                cached += 1

            continue

        item = files.get(ident)

        if not item:
            continue

        try:

            fingerprint = (
                item['sha256']
                or item['md5']
            )

            previous = {}

            if metadata.exists():

                try:
                    previous = json.loads(
                        metadata.read_text(
                            encoding='utf-8'
                        )
                    )
                except Exception:
                    pass

            if (
                fingerprint
                and valid_yandex_cache(target)
                and previous.get('fingerprint')
                    == fingerprint
            ):

                result[ident] = target
                cached += 1

                print('Yandex cached:', ident)
                continue

            if (
                item['size']
                and item['size'] > LIMIT
            ):
                raise ValueError('Image too large')

            link = yandex_request(
                item['path'],
                download=True
            )['href']

            if not yandex_safe_url(link):
                raise ValueError(
                    'Unexpected download host'
                )

            request = urllib.request.Request(
                link,
                headers={
                    'User-Agent':
                        'SCREENCAPS catalog builder'
                }
            )

            with opener.open(
                request, timeout=30
            ) as response:

                if response.status != 200:
                    raise ValueError(
                        'Download failed'
                    )

                data = response.read(LIMIT + 1)

            if len(data) > LIMIT:
                raise ValueError('Image too large')

            if (
                item['size'] is not None
                and len(data) != item['size']
            ):
                raise ValueError('Incorrect file size')

            if (
                item['sha256']
                and hashlib.sha256(data).hexdigest()
                    != item['sha256']
            ):
                raise ValueError('SHA256 mismatch')

            if (
                item['md5']
                and hashlib.md5(data).hexdigest()
                    != item['md5']
            ):
                raise ValueError('MD5 mismatch')

            with Image.open(io.BytesIO(data)) as im:

                if im.format not in {
                    'JPEG', 'PNG', 'WEBP'
                }:
                    raise ValueError(
                        'Unsupported image format'
                    )

                if im.width * im.height > 30_000_000:
                    raise ValueError('Too many pixels')

                im = ImageOps.exif_transpose(im)
                im = im.convert('RGB')

                im.thumbnail(
                    (500, 750),
                    Image.Resampling.LANCZOS
                )

                tmp = target.with_suffix('.tmp')

                im.save(
                    tmp,
                    'WEBP',
                    quality=78,
                    method=4
                )

                tmp.replace(target)

            metadata.write_text(
                json.dumps({
                    'fingerprint': fingerprint
                }),
                encoding='utf-8'
            )

            result[ident] = target
            downloaded += 1

            print('Yandex downloaded:', ident)

        except Exception as exc:

            failed += 1

            print(
                'Yandex poster unavailable:',
                ident,
                type(exc).__name__
            )

            if valid_yandex_cache(target):

                result[ident] = target
                cached += 1

    print('Yandex downloaded:', downloaded)
    print('Yandex cached:', cached)
    print('Yandex failed:', failed)
    print('Yandex posters available:', len(result))
    print('====================')

    return result


# Сохраняем прежний загрузчик Кинопоиска.
prepare_kinopoisk_posters = prepare_posters


def prepare_posters(rows, root=ROOT):

    result = prepare_kinopoisk_posters(
        rows, root
    )

    own_posters = prepare_yandex_posters(
        rows, root
    )

    # Изображения Яндекс Диска имеют приоритет.
    result.update(own_posters)

    return result
