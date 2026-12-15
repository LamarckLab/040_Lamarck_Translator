import sys

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QEnterEvent, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication

from lamarck_translator import result_window
from lamarck_translator.history import SELECTION
from lamarck_translator.result_window import (
    HTBOTTOM,
    HTBOTTOMLEFT,
    HTBOTTOMRIGHT,
    HTCLIENT,
    HTLEFT,
    HTRIGHT,
    HTTOP,
    HTTOPLEFT,
    HTTOPRIGHT,
    AUTHOR_URL,
    CLOSE_ICON_INSET,
    GWL_STYLE,
    HistoryTab,
    ResultWindow,
    STATUS_ICON_X,
    WS_CAPTION,
    WS_MAXIMIZEBOX,
    WS_MINIMIZEBOX,
    WS_THICKFRAME,
    TranslationPairCard,
    THEMES,
    format_backend_info,
    resize_hit_test,
)


def show_pairs(window, source, response):
    """Put a finished translation on screen, the way the app now does it."""
    job = window.add_job(SELECTION, "prompt", "Translating\u2026", source)
    window.complete_job(job.job_id, response)
    return job


def test_backend_info_line_names_the_model_and_effort_in_use() -> None:
    assert format_backend_info("gpt-6.2-sol", "high") == (
        "Powered by Codex  ·  gpt-6.2-sol  ·  high effort"
    )
    # an empty model means "whatever Codex defaults to"
    assert format_backend_info("", "high") == (
        "Powered by Codex  ·  Codex default model  ·  high effort"
    )
    # an empty effort is not passed to codex, so it is not advertised either
    assert format_backend_info("gpt-6.2-sol", "  ") == "Powered by Codex  ·  gpt-6.2-sol"


def test_result_window_is_not_permanently_on_top() -> None:
    # It must drop behind whatever the user clicks next, or it covers the text
    # they are trying to select for the next translation.
    QApplication.instance() or QApplication([])
    window = ResultWindow()

    flags = window.windowFlags()
    assert not (flags & Qt.WindowType.WindowStaysOnTopHint)
    assert flags & Qt.WindowType.FramelessWindowHint
    window.close()


def test_launching_opens_a_ready_window_instead_of_only_a_tray_icon() -> None:
    QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)

    window.show_welcome()

    assert window.isVisible()
    assert window.status.text() == "Ready"
    assert window.status_pill.property("state") == "ready"
    assert not window.copy_button.isEnabled(), "there is nothing to copy yet"
    body = window.message_output.toPlainText()
    assert "Alt+C" in body and "Alt+S" in body
    window.close()


def test_an_open_window_is_not_dragged_to_the_cursor_again() -> None:
    # A translation moves through loading -> result. Only the first of those
    # may place the window, or it jumps to wherever the pointer drifted and
    # undoes any move the user made while waiting.
    QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)

    window.show_loading("Translating…")
    window.move(140, 160)

    window.show_result("the translation arrives a few seconds later")

    assert (window.x(), window.y()) == (140, 160)
    window.close()


def test_a_hidden_window_is_placed_at_the_cursor_again() -> None:
    QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    placed: list[int] = []
    window._move_near_cursor = lambda: placed.append(1)

    window.show_result("first")
    window.hide()
    window.show_result("second")

    assert placed == [1, 1], "each fresh popup places itself, repeats do not"
    window.close()


def test_header_subtitle_follows_the_configured_backend() -> None:
    QApplication.instance() or QApplication([])
    window = ResultWindow()

    window.set_backend_info("gpt-6.2-sol", "high")

    assert window.subtitle_label.text() == (
        "Powered by Codex  ·  gpt-6.2-sol  ·  high effort"
    )
    window.close()


