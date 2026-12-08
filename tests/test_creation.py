"""Regression checks for the creation-only fork and upstream integration."""
import base64
from io import BytesIO
import zipfile

import pytest
import xmltodict

from cbz import ComicInfo, PageInfo, PageType, AgeRating


@pytest.mark.parametrize("compression", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
@pytest.mark.parametrize("rename", [False, True])
def test_archive_content_and_direct_save(sample_image_path, tmp_path, compression, rename, monkeypatch):
    data = sample_image_path.read_bytes()
    page = PageInfo(data, "original.JPG", type=PageType.FRONT_COVER)
    comic = ComicInfo([page], number=1.5, alternate_number="2.5", title="测试漫画")
    comic.year = "2026"
    packed = comic.pack(rename=rename, compression=compression)
    def no_buffer(*args, **kwargs):
        raise AssertionError("save must not call pack")
    monkeypatch.setattr(comic, "pack", no_buffer)
    target = tmp_path / "comic.cbz"
    comic.save(target, rename=rename, compression=compression)
    for source in (BytesIO(packed), target):
        with zipfile.ZipFile(source) as archive:
            name = "page-001.jpeg" if rename else "original.JPG"
            assert archive.namelist() == ["ComicInfo.xml", name]
            assert archive.read(name) == data
            assert archive.getinfo(name).compress_type == compression
            info = xmltodict.parse(archive.read("ComicInfo.xml"))["ComicInfo"]
            assert info["Number"] == "1.5"
            assert info["AlternateNumber"] == "2.5"
            assert info["Year"] == "2026"
            assert info["Title"] == "测试漫画"
            assert info["PageCount"] == "1"
            assert info["Pages"]["Page"]["@Type"] == "FrontCover"


def test_legacy_metadata_and_sequence(sample_image_path):
    page = PageInfo.load(sample_image_path)
    comic = ComicInfo.from_pages([page], age_rating=AgeRating.PENDING)
    assert comic.number == -1
    assert "Number" not in comic.get_info()
    assert comic.age_rating == AgeRating.PENDING
    assert len(comic) == 1
    assert comic[0] is page
    assert comic[:] == [page]
    assert list(comic) == [page]
    assert page in comic
    assert PageInfo.loads(base64.b64encode(page.content).decode()).content == page.content


def test_creation_only_surface():
    for name in ("from_cbz", "from_cbr", "from_pdf", "show"):
        assert not hasattr(ComicInfo, name)
    assert not hasattr(PageInfo, "show")
    import importlib.util
    assert importlib.util.find_spec("cbz.player") is None
    assert importlib.util.find_spec("cbz.__main__") is None


def test_save_empty_comic(tmp_path):
    comic = ComicInfo([])
    target = tmp_path / "empty.cbz"
    comic.save(target)
    with zipfile.ZipFile(target) as archive:
        assert archive.namelist() == ["ComicInfo.xml"]
        info = xmltodict.parse(archive.read("ComicInfo.xml"))["ComicInfo"]
        assert info["PageCount"] == "0"
