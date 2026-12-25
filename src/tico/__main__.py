"""Ponto de entrada: ``python -m tico`` ou o comando ``tico``."""

from __future__ import annotations

import sys


def main() -> int:
    from PySide6.QtWidgets import QApplication

    from .icon import app_icon
    from .window import TicoWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Tico")
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(True)

    tico = TicoWindow()
    tico.show()
    if "--self-test" in sys.argv:
        return _self_test(app, tico)
    tico.brain.say(tico.welcome(), seconds=3.5)
    code = app.exec()
    tico.save_mood()
    return code


def _self_test(app, tico) -> int:
    """Abre o Tico, roda alguns quadros e sai. Usado para testar o instalador."""
    import anthropic  # noqa: F401 - garante que a IA foi empacotada

    from .chat import build_chat
    from .config import Config

    for _ in range(10):
        tico._tick()
        app.processEvents()
    tico._observe()  # no Windows, confere as consultas de tempo parado
    build_chat(Config(provider="ollama"))
    tico.quit()
    print("Tico OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
