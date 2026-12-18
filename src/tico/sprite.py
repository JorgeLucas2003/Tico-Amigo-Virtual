"""Desenho do Tico feito com QPainter.

Por enquanto o ratinho é desenhado com formas simples, sem arquivos de
imagem. Assim qualquer pessoa pode mexer na aparência só com código. No
futuro dá para trocar por sprites/pixel art sem mudar o resto do programa.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen

from .brain import State

# Tamanho da área do ratinho (sem o balão de fala).
SPRITE_W = 110
SPRITE_H = 80
# Espaço reservado acima do ratinho para o balão de fala.
BUBBLE_H = 44

BODY = QColor("#9e9e9e")
BODY_DARK = QColor("#7a7a7a")
BELLY = QColor("#d6d6d6")
PINK = QColor("#f4a6b8")
EYE = QColor("#222222")
OUTLINE = QColor("#555555")
CHEESE = QColor("#ffd54a")


def _round_pen(color: QColor, width: float) -> QPen:
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    return pen


def draw_tico(p: QPainter, state: State, direction: int, t: float) -> None:
    """Desenha o Tico na área (0, BUBBLE_H) .. (SPRITE_W, BUBBLE_H + SPRITE_H).

    ``t`` é o tempo em segundos, usado para animar pernas, cauda e respiração.
    """
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(0, BUBBLE_H)

    # O desenho base olha para a direita; espelha quando anda para a esquerda.
    if direction < 0:
        p.translate(SPRITE_W, 0)
        p.scale(-1, 1)

    walking = state is State.WALK
    bob = 0.0
    if walking:
        bob = abs(math.sin(t * 10)) * -3
    elif state is State.SLEEP:
        bob = math.sin(t * 2) * 1.5
    elif state is State.HAPPY:
        bob = -abs(math.sin(t * 12)) * 8
    elif state is State.DRAGGED:
        bob = math.sin(t * 20) * 2
    elif state is State.EAT:
        bob = abs(math.sin(t * 16)) * 1.5  # mastigando
    p.translate(0, bob)

    # Espreguiçar: as patas da frente esticam e o corpo alonga.
    stretch = abs(math.sin(t * 2.5)) if state is State.STRETCH else 0.0
    jumping = state is State.JUMP

    pen = QPen(OUTLINE, 1.5)
    p.setPen(pen)

    # Cauda
    wag = math.sin(t * (8 if state is State.HAPPY else 3)) * 6
    tail = QPainterPath(QPointF(22, 52))
    tail.cubicTo(QPointF(5, 50 + wag), QPointF(0, 30 - wag), QPointF(10, 22 + wag))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_round_pen(PINK.darker(115), 3))
    p.drawPath(tail)
    p.setPen(pen)

    # Pernas (alternam ao andar)
    step = math.sin(t * 14) * 4 if walking else 0.0
    p.setBrush(QBrush(PINK))
    for i, lx in enumerate((34, 46, 66, 78)):
        offset = step if i % 2 == 0 else -step
        if i >= 2:
            offset += stretch * 12  # patas da frente esticadas
        if jumping:
            offset += 6 if i >= 2 else -6  # patas abertas no ar
        p.drawEllipse(QRectF(lx + offset - 4, 64, 9, 6))

    # Corpo
    p.setBrush(QBrush(BODY))
    p.drawEllipse(QRectF(20, 30 + stretch * 4, 70 + stretch * 6, 38 - stretch * 4))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(BELLY))
    p.drawEllipse(QRectF(40, 48, 40, 18))
    p.setPen(pen)

    # Cabeça
    p.setBrush(QBrush(BODY))
    p.drawEllipse(QRectF(66, 24, 36, 32))
    # Focinho
    p.drawEllipse(QRectF(92, 38, 14, 12))
    p.setBrush(QBrush(PINK))
    p.drawEllipse(QRectF(102, 40, 6, 6))

    # Orelhas
    for ex, ey in ((66, 10), (82, 6)):
        p.setBrush(QBrush(BODY_DARK))
        p.drawEllipse(QRectF(ex, ey, 22, 22))
        p.setBrush(QBrush(PINK))
        p.drawEllipse(QRectF(ex + 5, ey + 5, 12, 12))

    _draw_face(p, state, t)
    if state is State.EAT:
        _draw_cheese(p)
    p.restore()


def _draw_cheese(p: QPainter) -> None:
    """Um pedaço de queijo segurado na frente da boca."""
    wedge = QPainterPath(QPointF(97, 62))
    wedge.lineTo(QPointF(122, 62))
    wedge.lineTo(QPointF(122, 45))
    wedge.closeSubpath()
    p.setPen(QPen(CHEESE.darker(130), 1.2))
    p.setBrush(QBrush(CHEESE))
    p.drawPath(wedge)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(CHEESE.darker(115)))
    for hx, hy, r in ((115, 57, 2.5), (119, 51, 1.5), (109, 59.5, 1.5)):
        p.drawEllipse(QPointF(hx, hy), r, r)


def _draw_face(p: QPainter, state: State, t: float) -> None:
    eye_x, eye_y = 88, 34
    p.setPen(_round_pen(EYE, 2))

    if state in (State.SLEEP, State.STRETCH):
        p.drawLine(QPointF(eye_x - 3, eye_y + 2), QPointF(eye_x + 3, eye_y + 2))
    elif state in (State.HAPPY, State.EAT, State.JUMP):
        path = QPainterPath(QPointF(eye_x - 4, eye_y + 3))
        path.quadTo(QPointF(eye_x, eye_y - 3), QPointF(eye_x + 4, eye_y + 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
    else:
        # Pisca de vez em quando.
        blinking = (t % 4.0) < 0.12
        p.setBrush(QBrush(EYE))
        size = 7 if state in (State.CURIOUS, State.DRAGGED) else 5
        if blinking:
            p.drawLine(QPointF(eye_x - 3, eye_y + 2), QPointF(eye_x + 3, eye_y + 2))
        else:
            p.drawEllipse(QRectF(eye_x - size / 2, eye_y - size / 2 + 2, size, size))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor("white")))
            p.drawEllipse(QRectF(eye_x, eye_y, 2, 2))
            p.setPen(_round_pen(EYE, 2))

    if state is State.ANNOYED:
        # Sobrancelha brava.
        p.drawLine(QPointF(eye_x - 5, eye_y - 6), QPointF(eye_x + 4, eye_y - 3))

    # Bigodes
    p.setPen(QPen(OUTLINE, 1))
    for dy in (-2, 2):
        p.drawLine(QPointF(100, 44 + dy), QPointF(114, 42 + dy * 2))


def draw_bubble(p: QPainter, text: str, width: int) -> None:
    """Balão de fala acima do Tico."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = QFont()
    font.setPointSize(9)
    font.setBold(True)
    p.setFont(font)
    metrics = p.fontMetrics()
    text_w = metrics.horizontalAdvance(text)
    w = min(width - 4, text_w + 20)
    h = metrics.height() + 12
    x = (width - w) / 2
    y = 2

    path = QPainterPath()
    path.addRoundedRect(QRectF(x, y, w, h), 10, 10)
    tip = QPainterPath(QPointF(width / 2 - 6, y + h - 1))
    tip.lineTo(QPointF(width / 2 + 10, y + h + 10))
    tip.lineTo(QPointF(width / 2 + 6, y + h - 1))
    tip.closeSubpath()
    path = path.united(tip)

    p.setPen(QPen(OUTLINE, 1.5))
    p.setBrush(QBrush(QColor("white")))
    p.drawPath(path)
    p.setPen(EYE)
    p.drawText(QRectF(x, y, w, h), Qt.AlignmentFlag.AlignCenter, text)
    p.restore()
