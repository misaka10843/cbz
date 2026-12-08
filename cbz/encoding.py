"""Optional image encoding for CBZ output."""

from io import BytesIO

from PIL import Image


def validate_encoding(image_format, lossless, quality):
    if image_format is not None:
        if not isinstance(image_format, str) or image_format.lower() not in ('webp', 'avif'):
            raise ValueError('image_format must be None, "webp" or "avif"')
        image_format = image_format.lower()
    if not isinstance(lossless, bool):
        raise ValueError('lossless must be a bool')
    if isinstance(quality, bool) or not isinstance(quality, int) or not 0 <= quality <= 100:
        raise ValueError('quality must be an integer between 0 and 100')
    if image_format is None:
        if lossless or quality != 80:
            raise ValueError('image_format is required when setting lossless or quality')
        return None
    if image_format == 'avif' and lossless:
        try:
            import imagecodecs
            import numpy
        except ImportError as exc:
            raise RuntimeError('AVIF lossless encoding requires: pip install "cbz[avif-lossless]"') from exc
        if not imagecodecs.AVIF.available:
            raise RuntimeError('The installed imagecodecs has no AVIF encoder')
    else:
        Image.init()
        if image_format.upper() not in Image.SAVE:
            raise RuntimeError('No {} encoder available; install a Pillow build with {} support{}'.format(
                image_format.upper(), image_format.upper(),
                ' or pillow-avif-plugin' if image_format == 'avif' else ''))
    return image_format


def encode_image(content, image_format, lossless, quality):
    """Encode one static image, retaining its decoded RGB/RGBA pixels in lossless mode."""
    with Image.open(BytesIO(content)) as source:
        if getattr(source, 'n_frames', 1) != 1:
            raise ValueError('Animated or multi-frame images cannot be transcoded as a comic page')
        if lossless and source.mode not in ('1', 'L', 'LA', 'P', 'RGB', 'RGBA'):
            raise ValueError('Lossless encoding supports only 8-bit RGB/RGBA, grayscale or palette images')
        mode = 'RGBA' if 'A' in source.getbands() or 'transparency' in source.info else 'RGB'
        with source.convert(mode) as image:
            if image_format == 'avif' and lossless:
                import imagecodecs
                import numpy as np

                if source.info.get('icc_profile') or source.getexif():
                    raise ValueError('AVIF lossless encoding does not support ICC/EXIF metadata; use WebP lossless')
                content = imagecodecs.avif_encode(np.asarray(image), level=100)
                # Do not silently claim losslessness with an incompatible codec build.
                decoded = imagecodecs.avif_decode(content)
                if not np.array_equal(decoded, np.asarray(image)):
                    raise RuntimeError('The AVIF encoder did not preserve the original pixels')
            else:
                options = {'quality': quality}
                if image_format == 'webp':
                    options.update(lossless=lossless, exact=True)
                for key in ('icc_profile', 'exif', 'xmp'):
                    if source.info.get(key):
                        options[key] = source.info[key]
                with BytesIO() as buffer:
                    image.save(buffer, format=image_format.upper(), **options)
                    content = buffer.getvalue()
            return content, image.width, image.height
