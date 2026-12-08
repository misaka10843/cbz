# CBZ

This repository optimizes some of the content of the upstream repository for features such as better compression

## Compare upstream repository modifications

- Remove superfluous functionality and just compress it
- Optimized series number with support for floating points

## Installation

Install cbz from GitHub using git:

```shell
pip install git+https://github.com/misaka10843/cbz.git
```

or use mirrors:

```shell
pip install git+https://ghproxy.net/https://github.com/misaka10843/cbz.git
```

## Quick Start

Here's a quick example of how to create a CBZ file from a series of images:

````python
from pathlib import Path

from cbz.comic import ComicInfo
from cbz.constants import PageType, YesNo, Manga, AgeRating, Format
from cbz.page import PageInfo

PARENT = Path(__file__).parent

if __name__ == '__main__':
    paths = sorted(path for path in Path('path/to/your/images').iterdir() if path.is_file())

    # Load each page from the 'images' folder into a list of PageInfo objects
    pages = [
        PageInfo.load(
            path=path,
            type=PageType.FRONT_COVER if i == 0 else PageType.BACK_COVER if i == len(paths) - 1 else PageType.STORY
        )
        for i, path in enumerate(paths)
    ]

    # Create a ComicInfo object using ComicInfo.from_pages() method
    comic = ComicInfo.from_pages(
        pages=pages,
        title='Your Comic Title',
        series='Your Comic Series',
        number=1,
        language_iso='en',
        format=Format.WEB_COMIC,
        black_white=YesNo.NO,
        manga=Manga.NO,
        age_rating=AgeRating.PENDING
    )

    # Pack the comic book content into a CBZ file format
    cbz_content = comic.pack()

    # Define the path where the CBZ file will be saved
    cbz_path = PARENT / 'your_comic.cbz'

    # Write the CBZ content to the specified path
    cbz_path.write_bytes(cbz_content)
````

## Detailed Usage

### Creating a ComicInfo Object

The `ComicInfo` class represents a comic book with metadata and pages. It supports initialization from a list of `PageInfo` objects:

```python
from cbz.comic import ComicInfo
from cbz.page import PageInfo

# Example usage:
pages = [
    PageInfo.load(path='/path/to/page1.jpg', type=PageType.FRONT_COVER),
    PageInfo.load(path='/path/to/page2.jpg', type=PageType.STORY),
    PageInfo.load(path='/path/to/page3.jpg', type=PageType.BACK_COVER),
]

comic = ComicInfo.from_pages(
    pages=pages,
    title='My Comic',
    series='Comic Series',
    number=1,
    language_iso='en',
    format=Format.WEB_COMIC,
    black_white=YesNo.NO,
    manga=Manga.NO,
    age_rating=AgeRating.PENDING
)
```

### Packing into CBZ Format

Pack the comic into a CBZ file format:

```python
cbz_content = comic.pack()
```

## Contributors

<a href="https://github.com/hyugogirubato"><img src="https://images.weserv.nl/?url=avatars.githubusercontent.com/u/65763543?v=4&h=25&w=25&fit=cover&mask=circle&maxage=7d" alt="hyugogirubato"/></a>
<a href="https://github.com/piskunqa"><img src="https://images.weserv.nl/?url=avatars.githubusercontent.com/u/38443069?v=4&h=25&w=25&fit=cover&mask=circle&maxage=7d" alt="piskunqa"/></a>
<a href="https://github.com/OleskiiPyskun"><img src="https://images.weserv.nl/?url=avatars.githubusercontent.com/u/75667382?v=4&h=25&w=25&fit=cover&mask=circle&maxage=7d" alt="OleskiiPyskun"/></a>
<a href="https://github.com/domenicoblanco"><img src="https://images.weserv.nl/?url=avatars.githubusercontent.com/u/9018104?v=4&h=25&w=25&fit=cover&mask=circle&maxage=7d" alt="domenicoblanco"/></a>
<a href="https://github.com/RivMt"><img src="https://images.weserv.nl/?url=avatars.githubusercontent.com/u/40086827?v=4&h=25&w=25&fit=cover&mask=circle&maxage=7d" alt="RivMt"/></a>
<a href="https://github.com/flolep2607"><img src="https://images.weserv.nl/?url=avatars.githubusercontent.com/u/24566964?v=4&h=25&w=25&fit=cover&mask=circle&maxage=7d" alt="flolep2607"/></a>
<a href="https://github.com/gokender"><img src="https://images.weserv.nl/?url=avatars.githubusercontent.com/u/3709740?v=4&h=25&w=25&fit=cover&mask=circle&maxage=7d" alt="gokender"/></a>


