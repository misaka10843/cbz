"""Check actual codecs, pixel round trips and generated archive metadata."""
from io import BytesIO
import random
import zipfile

from PIL import Image
import pytest
import xmltodict

from cbz import ComicInfo, PageInfo, PageType


@pytest.fixture
def rgba_page():
    rng = random.Random(42)
    pixels = bytes(rng.randrange(256) for _ in range(32 * 32 * 4))
    with Image.frombytes('RGBA', (32, 32), pixels) as image, BytesIO() as buffer:
        image.save(buffer, format='PNG')
        return PageInfo(buffer.getvalue(), 'chapter.png', type=PageType.FRONT_COVER,
                        bookmark='Chapter 1', double=True)


@pytest.mark.parametrize('image_format', ['webp', 'avif'])
@pytest.mark.parametrize('lossless', [False, True])
@pytest.mark.parametrize('rename', [False, True])
@pytest.mark.parametrize('disk', [False, True])
def test_transcode(rgba_page, tmp_path, image_format, lossless, rename, disk):
    if image_format == 'avif' and lossless:
        pytest.importorskip('imagecodecs')
    Image.init()
    if not lossless and image_format.upper() not in Image.SAVE:
        pytest.skip('Encoder is not installed')
    page = rgba_page
    before = page.__dict__.copy()
    comic = ComicInfo([page], title='Comic', number=1.5)
    options = dict(image_format=image_format, lossless=lossless, quality=60, rename=rename)
    if disk:
        target = tmp_path / 'encoded.cbz'
        comic.save(target, **options)
    else:
        target = BytesIO(comic.pack(**options))
    with zipfile.ZipFile(target) as archive:
        name = ('page-001' if rename else 'chapter') + '.' + image_format
        data = archive.read(name)
        with Image.open(BytesIO(data)) as decoded, Image.open(BytesIO(page.content)) as original:
            assert decoded.format == image_format.upper()
            assert decoded.size == original.size
            assert 'A' in decoded.getbands()
            if lossless or image_format == 'webp':
                assert decoded.convert('RGBA').getchannel('A').tobytes() == original.getchannel('A').tobytes()
            if lossless:
                assert decoded.convert('RGBA').tobytes() == original.tobytes()
        info = xmltodict.parse(archive.read('ComicInfo.xml'))['ComicInfo']
        metadata = info['Pages']['Page']
        assert int(metadata['@ImageSize']) == len(data)
        assert int(metadata['@ImageWidth']) == 32
        assert int(metadata['@ImageHeight']) == 32
        assert metadata['@Bookmark'] == 'Chapter 1'
        assert metadata['@Type'] == 'FrontCover'
        assert metadata['@DoublePage'] == 'true'
        assert int(info['FileSize']) == len(data)
        assert info['Number'] == '1.5'
    assert page.__dict__ == before


@pytest.mark.parametrize('options', [dict(image_format='png'), dict(image_format=1),
    dict(quality=-1), dict(quality=101), dict(quality=True), dict(quality=1.5),
    dict(lossless='yes'), dict(lossless=True), dict(quality=50)])
def test_invalid_options_do_not_touch_output(tmp_path, options):
    path = tmp_path / 'existing.cbz'
    path.write_bytes(b'existing')
    with pytest.raises(ValueError):
        ComicInfo([]).save(path, **options)
    assert path.read_bytes() == b'existing'


def test_colliding_names(rgba_page):
    other = PageInfo(rgba_page.content, 'chapter.jpg')
    with pytest.raises(ValueError, match='duplicate'):
        ComicInfo([rgba_page, other]).pack(rename=False, image_format='webp')


def test_animation_is_not_silently_flattened():
    with Image.new('RGB', (8, 8), 'red') as first, Image.new('RGB', (8, 8), 'blue') as second, BytesIO() as buffer:
        first.save(buffer, format='GIF', save_all=True, append_images=[second])
        page = PageInfo(buffer.getvalue())
    with pytest.raises(ValueError, match='multi-frame'):
        ComicInfo([page]).pack(image_format='webp')


def test_quality_changes_lossy_output(rgba_page):
    comic = ComicInfo([rgba_page])
    outputs = []
    for quality in (10, 90):
        with zipfile.ZipFile(BytesIO(comic.pack(image_format='webp', quality=quality))) as archive:
            outputs.append(archive.read('page-001.webp'))
    assert outputs[0] != outputs[1]


@pytest.mark.parametrize('mode', ['RGB', 'L', 'P'])
@pytest.mark.parametrize('image_format', ['webp', 'avif'])
def test_lossless_modes(mode, image_format):
    if image_format == 'avif':
        pytest.importorskip('imagecodecs')
    with Image.new(mode, (17, 19)) as image, BytesIO() as buffer:
        if mode == 'P':
            image.putpalette([i % 256 for i in range(768)])
            image.info['transparency'] = 0
        image.save(buffer, format='PNG')
        original = PageInfo(buffer.getvalue())
    with zipfile.ZipFile(BytesIO(ComicInfo([original]).pack(image_format=image_format, lossless=True))) as archive:
        with Image.open(BytesIO(archive.read('page-001.' + image_format))) as decoded, Image.open(BytesIO(original.content)) as source:
            assert decoded.convert('RGBA').tobytes() == source.convert('RGBA').tobytes()


def test_missing_optional_avif_encoder(rgba_page, tmp_path, monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, 'imagecodecs', None)
    path = tmp_path / 'comic.cbz'
    with pytest.raises(RuntimeError, match='avif-lossless'):
        ComicInfo([rgba_page]).save(path, image_format='avif', lossless=True)
    assert not path.exists()


def test_avif_lossless_metadata_is_not_silently_dropped():
    pytest.importorskip('imagecodecs')
    with Image.new('RGB', (8, 8), 'red') as image, BytesIO() as buffer:
        exif = Image.Exif()
        exif[274] = 6
        image.save(buffer, format='PNG', exif=exif)
        page = PageInfo(buffer.getvalue())
    with pytest.raises(ValueError, match='ICC/EXIF'):
        ComicInfo([page]).pack(image_format='avif', lossless=True)
