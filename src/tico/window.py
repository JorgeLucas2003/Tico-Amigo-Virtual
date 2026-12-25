"""Janela transparente onde o Tico vive."""

from __future__ import annotations

import time
from concurrent.futures import Future, ThreadPoolExecutor

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QCursor, QGuiApplication, QPainter
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .brain import Brain, State
from .chat import ChatReply, TicoChat, build_chat
from .chat_window import ChatWindow
from .config import Config
from .memory import Memory, restore_mood, save_mood, welcome_text
from .memory_dialog import MemoryDialog
from .presence import read_presence
from .settings_dialog import SettingsDialog
from .sprite import BUBBLE_H, SPRITE_H, SPRITE_W, draw_bubble, draw_tico
from .usage import UsageTracker

FPS = 30
# Distância (px) do cursor que deixa o Tico curioso.
CURIOUS_RADIUS = 120
# Quanto o mouse precisa se mover para um clique virar "arrastar".
DRAG_THRESHOLD = 5
# Tamanho máximo da fala no balãozinho (o resto aparece na caixa de conversa).
BUBBLE_MAX_CHARS = 24
# Opções dos lembretes no menu, em minutos (0 = desligado).
BREAK_OPTIONS = (0, 1, 25, 50, 90)
WATER_OPTIONS = (0, 1, 30, 60, 120)


def interval_label(minutes: int) -> str:
    if minutes == 0:
        return "Desligado"
    if minutes == 1:
        return "A cada 1 minuto (para testar)"
    return f"A cada {minutes} minutos"


def short(text: str, limit: int = BUBBLE_MAX_CHARS) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