## Licensing

This software is licensed under the terms of [MIT License](https://github.com/hyugogirubato/cbz/blob/main/LICENSE).  
You can find a copy of the license in the LICENSE file in the root folder.

* * * 

© hyugogirubato 2024
## Upstream synchronization

Merged upstream through `5ae0892` (4.0.0), retaining this fork's creation-only
API, Python 3.8 support, permissive metadata assignment, fractional comic
numbers, legacy enum names, defaults and positional constructors. The upstream
dataclass model migration is intentionally not adopted.

`pack(rename=True, compression=zipfile.ZIP_STORED)` returns archive bytes.
`save(path, rename=True, compression=zipfile.ZIP_STORED)` writes directly to disk.
Use `zipfile.ZIP_DEFLATED` to enable compression. Comics support indexing,
slicing and iteration. Invalid image data raises `cbz.InvalidImageError`.
Install optional AVIF/JPEG XL plugins with `pip install '.[pillow]'`.

The reader, CLI, CBZ/CBR/PDF import and their dependencies are excluded.
Test images are retained as regression fixtures.

## Optional image compression

Image encoding is separate from ZIP `compression`. By default, image bytes are
stored unchanged. Both `pack()` and `save()` accept these keyword-only options:

| Parameter | Default | Meaning |
| --- | --- | --- |
| `image_format` | `None` | Keep originals, or encode as `"webp"` / `"avif"` (case insensitive). |
| `lossless` | `False` | Preserve decoded 8-bit RGB/RGBA pixels when `True`. |
| `quality` | `80` | Integer 0–100. Higher means better lossy quality, usually larger files. |

```python
# WebP lossy
comic.save("comic-webp.cbz", image_format="webp", quality=80)

# WebP lossless
comic.save("comic-webp-lossless.cbz", image_format="webp", lossless=True)

# AVIF lossy
content = comic.pack(image_format="avif", quality=60)

# AVIF lossless (requires the optional encoder below)
comic.save("comic-avif-lossless.cbz", image_format="avif", lossless=True)
```

WebP requires a Pillow build with WebP support. AVIF lossy requires Pillow with
AVIF support or `pip install pillow-avif-plugin`. For genuine AVIF lossless:

```shell
pip install ".[avif-lossless]"
```

AVIF lossless uses imagecodecs and NumPy with pixel equality verification;
Pillow quality 100 alone does not guarantee an RGB pixel-perfect round trip.
`quality` is ignored for AVIF lossless; for WebP lossless it controls compression
effort, not pixel fidelity. Lossless refers to the decoded pixels, not the
original JPEG/PNG file bytes. AVIF lossless currently rejects embedded ICC/EXIF
metadata rather than dropping it; use WebP lossless for those images. Other
transcoding preserves ICC/EXIF/XMP where supported by Pillow. Animation and
multi-frame pages are rejected rather than reduced to a single frame.

Original page objects and their order are unchanged. Output filenames acquire
the correct suffix, and ComicInfo.xml sizes/dimensions match the encoded images.
With `rename=False`, duplicate names after conversion raise an error. `save()`
buffers one encoded page at a time; encoding errors may leave a partial file.
AVIF/WebP display requires support in the comic reader you use.
