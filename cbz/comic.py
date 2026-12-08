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

    def pack(self, rename: bool = True, compression: int = zipfile.ZIP_STORED) -> bytes:
        """Pack the comic into CBZ format (ZIP archive).

        Args:
            rename: If True, rename pages to sequential format (page-001.jpg).
            compression: ZIP compression method (default: ZIP_STORED).

        Returns:
            Binary data of the CBZ file.
        """
        buf = BytesIO()
        with zipfile.ZipFile(buf, "w", compression) as zf:
            # Write XML metadata
            xml_content = xmltodict.unparse({"ComicInfo": self.get_info()}, pretty=True)
            zf.writestr(XML_NAME, xml_content.replace("></Page>", " />").encode("utf-8"))

            # Write pages
            for i, page in enumerate(self.pages):
                name = page.name
                if not name or rename:
                    name = f"page-{i + 1:03d}{page.suffix}"
                zf.writestr(name, page.content)

        data = buf.getvalue()
        buf.close()
        return data

    def save(self, path: Union[Path, str], rename: bool = True,
             compression: int = zipfile.ZIP_STORED) -> None:
        """Save the comic as a CBZ file directly to disk.

        More memory-efficient than pack() for large comics since it
        writes directly to the file without an intermediate buffer.

        Args:
            path: Destination file path for the .cbz file.
            rename: If True, rename pages to sequential format (page-001.jpg).
            compression: ZIP compression method (default: ZIP_STORED).
        """
        with zipfile.ZipFile(Path(path), "w", compression) as zf:
            xml_content = xmltodict.unparse({"ComicInfo": self.get_info()}, pretty=True)
            zf.writestr(XML_NAME, xml_content.replace("></Page>", " />").encode("utf-8"))

            for i, page in enumerate(self.pages):
                name = page.name
                if not name or rename:
                    name = f"page-{i + 1:03d}{page.suffix}"
                zf.writestr(name, page.content)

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
