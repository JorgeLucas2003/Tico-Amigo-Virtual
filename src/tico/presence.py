"""Pergunta ao Windows se a pessoa está no computador.

Só usa duas consultas prontas do Windows: *há quantos segundos* não há mouse
nem teclado e *se* algo está em tela cheia. Não lê teclas, cliques, títulos de
janelas nem o que está na tela, e não guarda nem envia nada.

Em outros sistemas devolve sempre "a pessoa está aqui": os lembretes funcionam
pelo tempo de Tico aberto, mas ele não percebe quando você sai.
"""

from __future__ import annotations

import sys

from .companion import Presence

# Respostas de SHQueryUserNotificationState.
_NOT_PRESENT = 1  # tela bloqueada ou protetor de tela
_FULLSCREEN = (2, 3, 4)  # tela cheia, jogo em Direct3D, apresentação

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class _LastInputInfo(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    def _idle_seconds() -> float:
        info = _LastInputInfo()
        info.cbSize = ctypes.sizeof(info)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            raise ctypes.WinError()
        ticks = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
        return elapsed_ms(ticks, info.dwTime) / 1000

    def _notification_state() -> int:
        state = ctypes.c_int()
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) != 0:
            return 0
        return state.value

    def read_presence() -> Presence:
        state = _notification_state()
        return Presence(
            idle_seconds=_idle_seconds(),
            fullscreen=state in _FULLSCREEN,
            locked=state == _NOT_PRESENT,
        )

else:

    def read_presence() -> Presence:
        return Presence()


def elapsed_ms(now: int, before: int) -> int:
    """Diferença entre dois relógios de 32 bits, que voltam a zero a cada 49 dias."""
    diff = (now - before) & 0xFFFFFFFF
    # "before" um tiquinho à frente de "now" vira um número enorme: é zero.
    return diff if diff < 0x80000000 else 0
