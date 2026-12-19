"""Ícone do Tico, desenhado com o mesmo código do ratinho (sem arquivos)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap

from .brain import State
from .sprite import BUBBLE_H, SPRITE_H, SPRITE_W, draw_tico

ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)


def icon_image(size: int = 256) -> QImage:
    """O Tico feliz, centralizado num quadrado transparente."""
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    # Cabe o ratinho inteiro (com bigodes) no quadrado, com uma margem.
    content_w, content_h = SPRITE_W + 14, SPRITE_H
    scale = size / max(content_w, content_h) * 0.95
    p.translate(
        (size - content_w * scale) / 2,
        (size - content_h * scale) / 2,
    )
    p.scale(scale, scale)
    p.translate(0, -BUBBLE_H)
    draw_tico(p, State.HAPPY, 1, t=0.0)
    p.end()
    return img


def app_icon() -> QIcon:
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(QPixmap.fromImage(icon_image(size)))
    return icon


def save_ico(path: str) -> bool:
    """Salva um .ico (usado pelo instalador do Windows)."""
    return icon_image(256).save(path, "ICO")
