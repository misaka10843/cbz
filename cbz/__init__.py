"""Create CBZ archives from images and comic metadata."""
from .comic import ComicInfo
from .page import PageInfo
from .constants import AgeRating, Format, LanguageISO, Manga, PageType, Rating, YesNo
from .exceptions import CBZError, InvalidImageError

__version__ = "3.3.7.post1"

for _plugin in ("pillow_avif", "pillow_jxl"):
    try:
        __import__(_plugin)
    except ImportError:
        pass
