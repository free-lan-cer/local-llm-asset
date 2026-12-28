"""Private references for the image, render and character editors."""
import hashlib
import io
import re
import tempfile
from pathlib import Path
from contextlib import contextmanager

from PIL import Image, ImageOps

import engine


ROOT = engine.ROOT / 'state' / 'image_references'
MAX_UPLOAD = 32 * 1024 * 1024


def path(uid):
    if not re.fullmatch('[a-f0-9]{32}', uid):
        raise ValueError('잘못된 참고 이미지 ID입니다.')
    return ROOT / (uid + '.png')


def store(image):
    buffer = io.BytesIO()
    image.save(buffer, 'PNG', compress_level=3)
    data = buffer.getvalue()
    uid = hashlib.sha256(data).hexdigest()[:32]
    target = path(uid)
    if not target.is_file():
        ROOT.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=ROOT, delete=False) as tmp:
            tmp.write(data)
        Path(tmp.name).replace(target)
    return dict(id=uid, width=image.width, height=image.height)


def upload(stream, length):
    if not 0 < length <= MAX_UPLOAD:
        raise ValueError('참고 이미지는 32 MB까지 올릴 수 있습니다.')
    raw = stream.read(length)
    if len(raw) != length:
        raise ValueError('이미지 전송이 완료되지 않았습니다.')
    with Image.open(io.BytesIO(raw), formats=['PNG','JPEG','WEBP']) as src:
        if src.width*src.height > 25_000_000 or getattr(src,'is_animated',False):
            raise ValueError('2,500만 화소 이하의 정지 이미지를 사용하세요.')
        rgba = ImageOps.exif_transpose(src).convert('RGBA')
        rgba.thumbnail((4096,4096), Image.Resampling.LANCZOS)
        image = Image.new('RGB', rgba.size, 'white')
        image.paste(rgba, mask=rgba.getchannel('A'))
        return store(image)


def load(uid):
    if not uid:
        return None
    if not path(uid).is_file():
        raise ValueError('참고 이미지를 찾을 수 없습니다. 다시 연결하거나 해제해 주세요.')
    with Image.open(path(uid)) as image:
        return image.convert('RGB')


@contextmanager
def comfy_input(image, size):
    # The managed ComfyUI server only accepts filenames under its input directory.
    directory = engine.RUN / 'ComfyUI' / 'input'
    directory.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix='forge_', suffix='.png', dir=directory, delete=False) as tmp:
        source = Path(tmp.name)
    try:
        prepared = ImageOps.pad(image, size, method=Image.Resampling.LANCZOS, color=image.getpixel((0,0)))
        prepared.save(source, compress_level=2)
        yield source.name
    finally:
        source.unlink(missing_ok=True)
