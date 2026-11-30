"""Single-shot screen and clipboard image capture in physical pixels."""

from __future__ import annotations

from io import BytesIO

from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QGuiApplication, QImage, QPixmap


def qimage_to_pil(qimg: QImage) -> Image.Image:
    """Convert a QImage directly to an RGB PIL Image in memory."""
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    qimg.save(buf, "PNG")
    data = bytes(buf.data())
    buf.close()
    return Image.open(BytesIO(data)).convert("RGB")


def pil_to_qpixmap(img: Image.Image) -> QPixmap:
    """Convert a PIL Image to a QPixmap in memory."""
    buf = BytesIO()
    img.save(buf, format="PNG")
    qimg = QImage.fromData(buf.getvalue(), "PNG")
    return QPixmap.fromImage(qimg)


def capture_virtual_desktop_physical() -> tuple[Image.Image, dict]:
    """Perform ONE single screen grab across all monitors in physical pixels.

    Returns (pil_image, metadata) where metadata contains physical origin (min_x, min_y)
    and full physical resolution [width, height].
    """
    screens = QGuiApplication.screens()
    if not screens:
        raise RuntimeError("No display screens detected.")

    captures: list[tuple[int, int, Image.Image]] = []
    for scr in screens:
        geo = scr.geometry()
        dpr = float(scr.devicePixelRatio() or 1.0)
        pix = scr.grabWindow(0)
        pil_img = qimage_to_pil(pix.toImage())
        phys_x = int(round(geo.x() * dpr))
        phys_y = int(round(geo.y() * dpr))
        captures.append((phys_x, phys_y, pil_img))

    min_x = min(x for x, _, _ in captures)
    min_y = min(y for _, y, _ in captures)
    max_x = max(x + im.width for x, _, im in captures)
    max_y = max(y + im.height for _, y, im in captures)

    canvas = Image.new("RGB", (max_x - min_x, max_y - min_y), (0, 0, 0))
    for px, py, im in captures:
        canvas.paste(im, (px - min_x, py - min_y))

    meta = {
        "origin": [min_x, min_y],
        "resolution": [canvas.width, canvas.height],
    }
    return canvas, meta


def crop_physical_region(full_img: Image.Image, region: dict) -> Image.Image:
    """Crop a saved physical-pixel region {x, y, w, h} from a full desktop frame."""
    x = max(0, int(region.get("x", 0)))
    y = max(0, int(region.get("y", 0)))
    w = max(1, int(region.get("w", 1)))
    h = max(1, int(region.get("h", 1)))
    x2 = min(full_img.width, x + w)
    y2 = min(full_img.height, y + h)
    if x2 <= x or y2 <= y:
        raise ValueError("Saved capture region lies outside the current screen bounds.")
    return full_img.crop((x, y, x2, y2))


def read_clipboard_image() -> Image.Image | None:
    """Perform ONE single clipboard read for an image (Ctrl+V)."""
    cb = QGuiApplication.clipboard()
    if cb is None:
        return None
    qimg = cb.image()
    if qimg.isNull():
        return None
    return qimage_to_pil(qimg)
