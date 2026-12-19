"""Gera o Tico como programa que roda sem Python instalado.

Uso (na raiz do repositório, com as dependências de build instaladas):

    pip install -e ".[build]"
    python scripts/build.py

O resultado fica em ``dist/Tico/`` (pasta com ``Tico.exe`` no Windows).
No Windows, o GitHub Actions ainda empacota essa pasta no instalador
``TicoSetup.exe`` com o Inno Setup (veja ``packaging/tico.iss``).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"


# Partes do Qt que o Tico não usa: deixa o programa menor.
_UNUSED_QT = (
    "QtQml QtQuick QtQuickWidgets QtPdf QtPdfWidgets QtWebEngineCore "
    "QtWebEngineWidgets QtMultimedia QtCharts QtDataVisualization Qt3DCore "
    "QtBluetooth QtSql QtTest QtDesigner QtOpenGL QtOpenGLWidgets"
).split()
EXCLUDES = [arg for mod in _UNUSED_QT for arg in ("--exclude-module", f"PySide6.{mod}")]


def make_icon() -> Path:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.path.insert(0, str(ROOT / "src"))
    from PySide6.QtGui import QGuiApplication

    from tico.icon import save_ico

    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    BUILD.mkdir(exist_ok=True)
    ico = BUILD / "tico.ico"
    if not save_ico(str(ico)):
        raise SystemExit("Não consegui gerar o ícone (o Qt precisa do plugin de imagens ICO).")
    return ico


def main() -> int:
    ico = make_icon()
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--name",
        "Tico",
        "--windowed",  # sem janela de terminal
        "--onedir",  # abre mais rápido que --onefile
        "--icon",
        str(ico),
        "--paths",
        str(ROOT / "src"),
        "--collect-submodules",
        "tico",
        *EXCLUDES,
        "--distpath",
        str(ROOT / "dist"),
        "--workpath",
        str(BUILD / "pyinstaller"),
        "--specpath",
        str(BUILD),
        str(ROOT / "src" / "main.py"),
    ]
    print(" ".join(cmd))
    return subprocess.call(cmd, cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