def test_bilingual_result_builds_linked_pair_cards() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window._show_near_cursor = lambda: None
    window.set_account_identity("Signed in as reader@example.com")
    response = (
        '{"pairs":['
        '{"source":"First sentence.","translation":"第一句。"},'
        '{"source":"Second sentence.","translation":"第二句。"}'
        "]}"
    )

    show_pairs(window, "First sentence. Second sentence.", response)
    app.processEvents()

    cards = window.findChildren(TranslationPairCard)
    assert len(cards) == 2
    assert cards[0].source_label.text() == "First sentence."
    assert cards[0].translation_label.text() == "第一句。"
    assert window.account_label.text() == "Signed in as reader@example.com"
    assert window._copy_text == (
        "First sentence.\n第一句。\n\nSecond sentence.\n第二句。"
    )

    cards[0].set_hovered(True)
    assert cards[0].property("hovered") is True

    window.close()


def test_screenshot_result_uses_recognized_source_in_bilingual_cards() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window._show_near_cursor = lambda: None
    response = (
        '{"pairs":[{"source":"Screenshot sentence.",'
        '"translation":"截图中的句子。"}]}'
    )

    show_pairs(window, None, response)
    app.processEvents()

    cards = window.findChildren(TranslationPairCard)
    assert len(cards) == 1
    assert cards[0].source_label.text() == "Screenshot sentence."
    assert cards[0].translation_label.text() == "截图中的句子。"
    assert window._copy_text == "Screenshot sentence.\n截图中的句子。"
    assert window.copy_button.text() == "Copy bilingual text"

    window.close()


def test_custom_title_bar_buttons_are_centered_and_work() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.show()
    app.processEvents()

    assert window.windowFlags() & Qt.WindowType.FramelessWindowHint
    minimize_center = window.title_bar.minimize_button.geometry().center().y()
    maximize_center = window.title_bar.maximize_button.geometry().center().y()
    button_center = window.title_bar.close_button.geometry().center().y()
    title_bar_center = window.title_bar.rect().center().y()
    assert abs(minimize_center - title_bar_center) <= 1
    assert abs(maximize_center - title_bar_center) <= 1
    assert abs(button_center - title_bar_center) <= 1
    assert (
        window.title_bar.minimize_button.geometry().right()
        < window.title_bar.maximize_button.geometry().left()
    )
    assert (
        window.title_bar.maximize_button.geometry().right()
        < window.title_bar.close_button.geometry().left()
    )

    window.title_bar.minimize_button.click()
    app.processEvents()
    assert window.isMinimized()
    window.showNormal()
    app.processEvents()

    window.title_bar.maximize_button.click()
    app.processEvents()
    assert window.isMaximized()
    assert window.title_bar.maximize_button.toolTip() == "Restore"

    window.title_bar.maximize_button.click()
    app.processEvents()
    assert not window.isMaximized()
    assert window.title_bar.maximize_button.toolTip() == "Maximize"

    window.title_bar.close_button.click()
    app.processEvents()
    assert not window.isVisible()


def test_success_status_updates_pill_and_child_widgets() -> None:
    QApplication.instance() or QApplication([])
    window = ResultWindow()

    window._set_status("Complete", "success")

    assert window.status_pill.property("state") == "success"
    assert window.status.text() == "Complete"
    assert window.status_dot.styleSheet() == ""
    window.close()


def test_frameless_window_edges_have_standard_resize_hit_zones() -> None:
    width, height, border = 760, 550, 9

    assert resize_hit_test(0, 0, width, height, border) == HTTOPLEFT
    assert resize_hit_test(width - 1, 0, width, height, border) == HTTOPRIGHT
    assert resize_hit_test(0, height - 1, width, height, border) == HTBOTTOMLEFT
    assert (
        resize_hit_test(width - 1, height - 1, width, height, border)
        == HTBOTTOMRIGHT
    )
    assert resize_hit_test(0, 100, width, height, border) == HTLEFT
    assert resize_hit_test(width - 1, 100, width, height, border) == HTRIGHT
    assert resize_hit_test(100, 0, width, height, border) == HTTOP
    assert resize_hit_test(100, height - 1, width, height, border) == HTBOTTOM
    assert resize_hit_test(100, 100, width, height, border) == HTCLIENT


