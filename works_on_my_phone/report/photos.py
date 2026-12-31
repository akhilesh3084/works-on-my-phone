"""Takes a photo before every step, with a ring around the thing to tap."""

from pathlib import Path

from PIL import Image, ImageDraw

from works_on_my_phone.phone.actions import find
from works_on_my_phone.phone.device import Phone
from works_on_my_phone.search.replay import Path as Steps

RED = (220, 38, 38)


def take_photos(phone: Phone, path: Steps, folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    photos = []
    phone.start_clean()
    for number, action in enumerate(path, 1):
        screen = phone.look()
        file = folder / f"step-{number}.jpg"
        phone.photo(file)
        if action.on and (element := find(screen, action)):
            _ring(file, element.middle)
        photos.append(file)
        phone.do(action, screen)
    return photos


def _ring(file: Path, middle: tuple[int, int], size: int = 48) -> None:
    x, y = middle
    with Image.open(file) as image:
        ImageDraw.Draw(image).ellipse((x - size, y - size, x + size, y + size), outline=RED, width=7)
        image.save(file, quality=75)