class TicoWindow(QWidget):
    # Emitido (da thread da IA) quando a resposta chega.
    reply_ready = Signal(object)

    def __init__(
        self,
        brain: Brain | None = None,
        config: Config | None = None,
        chat: TicoChat | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle("Tico")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool  # não aparece na barra de tarefas
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(SPRITE_W + 40, SPRITE_H + BUBBLE_H)

        min_x, max_x, floor_y = self._screen_bounds()
        self.brain = brain or Brain(min_x=min_x, max_x=max_x, floor_y=floor_y)
        self.config = config or Config.load()
        self.brain.companion.set_break(self.config.break_minutes)
        self.brain.companion.set_water(self.config.water_minutes)
        self.brain.set_do_not_disturb(self.config.do_not_disturb)
        self.usage = UsageTracker.load()
        self.memory = self._open_memory()
        self.away_seconds = (
            restore_mood(self.memory, self.brain) if self.memory is not None else None
        )
        self.chat = chat or self._make_chat()

        self.chat_window = ChatWindow()
        self.chat_window.message_sent.connect(self._on_message)
        self.reply_ready.connect(self._on_reply)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tico-ia")

        self._press_pos: QPoint | None = None
        self._grab_offset = QPoint()
        self._dragging = False
        self._cursor_was_near = False
        self._start = time.monotonic()
        self._last = self._start

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000 // FPS)

        # Lembretes e "sumiu e voltou": basta olhar uma vez por segundo.
        self._presence_timer = QTimer(self)
        self._presence_timer.timeout.connect(self._observe)
        self._presence_timer.start(1000)

        # Salva o humor de tempos em tempos (e ao sair).
        self._save_timer = QTimer(self)
        self._save_timer.timeout.connect(self.save_mood)
        self._save_timer.start(60_000)

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            screen.availableGeometryChanged.connect(self._on_screen_changed)

        self._sync_position()

    # ---------------------------------------------------------- loop
    def _tick(self) -> None:
        now = time.monotonic()
        dt = min(now - self._last, 0.1)  # evita saltos se o PC travar
        self._last = now

        self._check_cursor()
        self.brain.update(dt)
        self.setToolTip(self.mood_text())
        self._sync_position()
        self.brain.stay_still = self.chat_window.isVisible()
        if self.chat_window.isVisible():
            self.chat_window.place_above(self.pos(), self.width())
        self.update()

    def _observe(self) -> None:
        self.brain.observe(time.monotonic(), read_presence())

    def mood_text(self) -> str:
        m = self.brain.mood
        quiet = "Não perturbe ligado\n" if self.config.do_not_disturb else ""
        return (
            f"Tico está {self.brain.state.value}\n{quiet}"
            f"Energia: {m.energy:.0%}  Fome: {m.hunger:.0%}\n"
            f"Felicidade: {m.happiness:.0%}  Irritação: {m.annoyance:.0%}\n"
            f"{self.usage.summary()}"
        )

    def _check_cursor(self) -> None:
        center = self.geometry().center()
        distance = (QCursor.pos() - center).manhattanLength()
        near = distance < CURIOUS_RADIUS
        if near and not self._cursor_was_near:
            self.brain.on_cursor_near()
        self._cursor_was_near = near

    def _sync_position(self) -> None:
        self.move(int(self.brain.x), int(self.brain.y))

    def _screen_bounds(self) -> tuple[float, float, float]:
        screen = QGuiApplication.primaryScreen()
        geo = screen.availableGeometry()
        return (
            float(geo.left()),
            float(geo.right() - self.width()),
            float(geo.bottom() - self.height()),
        )

    def _on_screen_changed(self) -> None:
        self.brain.set_bounds(*self._screen_bounds())

    # ---------------------------------------------------------- conversa
    def _make_chat(self) -> TicoChat:
        return build_chat(self.config, self.usage, self.memory)

    # ---------------------------------------------------------- memória
    def _open_memory(self) -> Memory | None:
        if not self.config.memory_enabled:
            return None
        try:
            return Memory()
        except Exception:  # noqa: BLE001 - sem memória, o Tico segue funcionando
            return None

    def welcome(self) -> str:
        return welcome_text(self.away_seconds, self.brain.greeting(), self.config.user_name)

    def save_mood(self) -> None:
        if self.memory is not None:
            try:
                save_mood(self.memory, self.brain)
            except Exception:  # noqa: BLE001
                pass

    def show_memory(self) -> None:
        dialog = MemoryDialog(self.memory, self.config.memory_enabled, self)
        dialog.exec()
        enabled = dialog.enabled.isChecked()
        if enabled != self.config.memory_enabled:
            self.config.memory_enabled = enabled
            self.config.save()
            if enabled:
                self.memory = self._open_memory()
            elif self.memory is not None:
                self.memory.close()
                self.memory = None
        if dialog.cleared:
            self.chat.reset()
        self.chat = self._make_chat()

    def open_chat(self) -> None:
        self.chat_window.place_above(self.pos(), self.width())
        self.chat_window.open()
        if not self.chat_window.history.toPlainText():
            hello = "Oi! Do que vamos falar?"
            if not self.chat.online:
                hello += " (Pra eu responder de verdade, configure a IA no menu.)"
            self.chat_window.add_tico(hello)
        self.chat_window.set_footer(self.chat.usage_summary())

    def _on_message(self, text: str) -> None:
        self.chat_window.set_waiting(True)
        self.brain.express(State.CURIOUS, speech="Hmm...")
        future = self._executor.submit(self.chat.reply, text, self.brain)
        future.add_done_callback(self._emit_reply)

    def _emit_reply(self, future: Future) -> None:
        # Roda na thread da IA: o sinal leva o resultado para a thread da janela.
        try:
            reply = future.result()
        except Exception:  # noqa: BLE001
            reply = ChatReply("Ops, me perdi...", "sonolento")
        self.reply_ready.emit(reply)

    def _on_reply(self, reply: ChatReply) -> None:
        self.chat_window.set_waiting(False)
        self.chat_window.add_tico(reply.text)
        self.chat_window.set_footer(self.chat.usage_summary())
        if reply.state is not None:
            self.brain.express(reply.state, speech=short(reply.text))
        self.brain.say(short(reply.text), seconds=6)

    def configure_ai(self) -> None:
        dialog = SettingsDialog(self.config, self)
        if dialog.exec() != SettingsDialog.DialogCode.Accepted:
            return
        dialog.apply_to(self.config)
        self.config.save()
        self.chat = self._make_chat()
        self.chat_window.set_footer(self.chat.usage_summary())
        self.brain.express(
            State.HAPPY,
            speech="Agora eu sei falar!" if self.chat.online else "Fico offline, então.",
        )

    # ---------------------------------------------------------- lembretes
    def set_break_minutes(self, minutes: int) -> None:
        self.config.break_minutes = minutes
        self.brain.companion.set_break(minutes)
        self.config.save()

    def set_water_minutes(self, minutes: int) -> None:
        self.config.water_minutes = minutes
        self.brain.companion.set_water(minutes)
        self.config.save()

    def set_do_not_disturb(self, on: bool) -> None:
        self.config.do_not_disturb = on
        self.brain.set_do_not_disturb(on)
        self.config.save()

    def _add_interval_menu(self, menu: QMenu, title: str, options, current: int, choose) -> None:
        submenu = menu.addMenu(title)
        group = QActionGroup(submenu)
        # Um valor escrito à mão no config.json também aparece na lista.
        for minutes in sorted({*options, current}):
            action = submenu.addAction(interval_label(minutes))
            action.setCheckable(True)
            action.setChecked(minutes == current)
            action.triggered.connect(lambda _checked=False, m=minutes: choose(m))
            group.addAction(action)

    def quit(self) -> None:
        self.save_mood()
        self._executor.shutdown(wait=False, cancel_futures=True)
        QApplication.quit()

    # ---------------------------------------------------------- desenho
    def paintEvent(self, event) -> None:  # noqa: N802 (nome do Qt)
        p = QPainter(self)
        t = time.monotonic() - self._start
        p.translate(20, 0)
        draw_tico(p, self.brain.state, self.brain.direction, t)
        p.resetTransform()
        if self.brain.speech:
            draw_bubble(p, self.brain.speech, self.width())
        p.end()

    # ---------------------------------------------------------- mouse
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
            self._grab_offset = self._press_pos - self.pos()
            self._dragging = False

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._press_pos is None:
            return
        pos = event.globalPosition().toPoint()
        if not self._dragging and (pos - self._press_pos).manhattanLength() > DRAG_THRESHOLD:
            self._dragging = True
            self.brain.on_drag_start()
        if self._dragging:
            target = pos - self._grab_offset
            self.brain.on_drag_move(target.x(), target.y())
            self._sync_position()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self._dragging:
            self.brain.on_drag_end()
        else:
            self.brain.on_click()
        self._press_pos = None
        self._dragging = False

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.open_chat()

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        self.build_menu().exec(event.globalPos())

    def build_menu(self) -> QMenu:
        menu = QMenu(self)
        sleep = QAction("Dormir", menu)
        sleep.triggered.connect(self.brain.sleep)
        wake = QAction("Acordar", menu)
        wake.triggered.connect(self.brain.wake_up)
        feed = QAction("Dar queijo 🧀", menu)
        feed.triggered.connect(self.brain.feed)
        talk = QAction("Conversar 💬", menu)
        talk.triggered.connect(self.open_chat)
        setup = QAction("Configurar IA…", menu)
        setup.triggered.connect(self.configure_ai)
        quit_ = QAction("Sair", menu)
        quit_.triggered.connect(self.quit)
        menu.addAction(talk)
        menu.addAction(feed)
        menu.addAction(wake if self.brain.state is State.SLEEP else sleep)
        menu.addSeparator()
        self._add_interval_menu(
            menu,
            "Lembrar de pausa ☕",
            BREAK_OPTIONS,
            self.config.break_minutes,
            self.set_break_minutes,
        )
        self._add_interval_menu(
            menu,
            "Lembrar de água 💧",
            WATER_OPTIONS,
            self.config.water_minutes,
            self.set_water_minutes,
        )
        quiet = QAction("Não perturbe 🤫", menu)
        quiet.setCheckable(True)
        quiet.setChecked(self.config.do_not_disturb)
        quiet.triggered.connect(self.set_do_not_disturb)
        menu.addAction(quiet)
        menu.addSeparator()
        spent = QAction(self.usage.summary(), menu)
        spent.setEnabled(False)
        menu.addAction(spent)
        menu.addAction(setup)
        memory = QAction("Memória do Tico…", menu)
        memory.triggered.connect(self.show_memory)
        menu.addAction(memory)
        menu.addAction(quit_)
        return menu