def test_ctrl_wheel_resizes_the_sentence_text_and_plain_wheel_does_not() -> None:
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent

    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window._show_near_cursor = lambda: None
    show_pairs(window, 
        "Alpha. Beta.",
        '{"pairs":[{"source":"Alpha.","translation":"甲。"},'
        '{"source":"Beta.","translation":"乙。"}]}',
    )
    app.processEvents()
    start = window.pair_font_size()

    def wheel(delta: int, modifier: Qt.KeyboardModifier) -> None:
        viewport = window._active_page.viewport()
        event = QWheelEvent(
            QPointF(10, 10), viewport.mapToGlobal(QPoint(10, 10)),
            QPoint(0, 0), QPoint(0, delta),
            Qt.MouseButton.NoButton, modifier,
            Qt.ScrollPhase.NoScrollPhase, False,
        )
        app.sendEvent(viewport, event)
        app.processEvents()

    wheel(120, Qt.KeyboardModifier.ControlModifier)
    assert window.pair_font_size() == start + 1, "ctrl + wheel up enlarges"
    wheel(-120, Qt.KeyboardModifier.ControlModifier)
    wheel(-120, Qt.KeyboardModifier.ControlModifier)
    assert window.pair_font_size() == start - 1, "ctrl + wheel down shrinks"

    before = window.pair_font_size()
    wheel(120, Qt.KeyboardModifier.NoModifier)
    assert window.pair_font_size() == before, "a plain wheel scrolls, it does not zoom"

    # every card follows, and the size survives the next translation
    cards = window.findChildren(TranslationPairCard)
    assert all(f"font-size: {before}px" in c.source_label.styleSheet() for c in cards)
    show_pairs(window, 
        "Gamma.", '{"pairs":[{"source":"Gamma.","translation":"丙。"}]}'
    )
    app.processEvents()
    fresh = window.findChildren(TranslationPairCard)
    assert f"font-size: {before}px" in fresh[0].translation_label.styleSheet()
    window.close()


def test_pair_font_size_is_clamped_to_a_readable_range() -> None:
    from lamarck_translator.result_window import (
        MAX_PAIR_FONT_PX, MIN_PAIR_FONT_PX, clamp_pair_font_size,
    )

    assert clamp_pair_font_size(2) == MIN_PAIR_FONT_PX
    assert clamp_pair_font_size(999) == MAX_PAIR_FONT_PX
    assert clamp_pair_font_size(18) == 18


def test_both_palettes_cover_every_placeholder_in_the_sheet() -> None:
    from lamarck_translator.result_window import (
        DARK_PALETTE, LIGHT_PALETTE, WINDOW_STYLE_TEMPLATE, build_window_style,
    )
    import re

    placeholders = set(re.findall(r"\$(\w+)", WINDOW_STYLE_TEMPLATE.template))
    assert placeholders <= set(LIGHT_PALETTE), "light palette is missing a token"
    assert set(LIGHT_PALETTE) == set(DARK_PALETTE), "the palettes have drifted apart"
    for theme in ("light", "dark"):
        sheet = build_window_style(theme)
        assert "$" not in sheet, f"{theme} left a placeholder unsubstituted"
    assert build_window_style("light") != build_window_style("dark")


def test_toggling_repaints_and_flips_the_button_icon() -> None:
    QApplication.instance() or QApplication([])
    window = ResultWindow()

    window.set_theme("light")
    assert window.painted_theme() == "light"
    assert window.title_bar.theme_button._dark is False
    light_sheet = window.styleSheet()

    window.toggle_theme()
    assert window.theme() == "dark", "the button pins an explicit theme"
    assert window.painted_theme() == "dark"
    assert window.title_bar.theme_button._dark is True
    assert window.styleSheet() != light_sheet

    window.toggle_theme()
    assert window.painted_theme() == "light"
    window.close()


def test_unknown_theme_names_fall_back_to_following_the_system() -> None:
    from lamarck_translator.result_window import resolve_theme

    QApplication.instance() or QApplication([])
    window = ResultWindow()

    window.set_theme("solarized")

    assert window.theme() == "system"
    assert window.painted_theme() == resolve_theme("system")
    assert window.painted_theme() in ("light", "dark")
    window.close()


