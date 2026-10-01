from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


CAPTURE_PROMPT = "Press a shortcut…"

# Pressing Ctrl alone must not end the capture, so the keys that only ever act
# as modifiers are recognised and echoed back rather than treated as the key.
MODIFIER_KEYS = frozenset(
    {
        Qt.Key.Key_Control,
        Qt.Key.Key_Alt,
        Qt.Key.Key_AltGr,
        Qt.Key.Key_Shift,
        Qt.Key.Key_Meta,
    }
)

INVALID_KEY_MESSAGE = (
    "Use Ctrl, Alt, Shift or Win together with a letter, a digit, or F1-F24."
)


def modifier_parts(modifiers: Qt.KeyboardModifier) -> list[str]:
    """The held modifiers, in the order they are conventionally written."""
    parts: list[str] = []
    if modifiers & Qt.KeyboardModifier.ControlModifier:
        parts.append("Ctrl")
    if modifiers & Qt.KeyboardModifier.AltModifier:
        parts.append("Alt")
    if modifiers & Qt.KeyboardModifier.ShiftModifier:
        parts.append("Shift")
    if modifiers & Qt.KeyboardModifier.MetaModifier:
        parts.append("Win")
    return parts


def key_name(key: int) -> str | None:
    """The name parse_hotkey expects, or None if this key cannot be one."""
    if Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
        return chr(key)
    if Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
        return chr(key)
    if Qt.Key.Key_F1 <= key <= Qt.Key.Key_F24:
        return f"F{key - Qt.Key.Key_F1 + 1}"
    return None


def describe_shortcut(modifiers: Qt.KeyboardModifier, key: int) -> str | None:
    """Render a key press as a configuration string, or None if unusable.

    At least one modifier is required. A bare letter would register globally
    and swallow that key in every other app on the machine.
    """
    parts = modifier_parts(modifiers)
    if not parts:
        return None
    name = key_name(key)
    if name is None:
        return None
    return "+".join([*parts, name])


