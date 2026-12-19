"""Ponto de entrada: ``python -m tico`` ou o comando ``tico``."""

from __future__ import annotations

import sys


def main() -> int:
    from PySide6.QtWidgets import QApplication

    from .window import TicoWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Tico")
    app.setQuitOnLastWindowClosed(True)

    tico = TicoWindow()
    tico.show()
    tico.brain.say(tico.welcome(), seconds=3.5)
    code = app.exec()
    tico.save_mood()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