def test_the_author_credit_matches_the_account_line() -> None:
    QApplication.instance() or QApplication([])
    window = ResultWindow()

    assert window.credit_label.text() == "Developed by L. Mingkai"
    for theme in ("light", "dark"):
        window.set_theme(theme)
        # deliberately the same violet as "Signed in as ...", from one token
        assert f"color: {THEMES[theme]['account_fg']}" in window.styleSheet()
    assert window.credit_label.fontInfo().pixelSize() == (
        window.account_label.fontInfo().pixelSize()
    )
    assert window.credit_label.fontInfo().weight() == (
        window.account_label.fontInfo().weight()
    )
    assert window.credit_label.fontInfo().family() == (
        window.account_label.fontInfo().family()
    )
    window.close()


def _six_card_window(height: int = 1000):
    """A result window showing six pair cards, with a steerable cursor."""
    import lamarck_translator.result_window as rw

    app = QApplication.instance() or QApplication([])

    class FakeCursor:
        point = QPoint(0, 0)

        @classmethod
        def pos(cls):
            return cls.point

    rw.QCursor = FakeCursor
    window = ResultWindow()
    window._show_near_cursor = lambda: None
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.resize(820, height)
    window.show()
    pairs = ",".join(
        f'{{"source":"Sentence {i}.","translation":"第 {i} 句。"}}' for i in range(1, 7)
    )
    show_pairs(window, None, '{"pairs":[' + pairs + ']}')
    for _ in range(6):
        app.processEvents()
    return app, window, window.findChildren(TranslationPairCard), FakeCursor


