from lamarck_translator.prompts import build_image_prompt, build_text_prompt


def test_text_prompt_preserves_source() -> None:
    prompt = build_text_prompt("TRANSLATE", "  Chain H residue 52  ")
    assert "Chain H residue 52" in prompt
    assert prompt.startswith("TRANSLATE")
    assert '"pairs"' in prompt
    assert '"source"' in prompt
    assert '"translation"' in prompt


def test_image_prompt_mentions_screenshot() -> None:
    prompt = build_image_prompt("TRANSLATE")
    assert "截图" in prompt
    assert '"pairs"' in prompt
    assert '"source"' in prompt
    assert '"translation"' in prompt
    assert "只输出一个合法 JSON 对象" in prompt


def test_image_prompt_asks_for_unicode_maths_not_latex() -> None:
    # Reading maths off a screenshot, the model has to choose a notation, and
    # left to itself it writes LaTeX source, which the cards then show raw.
    prompt = build_image_prompt("TRANSLATE")
    assert "Unicode" in prompt
    for banned in (r"\mathbf", r"\boldsymbol", r"\times"):
        assert banned in prompt, f"{banned} is not named as forbidden"


def test_the_maths_rule_stays_out_of_the_selection_prompt() -> None:
    # Selection mode requires every source to match the clipboard exactly, or
    # parse_translation_pairs drops back to one card holding the whole reply.
    # Telling the model to rewrite maths there would break that.
    prompt = build_text_prompt("TRANSLATE", "H_wt and H_mt")
    assert "Unicode" not in prompt
    assert "逐字保留" in prompt