class HotkeyField(QPushButton):
    """Shows a shortcut, and records a new one when clicked.

    The keyboard is grabbed for the duration rather than focused, so the field
    never draws a focus rectangle and the dialog keeps its Esc handling.
    """

    capture_started = Signal()
    value_changed = Signal()
    rejected = Signal(str)

    def __init__(self, value: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("hotkeyField")
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._value = value
        self._capturing = False
        self.setProperty("capturing", "false")
        self.clicked.connect(self.start_capture)
        self._refresh()

    def value(self) -> str:
        return self._value

    def set_value(self, value: str) -> None:
        self._value = value
        self._refresh()

    def is_capturing(self) -> bool:
        return self._capturing

    def start_capture(self) -> None:
        if self._capturing:
            return
        self._capturing = True
        self._apply_capturing()
        self.setText(CAPTURE_PROMPT)
        if self.isVisible():
            # Grabbing rather than focusing keeps the focus rectangle away and
            # leaves the dialog's own Esc handling alone.
            self.grabKeyboard()
        self.capture_started.emit()

    def stop_capture(self, value: str | None = None) -> None:
        if not self._capturing:
            return
        self._capturing = False
        self.releaseKeyboard()
        self._apply_capturing()
        if value is not None:
            self._value = value
            self._refresh()
            self.value_changed.emit()
        else:
            self._refresh()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if not self._capturing:
            super().keyPressEvent(event)
            return

        event.accept()
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.stop_capture()
            return
        if key in MODIFIER_KEYS:
            # Echo what is held so far, so the field reacts as keys go down.
            parts = modifier_parts(event.modifiers())
            self.setText(" + ".join(parts) + " + …" if parts else CAPTURE_PROMPT)
            return

        value = describe_shortcut(event.modifiers(), key)
        if value is None:
            self.setText(CAPTURE_PROMPT)
            self.rejected.emit(INVALID_KEY_MESSAGE)
            return
        self.stop_capture(value)

    def hideEvent(self, event) -> None:  # noqa: N802
        self.stop_capture()
        super().hideEvent(event)

    def _refresh(self) -> None:
        self.setText(self._value)
        self.setToolTip(f"Click, then press the shortcut you want ({self._value})")

    def _apply_capturing(self) -> None:
        self.setProperty("capturing", "true" if self._capturing else "false")
        style = self.style()
        style.unpolish(self)
        style.polish(self)


class SettingsDialog(QDialog):
    """The shortcut settings, as a frameless panel matching the window theme.

    Applying is delegated: `apply_hotkeys` returns None when the pair was
    accepted, or a message to show in place. Registration can fail because
    another app owns the shortcut, and that has to be reported without
    closing the dialog or taking the app down with it.
    """

    def __init__(
        self,
        text_hotkey: str,
        screenshot_hotkey: str,
        style_sheet: str,
        apply_hotkeys: Callable[[str, str], str | None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        # Without this the dialog's own background fills the rounded corners,
        # which shows as four bright notches against the dark theme.
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self.setStyleSheet(style_sheet)
        self._apply_hotkeys = apply_hotkeys
        self._drag_origin: QPoint | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        frame = QWidget()
        frame.setObjectName("settingsDialog")
        root.addWidget(frame)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(0)

        title = QLabel("Settings")
        title.setObjectName("settingsTitle")
        layout.addWidget(title)
        layout.addSpacing(18)

        self.text_field = self._add_row(layout, "SELECTION TRANSLATION", text_hotkey)
        layout.addSpacing(14)
        self.screenshot_field = self._add_row(
            layout, "SCREENSHOT TRANSLATION", screenshot_hotkey
        )
        layout.addSpacing(12)

        hint = QLabel("Click a field, then press the shortcut. Esc cancels.")
        hint.setObjectName("settingsHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.error_label = QLabel("")
        self.error_label.setObjectName("settingsError")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        layout.addSpacing(8)
        layout.addWidget(self.error_label)

        layout.addSpacing(18)
        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.setSpacing(8)
        buttons.addStretch(1)

        cancel = QPushButton("Cancel")
        cancel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)

        save = QPushButton("Save")
        save.setProperty("variant", "primary")
        save.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        save.clicked.connect(self._save)
        buttons.addWidget(save)
        layout.addLayout(buttons)

        self.setFixedWidth(400)

    def values(self) -> tuple[str, str]:
        return self.text_field.value(), self.screenshot_field.value()

    def _add_row(self, layout: QVBoxLayout, label: str, value: str) -> HotkeyField:
        caption = QLabel(label)
        caption.setObjectName("settingsFieldLabel")
        layout.addWidget(caption)
        layout.addSpacing(6)

        field = HotkeyField(value)
        field.capture_started.connect(lambda f=field: self._only_capturing(f))
        field.value_changed.connect(self._clear_error)
        field.rejected.connect(self._show_error)
        layout.addWidget(field)
        return field

    def _only_capturing(self, active: HotkeyField) -> None:
        """One field records at a time; clicking the other ends the first."""
        self._clear_error()
        for field in (self.text_field, self.screenshot_field):
            if field is not active:
                field.stop_capture()

    def _show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.show()

    def _clear_error(self) -> None:
        self.error_label.clear()
        self.error_label.hide()

    def _save(self) -> None:
        for field in (self.text_field, self.screenshot_field):
            field.stop_capture()

        text_value, screenshot_value = self.values()
        if text_value.casefold() == screenshot_value.casefold():
            self._show_error(
                "Both actions have the same shortcut. Give them different ones."
            )
            return

        message = self._apply_hotkeys(text_value, screenshot_value)
        if message is not None:
            self._show_error(message)
            return
        self.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_origin is not None:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self._drag_origin = None
        super().mouseReleaseEvent(event)