def _point_at(app, card, cursor):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QEnterEvent

    cursor.point = card.mapToGlobal(QPoint(card.width() // 2, card.height() // 2))
    local = QPointF(card.width() / 2, card.height() / 2)
    app.sendEvent(card, QEnterEvent(local, local, cursor.point))
    for _ in range(3):
        app.processEvents()


def test_only_the_card_under_the_pointer_is_highlighted() -> None:
    # Moving straight from one card into its neighbour delivers an enter to the
    # second without a leave to the first, which used to leave both lit.
    app, window, cards, cursor = _six_card_window()

    lit = lambda: [i for i, c in enumerate(cards) if c.property("hovered")]
    _point_at(app, cards[0], cursor)
    assert lit() == [0]
    _point_at(app, cards[2], cursor)
    assert lit() == [2], "the previous card must go out"
    _point_at(app, cards[4], cursor)
    assert lit() == [4]

    cursor.point = QPoint(-5000, -5000)
    window._sync_pair_hover()
    assert lit() == [], "leaving the list clears every card"
    window.close()


def test_scrolling_under_a_still_pointer_moves_the_highlight() -> None:
    # The pointer never moves, so no leave arrives; the cards move instead.
    app, window, cards, cursor = _six_card_window(height=420)

    lit = lambda: [i for i, c in enumerate(cards) if c.property("hovered")]
    _point_at(app, cards[0], cursor)
    assert lit() == [0]

    bar = window._active_page.verticalScrollBar()
    assert bar.maximum() > 0, "the list has to be scrollable for this to mean anything"
    bar.setValue(bar.maximum())
    for _ in range(4):
        app.processEvents()

    assert lit() != [0], "the card scrolled away and must not stay lit"
    assert len(lit()) <= 1
    window.close()


def test_clicking_marks_a_sentence_as_read_until_clicked_again() -> None:
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QMouseEvent

    app, window, cards, cursor = _six_card_window()
    card = cards[1]

    def click(widget, drag: int = 0):
        local = QPointF(10, 10)
        start = widget.mapToGlobal(QPoint(10, 10))
        for kind, at in (
            (QEvent.Type.MouseButtonPress, start),
            (QEvent.Type.MouseButtonRelease, start + QPoint(drag, 0)),
        ):
            app.sendEvent(widget, QMouseEvent(
                kind, local, QPointF(at), Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
            ))
        app.processEvents()

    assert card.is_marked() is False
    click(card)
    assert card.is_marked() is True, "a click marks the sentence"
    click(card)
    assert card.is_marked() is False, "clicking again clears it"

    # marking one sentence leaves the others alone
    click(cards[3])
    assert [c.is_marked() for c in cards] == [False, False, False, True, False, False]

    # clicking the text itself works, dragging across it selects instead
    click(cards[0].translation_label)
    assert cards[0].is_marked() is True
    click(cards[0].translation_label, drag=40)
    assert cards[0].is_marked() is True, "a drag selects text, it must not toggle"
    window.close()


def test_the_mark_and_the_hover_highlight_coexist() -> None:
    from lamarck_translator.result_window import DARK_PALETTE, LIGHT_PALETTE

    app, window, cards, cursor = _six_card_window()
    card = cards[0]
    card.toggle_marked()
    _point_at(app, card, cursor)

    assert card.is_marked() is True
    assert card.property("hovered") is True, "hover still tracks a marked card"

    for palette in (LIGHT_PALETTE, DARK_PALETTE):
        for token in ("pair_marked_bg", "pair_marked_hover_bg", "pair_marked_source"):
            assert token in palette
        assert palette["pair_marked_bg"] != palette["pair_marked_hover_bg"], (
            "a marked card must still react to the pointer"
        )
    window.close()


def _run(window, source, response=None):
    """Start a job; complete it only when a response is given."""
    job = window.add_job(SELECTION, "prompt", "Translating…", source)
    if response is not None:
        window.complete_job(job.job_id, response)
    return job


def _reply(source, translation="译文。"):
    return '{"pairs":[{"source":"%s","translation":"%s"}]}' % (source, translation)


def test_starting_a_translation_does_not_take_away_the_one_being_read() -> None:
    # The whole point of running the next passage while reading this one.
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.show()

    first = _run(window, "First.", _reply("First."))
    app.processEvents()
    assert window.active_job().job_id == first.job_id

    second = _run(window, "Second.")           # still running
    app.processEvents()

    assert window.active_job().job_id == first.job_id, "stayed on what is being read"
    assert window.section.text() == "Bilingual translation"

    # ...and the finished one waits behind an unread mark rather than barging in
    window.complete_job(second.job_id, _reply("Second."))
    app.processEvents()
    assert window.active_job().job_id == first.job_id
    assert window._history.get(second.job_id).seen is False
    window.close()


def test_a_new_translation_shows_at_once_when_nothing_is_being_read() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)

    job = _run(window, "Only one.")
    app.processEvents()

    assert window.active_job().job_id == job.job_id
    assert window.history_scroll.isVisible(), "the strip carries the close cross"
    window.close()


def test_translations_accumulate_until_they_are_closed() -> None:
    # Nothing is dropped behind the reader's back: twelve translations means
    # twelve tabs, and the first is still there.
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)

    jobs = []
    for i in range(12):
        job = _run(window, f"Sentence {i}.", _reply(f"Sentence {i}."))
        window._activate_job(job.job_id)        # read it, so the next one queues
        jobs.append(job)
    app.processEvents()

    kept = [j.job_id for j in window._history.jobs]
    assert len(kept) == 12
    assert jobs[0].job_id in kept, "the oldest is kept, not evicted"
    assert len(window._tabs) == 12
    assert jobs[0].job_id in window._pages
    window.close()


def test_closing_a_tab_hands_over_to_its_neighbour() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)

    first = _run(window, "One.", _reply("One."))
    second = _run(window, "Two.", _reply("Two."))
    third = _run(window, "Three.", _reply("Three."))
    window._activate_job(second.job_id)
    app.processEvents()

    window.close_job(second.job_id)
    app.processEvents()

    # The one to its right takes over, and its page goes with it.
    assert window.active_job().job_id == third.job_id
    assert second.job_id not in window._tabs
    assert second.job_id not in window._pages
    assert [j.job_id for j in window._history.jobs] == [first.job_id, third.job_id]

    # Closing the last one falls back to its left neighbour.
    window.close_job(third.job_id)
    app.processEvents()
    assert window.active_job().job_id == first.job_id
    window.close()


def test_closing_the_only_translation_returns_to_the_welcome_text() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)

    only = _run(window, "One.", _reply("One."))
    app.processEvents()

    window.close_job(only.job_id)
    app.processEvents()

    assert window.active_job() is None
    assert window.content_stack.currentWidget() is window.message_output
    assert "Select English text" in window.message_output.toPlainText()
    assert window.history_scroll.isVisible() is False
    window.close()


