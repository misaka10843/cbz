import zipfile
from datetime import datetime, timezone
from enum import Enum
from io import BytesIO
from pathlib import Path
from typing import Union, List, Iterator

import xmltodict

from cbz.constants import XML_NAME, COMIC_FIELDS, PAGE_FIELDS
from cbz.models import ComicModel
from cbz.page import PageInfo
from cbz.utils import repr_attr
from cbz.encoding import validate_encoding, encode_image


class ComicInfo(ComicModel):
    """
    ComicInfo class that represents the comic book information and pages.
    """

    def __init__(self, pages: List[PageInfo], **kwargs):
        """
        Initialize the ComicInfo instance with pages and additional attributes.

        Args:
            pages (List[PageInfo]): List of PageInfo objects representing the comic pages.
            **kwargs: Additional attributes for the comic.

        Attributes:
            pages (List[PageInfo]): Stores the comic pages.
        """
        super(ComicInfo, self).__init__(**kwargs)
        self.pages = pages

    @classmethod
    def from_pages(cls, pages: List[PageInfo], **kwargs) -> 'ComicInfo':
        """
        Create a ComicInfo instance from pages and additional attributes.

        Args:
            pages (List[PageInfo]): List of PageInfo objects representing the comic pages.
            **kwargs: Additional attributes for the comic.

        Returns:
            ComicInfo: An instance of ComicInfo.
        """
        return cls(pages, **kwargs)

    def get_info(self) -> dict:
        """
        Get the comic information as a dictionary.

        Returns:
            dict: Dictionary containing comic information.
        """

        def __info(items: dict, fields: dict) -> dict:
            """
            Extract and convert field information from the provided items and fields.

            Args:
                items (dict): Dictionary containing item attributes.
                fields (dict): Dictionary containing field mappings and types.

            Returns:
                dict: Dictionary with extracted and converted field information.
            """
            content = {}
            for key, (field_key, _) in fields.items():
                item = items.get(key)
                if item and not (isinstance(item, Enum) and item.name == 'UNKNOWN' or item == -1):
                    content[field_key] = repr_attr(item)
            return content

        comic_info = __info(
            items={k: v for k, v in self.__dict__.items() if not k.startswith('_')},
            fields=COMIC_FIELDS)

        comic_pages = []
        for i, page in enumerate(self.pages):
            page_info = __info(
                items={k: v for k, v in page.__dict__.items() if not k.startswith('_')},
                fields=PAGE_FIELDS)
            page_info['@Image'] = i
            comic_pages.append(dict(sorted(page_info.items())))

        # https://github.com/anansi-project/rfcs/issues/3#issuecomment-671631676
        utcnow = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
        comic_info.update({
            '@xmlns:xsd': 'http://www.w3.org/2001/XMLSchema',
            '@xmlns:xsi': 'http://www.w3.org/2001/XMLSchema-instance',
            'FileSize': comic_info.get('FileSize', sum(p.image_size for p in self.pages)),
            'FileCreationTime': comic_info.get('FileCreationTime', utcnow),
            'FileModifiedTime': comic_info.get('FileModifiedTime', utcnow),
            'PageCount': len(self.pages),
            'Pages': {'Page': comic_pages}
        })
        return comic_info

    def _output_names(self, rename, image_format):
        names = []
        for i, page in enumerate(self.pages):
            suffix = '.' + image_format if image_format else page.suffix
            if rename or not page.name:
                name = f"page-{i + 1:03d}{suffix}"
            elif image_format:
                name = str(Path(page.name).with_suffix(suffix))
            else:
                name = page.name
            names.append(name)
        if image_format and len(set(names + [XML_NAME])) != len(names) + 1:
            raise ValueError('Image conversion would create duplicate archive names; use rename=True')
        return names

    def _write_archive(self, archive, names, image_format, lossless, quality):
        info = self.get_info()
        if image_format is None:
            self._write_info(archive, info)
        total_size = 0
        for i, (name, page) in enumerate(zip(names, self.pages)):
            content = page.content
            if image_format:
                content, width, height = encode_image(content, image_format, lossless, quality)
                page_info = info['Pages']['Page'][i]
                page_info.update({'@ImageSize': len(content), '@ImageWidth': width,
                                  '@ImageHeight': height})
            archive.writestr(name, content)
            total_size += len(content)
        if image_format:
            info['FileSize'] = total_size
            self._write_info(archive, info)

    @staticmethod
    def _write_info(archive, info):
        xml = xmltodict.unparse({'ComicInfo': info}, pretty=True)
        archive.writestr(XML_NAME, xml.replace('></Page>', ' />').encode('utf-8'))

    def pack(self, rename: bool = True, compression: int = zipfile.ZIP_STORED,
             *, image_format: str = None, lossless: bool = False, quality: int = 80) -> bytes:
        """Return CBZ bytes, optionally transcoding images to WebP or AVIF.

        image_format: None (original bytes), "webp" or "avif".
        lossless: Preserve decoded 8-bit RGB/RGBA pixels. Defaults to False.
        quality: Integer 0-100 for lossy output; ignored for lossless AVIF.
            For lossless WebP it controls compression effort, not pixel quality.
        compression: ZIP compression, independent of image encoding.
        Original pages are never modified. Multi-frame images are rejected when
        transcoding. AVIF lossless requires the avif-lossless optional extra.
        """
        image_format = validate_encoding(image_format, lossless, quality)
        names = self._output_names(rename, image_format)
        with BytesIO() as buffer:
            with zipfile.ZipFile(buffer, 'w', compression) as archive:
                self._write_archive(archive, names, image_format, lossless, quality)
            return buffer.getvalue()

    def save(self, path: Union[Path, str], rename: bool = True,
             compression: int = zipfile.ZIP_STORED, *, image_format: str = None,
             lossless: bool = False, quality: int = 80) -> None:
        """Write CBZ directly to disk with the same encoding options as pack().

        Only one encoded page is buffered at a time. Encoding failures may leave
        a partial output file; the original pages are not changed.
        """
        image_format = validate_encoding(image_format, lossless, quality)
        names = self._output_names(rename, image_format)
        with zipfile.ZipFile(Path(path), 'w', compression) as archive:
            self._write_archive(archive, names, image_format, lossless, quality)

    def __len__(self) -> int:
        """Number of pages in the comic."""
        return len(self.pages)

    def __getitem__(self, index):
        """Access a page by index or slice."""
        return self.pages[index]

    def __iter__(self) -> Iterator[PageInfo]:
        """Iterate over comic pages."""
        return iter(self.pages)

    def __contains__(self, page: PageInfo) -> bool:
        """Check if a page belongs to the comic."""
        return page in self.pages
