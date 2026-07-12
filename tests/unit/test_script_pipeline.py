"""Unit tests: normalization, pronunciation, chunking, placeholder detection."""
import pytest

from narrateddeck.domain.narration.chunking import chunk_script, split_sentences
from narrateddeck.domain.narration.normalize import normalize_for_speech, number_to_words
from narrateddeck.domain.narration.pipeline import prepare_script
from narrateddeck.domain.narration.placeholder import is_missing, is_placeholder
from narrateddeck.domain.narration.pronunciation import PronunciationDictionary, PronunciationRule

pytestmark = pytest.mark.unit


class TestNumbers:
    def test_small(self):
        assert number_to_words(7) == "seven"

    def test_tens(self):
        assert number_to_words(42) == "forty-two"

    def test_hundreds(self):
        assert number_to_words(645) == "six hundred forty-five"

    def test_thousands(self):
        assert number_to_words(1500) == "one thousand five hundred"


class TestNormalize:
    def test_year(self):
        assert "twenty twenty-six" in normalize_for_speech("It happened in 2026.")

    def test_currency(self):
        assert "fifty dollars" in normalize_for_speech("It costs $50.")

    def test_percent(self):
        assert "80 percent".replace("80", "eighty") in normalize_for_speech("Around 80% agree.")

    def test_url_not_spelled_raw(self):
        out = normalize_for_speech("Visit https://example.com/docs?page=1 today.")
        assert "https" not in out and "example dot com" in out

    def test_ampersand(self):
        assert " and " in normalize_for_speech("R&D")

    def test_slash_separated(self):
        assert "CI CD" in normalize_for_speech("CI/CD")


class TestPronunciation:
    def test_basic_replacement(self):
        d = PronunciationDictionary.parse("SailPoint IIQ = Sail Point eye eye cue")
        assert d.apply("We test SailPoint IIQ daily.") == "We test Sail Point eye eye cue daily."

    def test_case_sensitive_uppercase_terms(self):
        d = PronunciationDictionary.parse("IIQ = eye eye cue")
        assert d.apply("liquid stays") == "liquid stays"

    def test_word_boundary(self):
        d = PronunciationDictionary.parse("REST = rest")
        assert d.apply("RESTful") == "RESTful"

    def test_slide_override_wins(self):
        d = PronunciationDictionary.parse("OAuth = oh-auth")
        d.slide_overrides[3] = [PronunciationRule("OAuth", "open auth")]
        assert "open auth" in d.apply("OAuth", slide_number=3)
        assert "oh-auth" in d.apply("OAuth", slide_number=1)

    def test_comment_and_blank_lines_ignored(self):
        d = PronunciationDictionary.parse("# comment\n\nOAuth = oh-auth\n")
        assert len(d.rules) == 1


class TestSentences:
    def test_abbreviations_not_split(self):
        s = split_sentences("Dr. Smith arrived. He left.")
        assert len(s) == 2 and s[0] == "Dr. Smith arrived."

    def test_decimals_not_split(self):
        s = split_sentences("Pi is 3.14 roughly. Yes.")
        assert len(s) == 2 and "3.14" in s[0]

    def test_urls_survive(self):
        s = split_sentences("See example.com now. Done.")
        assert len(s) == 2


class TestChunking:
    def test_paragraph_gap(self):
        chunks = chunk_script(["First paragraph.", "Second paragraph."])
        assert chunks[0].pause_after_ms == 450 and chunks[-1].pause_after_ms == 0

    def test_long_paragraph_split_at_sentences(self):
        para = " ".join(f"Sentence {i} is here." for i in range(60))
        chunks = chunk_script([para], max_chars=200)
        assert len(chunks) > 3
        assert all(len(c.text) <= 220 for c in chunks)
        rebuilt = " ".join(c.text for c in chunks)
        assert "Sentence 59" in rebuilt

    def test_no_text_lost(self):
        chunks = chunk_script(["Alpha beta. Gamma delta.", "Epsilon."])
        joined = " ".join(c.text for c in chunks)
        for w in ("Alpha", "Gamma", "Epsilon"):
            assert w in joined


class TestPlaceholders:
    @pytest.mark.parametrize("text", ["Slide 1", "TBD", "todo", "Add narration here",
                                      "add your notes", "N/A", "...."])
    def test_placeholder(self, text):
        assert is_placeholder(text)

    @pytest.mark.parametrize("text", ["Welcome to the course.", "Slide 1 shows revenue growth."])
    def test_real_text(self, text):
        assert not is_placeholder(text)

    def test_missing(self):
        assert is_missing("") and is_missing("  \n ")


class TestPrepare:
    def test_flags(self):
        assert prepare_script("").missing
        assert prepare_script("TBD").placeholder

    def test_blank_line_becomes_pause(self):
        p = prepare_script("First idea.\n\nSecond idea.")
        assert len(p.chunks) == 2 and p.chunks[0].pause_after_ms > 0

    def test_dictionary_applied_before_normalization(self):
        d = PronunciationDictionary.parse("CI/CD = C I C D")
        p = prepare_script("We love CI/CD.", d)
        assert "C I C D" in p.normalized