def test_ctrl_w_closes_the_translation_being_read() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)

    first = _run(window, "One.", _reply("One."))
    second = _run(window, "Two.", _reply("Two."))
    window._activate_job(second.job_id)
    app.processEvents()

    window.keyPressEvent(
        QKeyEvent(
            QEvent.Type.KeyPress,
            Qt.Key.Key_W,
            Qt.KeyboardModifier.ControlModifier,
        )
    )
    app.processEvents()

    assert [j.job_id for j in window._history.jobs] == [first.job_id]
    assert window.active_job().job_id == first.job_id
    window.close()


def test_switching_back_keeps_that_translation_s_marks_and_cards() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.show()

    first = _run(window, "First.", _reply("First."))
    app.processEvents()
    window._pages[first.job_id].cards()[0].toggle_marked()

    second = _run(window, "Second.", _reply("Second."))
    window._activate_job(second.job_id)
    app.processEvents()
    assert window.active_job().job_id == second.job_id

    window._activate_job(first.job_id)
    app.processEvents()
    card = window._pages[first.job_id].cards()[0]
    assert card.source_label.text() == "First."
    assert card.is_marked() is True, "a mark survives a trip through the history"
    window.close()


def test_a_screenshot_job_cannot_be_retried() -> None:
    from lamarck_translator.history import SCREENSHOT

    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)

    job = window.add_job(SCREENSHOT, "prompt", "Reading image…")
    window.complete_job(job.job_id, _reply("From an image."))
    app.processEvents()

    assert job.can_retry is False
    assert window.retry_button.isEnabled() is False
    assert window._tabs[job.job_id].toolTip().endswith("Screenshot translation")
    window.close()


def test_changing_a_shortcut_updates_every_place_that_names_it() -> None:
    QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.show_welcome()

    assert "Alt+C" in window.shortcut_hint.text()
    assert "Alt+C" in window.message_output.toPlainText()

    window.set_hotkeys("Ctrl+Alt+1", "Ctrl+Alt+2")

    hint = window.shortcut_hint.text()
    assert "Ctrl+Alt+1" in hint and "Ctrl+Alt+2" in hint
    assert "Alt+C" not in hint and "Alt+S" not in hint
    # The welcome text names both shortcuts and stays on screen until the
    # first translation lands, so it has to be redrawn too.
    welcome = window.message_output.toPlainText()
    assert "Ctrl+Alt+1" in welcome and "Ctrl+Alt+2" in welcome
    assert "Alt+C" not in welcome


def test_changing_a_shortcut_does_not_discard_a_shown_translation() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    response = '{"pairs":[{"source":"A sentence.","translation":"一句话。"}]}'
    show_pairs(window, "A sentence.", response)
    app.processEvents()

    window.set_hotkeys("Ctrl+Alt+1", "Ctrl+Alt+2")

    # The hint updates, but the translation being read is not replaced by the
    # welcome text.
    assert "Ctrl+Alt+1" in window.shortcut_hint.text()
    assert window.content_stack.currentWidget() is not window.message_output


def test_a_late_result_for_a_closed_job_is_dropped_quietly() -> None:
    # A translation may be closed while it is still running. Its result turns
    # up afterwards and must not crash, nor bring the tab back.
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)

    keep = _run(window, "Kept.", _reply("Kept."))
    running = window.add_job(SELECTION, "prompt", "Translating…", "Slow.")
    app.processEvents()
    assert window.running_jobs() == 1

    window.close_job(running.job_id)
    app.processEvents()
    assert window.running_jobs() == 0, "a closed job is no longer in flight"

    window.complete_job(
        running.job_id, '{"pairs":[{"source":"Slow.","translation":"慢。"}]}'
    )
    app.processEvents()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    assert [j.job_id for j in window._history.jobs] == [keep.job_id]
    assert len(window.findChildren(HistoryTab)) == 1
    window.close()


