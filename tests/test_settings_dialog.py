from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from lamarck_translator.hotkeys import parse_hotkey
from lamarck_translator.result_window import build_window_style
from lamarck_translator.settings_dialog import (
    HotkeyField,
    SettingsDialog,
    describe_shortcut,
    key_name,
    modifier_parts,
)


CTRL = Qt.KeyboardModifier.ControlModifier
ALT = Qt.KeyboardModifier.AltModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier
WIN = Qt.KeyboardModifier.MetaModifier
NONE = Qt.KeyboardModifier.NoModifier


def press(field: HotkeyField, key, modifiers=NONE) -> None:
    field.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, key, modifiers))


def make_dialog(apply_hotkeys, text="Alt+C", screenshot="Alt+S"):
    QApplication.instance() or QApplication([])
    return SettingsDialog(
        text, screenshot, build_window_style("light"), apply_hotkeys
    )


def test_a_shortcut_needs_at_least_one_modifier() -> None:
    # A bare letter would register globally and swallow that key everywhere.
    assert describe_shortcut(NONE, Qt.Key.Key_C) is None
    assert describe_shortcut(ALT, Qt.Key.Key_C) == "Alt+C"


def test_letters_digits_and_function_keys_are_accepted() -> None:
    assert describe_shortcut(CTRL, Qt.Key.Key_Z) == "Ctrl+Z"
    assert describe_shortcut(CTRL, Qt.Key.Key_7) == "Ctrl+7"
    assert describe_shortcut(ALT, Qt.Key.Key_F9) == "Alt+F9"
    assert describe_shortcut(ALT, Qt.Key.Key_F24) == "Alt+F24"


def test_keys_that_cannot_be_a_shortcut_are_refused() -> None:
    for key in (Qt.Key.Key_Tab, Qt.Key.Key_Space, Qt.Key.Key_Backspace,
                Qt.Key.Key_Left, Qt.Key.Key_Escape):
        assert key_name(key) is None
        assert describe_shortcut(CTRL, key) is None


def test_modifiers_are_written_in_a_fixed_order() -> None:
    # Whatever order they are held in, the string reads the conventional way.
    assert modifier_parts(SHIFT | CTRL | ALT) == ["Ctrl", "Alt", "Shift"]
    assert describe_shortcut(WIN | SHIFT | CTRL, Qt.Key.Key_K) == "Ctrl+Shift+Win+K"


def test_every_captured_shortcut_parses_as_a_hotkey() -> None:
    """The recorder and the registrar must agree on the string format."""
    combinations = [
        (ALT, Qt.Key.Key_C),
        (CTRL | ALT, Qt.Key.Key_S),
        (CTRL | SHIFT, Qt.Key.Key_1),
        (WIN | ALT, Qt.Key.Key_F12),
        (CTRL | ALT | SHIFT | WIN, Qt.Key.Key_Q),
    ]
    for modifiers, key in combinations:
        value = describe_shortcut(modifiers, key)
        assert value is not None
        parse_hotkey(value)  # raises if the two modules ever drift apart


def test_capturing_records_the_pressed_combination() -> None:
    QApplication.instance() or QApplication([])
    field = HotkeyField("Alt+C")
    changes: list[str] = []
    field.value_changed.connect(lambda: changes.append(field.value()))

    field.start_capture()
    assert field.is_capturing()
    assert field.property("capturing") == "true"

    press(field, Qt.Key.Key_Control, CTRL)  # held down, not the key itself
    assert field.is_capturing()
    assert field.value() == "Alt+C"

    press(field, Qt.Key.Key_T, CTRL | SHIFT)
    assert not field.is_capturing()
    assert field.value() == "Ctrl+Shift+T"
    assert changes == ["Ctrl+Shift+T"]


def test_escape_cancels_a_capture_and_keeps_the_old_shortcut() -> None:
    QApplication.instance() or QApplication([])
    field = HotkeyField("Alt+C")
    field.start_capture()
    press(field, Qt.Key.Key_Escape)

    assert not field.is_capturing()
    assert field.value() == "Alt+C"
    assert field.text() == "Alt+C"


def test_an_unusable_key_reports_and_keeps_recording() -> None:
    QApplication.instance() or QApplication([])
    field = HotkeyField("Alt+C")
    messages: list[str] = []
    field.rejected.connect(messages.append)

    field.start_capture()
    press(field, Qt.Key.Key_C)  # no modifier

    assert field.is_capturing()  # still waiting, so it can be tried again
    assert field.value() == "Alt+C"
    assert len(messages) == 1


def test_recording_one_field_stops_the_other() -> None:
    dialog = make_dialog(lambda text, screenshot: None)
    dialog.text_field.start_capture()
    dialog.screenshot_field.start_capture()

    assert not dialog.text_field.is_capturing()
    assert dialog.screenshot_field.is_capturing()


def test_two_actions_cannot_share_one_shortcut() -> None:
    calls: list[tuple[str, str]] = []
    dialog = make_dialog(lambda text, screenshot: calls.append((text, screenshot)))
    dialog.screenshot_field.set_value("Alt+C")

    dialog._save()

    assert calls == []  # never even attempted
    assert dialog.error_label.isVisible() or dialog.error_label.text()
    assert "same shortcut" in dialog.error_label.text()
    assert dialog.result() != int(SettingsDialog.DialogCode.Accepted)


def test_a_shortcut_another_app_owns_is_reported_in_place() -> None:
    taken = "Unable to register Ctrl+Alt+K. Another app may already be using it."
    dialog = make_dialog(lambda text, screenshot: taken)
    dialog.text_field.set_value("Ctrl+Alt+K")

    dialog._save()

    # Reported without closing, so the shortcut can be changed and retried.
    assert dialog.error_label.text() == taken
    assert dialog.result() != int(SettingsDialog.DialogCode.Accepted)


def test_saving_hands_both_shortcuts_over() -> None:
    calls: list[tuple[str, str]] = []

    def apply(text: str, screenshot: str) -> None:
        calls.append((text, screenshot))
        return None

    dialog = make_dialog(apply)
    dialog.text_field.set_value("Ctrl+Alt+C")

    dialog._save()

    assert calls == [("Ctrl+Alt+C", "Alt+S")]
    assert dialog.result() == int(SettingsDialog.DialogCode.Accepted)


def test_saving_ends_an_unfinished_capture_first() -> None:
    calls: list[tuple[str, str]] = []
    dialog = make_dialog(lambda text, screenshot: calls.append((text, screenshot)))
    dialog.text_field.start_capture()

    dialog._save()

    assert not dialog.text_field.is_capturing()
    assert calls == [("Alt+C", "Alt+S")]