def test_the_close_cross_only_appears_on_the_active_tab_and_under_the_pointer() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    first = _run(window, "One.", _reply("One."))
    _run(window, "Two.", _reply("Two."))
    window._activate_job(first.job_id)
    app.processEvents()

    active_tab = window._tabs[first.job_id]
    other_tab = next(t for i, t in window._tabs.items() if i != first.job_id)

    assert active_tab.shows_close(), "the one being read can always be shut"
    assert not other_tab.shows_close(), "a quiet tab stays clean"

    spot = QPointF(other_tab.width() / 2, other_tab.height() / 2)
    other_tab.enterEvent(QEnterEvent(spot, spot, spot))
    assert other_tab.shows_close(), "hovering reveals it"
    other_tab.leaveEvent(QEvent(QEvent.Type.Leave))
    assert not other_tab.shows_close()
    window.close()


def test_only_a_click_on_the_cross_closes_rather_than_switches() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    first = _run(window, "One.", _reply("One."))
    _run(window, "Two.", _reply("Two."))
    window._activate_job(first.job_id)
    app.processEvents()

    tab = window._tabs[first.job_id]
    centre_of_cross = QPoint(tab.width() - CLOSE_ICON_INSET, tab.height() // 2)

    assert tab.hits_close(centre_of_cross)
    assert not tab.hits_close(QPoint(STATUS_ICON_X, tab.height() // 2)), (
        "the status mark is not a close button"
    )
    assert not tab.hits_close(QPoint(tab.width() // 2, tab.height() // 2)), (
        "nor is the middle of the tab, where the time sits"
    )

    # And a tab showing no cross cannot be closed by clicking where it would be.
    other = next(t for i, t in window._tabs.items() if i != first.job_id)
    assert not other.shows_close()
    assert not other.hits_close(QPoint(other.width() - CLOSE_ICON_INSET, 13))
    window.close()


def test_the_strip_scrolls_instead_of_overlapping_its_tabs() -> None:
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.resize(760, 550)
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.show()
    for i in range(12):
        _run(window, f"Sentence {i}.", _reply(f"Sentence {i}."))
    app.processEvents()
    window.history_strip.layout().activate()
    app.processEvents()

    tabs = window.findChildren(HistoryTab)
    assert len(tabs) == 12
    # Each tab starts clear of the one before it. Sharing the width out instead
    # used to step them 68px apart while they were 126px wide, so every tab
    # covered the right of its neighbour, close cross included.
    gap = window.history_layout.spacing()
    spans = sorted((t.x(), t.x() + t.width()) for t in tabs)
    for (_, end), (start, _) in zip(spans, spans[1:]):
        assert start == end + gap, (
            "tabs must sit one after another: overlapping hides the close cross, "
            "and spreading them out makes the strip lie about how many there are"
        )

    assert window.history_strip.sizeHint().width() > window.history_scroll.width()
    assert window.history_scroll.horizontalScrollBar().maximum() > 0, "so it scrolls"
    window.close()


def test_a_few_tabs_stay_packed_at_the_left_instead_of_spreading_out() -> None:
    # With room to spare the layout would share it out between the tabs, so
    # three translations would sit far apart and read as a half-empty strip.
    app = QApplication.instance() or QApplication([])
    window = ResultWindow()
    window.resize(760, 550)
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.show()
    for i in range(3):
        _run(window, f"Sentence {i}.", _reply(f"Sentence {i}."))
    app.processEvents()
    window.history_strip.layout().activate()
    app.processEvents()

    tabs = sorted(window.findChildren(HistoryTab), key=lambda t: t.x())
    gap = window.history_layout.spacing()
    assert tabs[0].x() == 0, "the first tab starts at the left edge"
    for before, after in zip(tabs, tabs[1:]):
        assert after.x() == before.x() + before.width() + gap
    window.close()


def test_the_window_carries_the_styles_windows_snapping_requires() -> None:
    # Win+Arrow, drag-to-edge and the taskbar all go by the native style bits,
    # not by how the window is painted. A bare frameless Qt window is a plain
    # WS_POPUP, which the shell refuses to snap.
    if sys.platform != "win32":
        pytest.skip("window styles are a Windows concern")
    import ctypes

    app = QApplication.instance() or QApplication([])
    if app.platformName() == "offscreen":
        pytest.skip("no native window exists to carry the styles")
    window = ResultWindow()
    window.show()
    app.processEvents()

    user32 = ctypes.windll.user32
    user32.GetWindowLongW.restype = ctypes.c_long
    style = user32.GetWindowLongW(int(window.winId()), GWL_STYLE) & 0xFFFFFFFF

    for name, bit in (
        ("WS_THICKFRAME", WS_THICKFRAME),
        ("WS_CAPTION", WS_CAPTION),
        ("WS_MAXIMIZEBOX", WS_MAXIMIZEBOX),
        ("WS_MINIMIZEBOX", WS_MINIMIZEBOX),
    ):
        assert style & bit == bit, f"{name} missing: the shell will not snap this window"
    window.close()


def test_the_snapping_styles_draw_no_frame() -> None:
    # The styles above would normally bring back a caption bar and borders.
    # WM_NCCALCSIZE is answered so the client area fills the whole window.
    if sys.platform != "win32":
        pytest.skip("window styles are a Windows concern")
    import ctypes
    from ctypes import wintypes

    app = QApplication.instance() or QApplication([])
    if app.platformName() == "offscreen":
        pytest.skip("no native window exists to carry the styles")
    window = ResultWindow()
    window.show()
    app.processEvents()

    user32 = ctypes.windll.user32
    hwnd = int(window.winId())
    outer, inner = wintypes.RECT(), wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(outer))
    user32.GetClientRect(hwnd, ctypes.byref(inner))

    assert (outer.right - outer.left) == (inner.right - inner.left), "a border appeared"
    assert (outer.bottom - outer.top) == (inner.bottom - inner.top), "a caption appeared"
    window.close()


def _click(label, inside: bool = True) -> None:
    # A label with no geometry has an empty rect, which contains() rejects, so
    # the release would never count as being on the label.
    assert not label.rect().isEmpty(), "lay the window out before clicking"
    spot = QPointF(label.width() / 2, label.height() / 2)
    away = QPointF(label.width() + 40, label.height() + 40)
    for kind, at in ((QEvent.Type.MouseButtonPress, spot),
                     (QEvent.Type.MouseButtonRelease, spot if inside else away)):
        label.event(QMouseEvent(kind, at, at, Qt.MouseButton.LeftButton,
                                Qt.MouseButton.LeftButton,
                                Qt.KeyboardModifier.NoModifier))


def _laid_out_window(app):
    window = ResultWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.resize(820, 560)
    window.show()
    app.processEvents()
    window.layout().activate()
    app.processEvents()
    return window


def test_clicking_the_credit_opens_the_author_page(monkeypatch) -> None:
    # Patch the opener itself rather than the window method: _build_ui has
    # already connected the real one, and reassigning the attribute would
    # leave that connection live, opening a browser during the test.
    app = QApplication.instance() or QApplication([])
    window = _laid_out_window(app)

    opened: list[str] = []
    monkeypatch.setattr(result_window.QDesktopServices, "openUrl",
                        lambda url: opened.append(url.toString()))

    _click(window.credit_label)

    assert opened == ["https://github.com/LamarckLab"]
    assert AUTHOR_URL == "https://github.com/LamarckLab"
    window.close()


def test_dragging_off_the_credit_does_not_open_anything(monkeypatch) -> None:
    app = QApplication.instance() or QApplication([])
    window = _laid_out_window(app)

    opened: list[str] = []
    monkeypatch.setattr(result_window.QDesktopServices, "openUrl",
                        lambda url: opened.append(url.toString()))

    # Press on it, release somewhere else: a way to change your mind.
    _click(window.credit_label, inside=False)

    assert opened == []
    window.close()


def test_the_credit_underlines_only_while_hovered() -> None:
    QApplication.instance() or QApplication([])
    window = ResultWindow()
    label = window.credit_label

    assert not label.font().underline(), "at rest it looks like the account line"
    assert label.cursor().shape() == Qt.CursorShape.PointingHandCursor
    assert label.toolTip() == AUTHOR_URL

    spot = QPointF(label.width() / 2, label.height() / 2)
    label.enterEvent(QEnterEvent(spot, spot, spot))
    assert label.font().underline(), "hovering says it can be clicked"

    label.leaveEvent(QEvent(QEvent.Type.Leave))
    assert not label.font().underline()
    window.close()
