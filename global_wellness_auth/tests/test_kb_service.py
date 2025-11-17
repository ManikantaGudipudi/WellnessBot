"""Tests for Health Knowledge Base service."""
import pytest
from pathlib import Path
from conversation.kb_service import HealthKB


@pytest.fixture
def kb_path():
    """Path to health knowledge base JSON file."""
    return Path(__file__).parent.parent / "conversation" / "health_kb.json"


@pytest.fixture
def kb(kb_path):
    """Create HealthKB instance for testing."""
    return HealthKB(kb_path)


def test_kb_initialization(kb):
    """Test that KB initializes correctly."""
    assert kb is not None
    assert kb._data is not None
    assert len(kb._data) > 0


def test_get_entry_headache(kb):
    """Test getting headache entry."""
    entry = kb.get_entry("headache")
    assert entry is not None
    assert entry.get("category") == "symptom"
    assert "self_care" in entry
    assert "red_flags" in entry
    assert "disclaimer" in entry


def test_get_entry_fever(kb):
    """Test getting fever entry."""
    entry = kb.get_entry("fever")
    assert entry is not None
    assert entry.get("category") == "symptom"
    assert len(entry.get("self_care", [])) > 0


def test_get_entry_not_found(kb):
    """Test getting non-existent entry."""
    entry = kb.get_entry("nonexistent_symptom")
    assert entry is None


def test_get_advice_english(kb):
    """Test getting advice in English."""
    advice = kb.get_advice("headache", "en")
    assert advice is not None
    assert advice.get("category") == "symptom"
    assert isinstance(advice.get("self_care"), list)
    assert len(advice.get("self_care", [])) > 0
    assert isinstance(advice.get("red_flags"), list)
    assert len(advice.get("disclaimer", "")) > 0


def test_get_advice_hindi(kb):
    """Test getting advice in Hindi."""
    advice = kb.get_advice("headache", "hi")
    assert advice is not None
    assert advice.get("category") == "symptom"
    assert isinstance(advice.get("self_care"), list)
    assert len(advice.get("self_care", [])) > 0
    # Check that Hindi disclaimer is present
    assert len(advice.get("disclaimer", "")) > 0
    # Check that Hindi text is present (contains Devanagari characters)
    disclaimer = advice.get("disclaimer", "")
    # Hindi contains Devanagari script characters
    has_hindi = any('\u0900' <= char <= '\u097F' for char in disclaimer)
    assert has_hindi, "Disclaimer should contain Hindi text"


def test_get_advice_not_found(kb):
    """Test getting advice for non-existent symptom."""
    advice = kb.get_advice("nonexistent_symptom", "en")
    assert advice is None


def test_list_all_keys(kb):
    """Test listing all keys in KB."""
    keys = kb.list_all_keys()
    assert isinstance(keys, list)
    assert len(keys) > 0
    assert "headache" in keys
    assert "fever" in keys
    assert "cold" in keys


def test_search(kb):
    """Test searching for entries."""
    results = kb.search("head")
    assert isinstance(results, list)
    assert "headache" in results
    
    results = kb.search("muscle")
    assert isinstance(results, list)
    assert "muscle_pain" in results or any("muscle" in key for key in results)


def test_get_advice_case_insensitive(kb):
    """Test that get_advice is case insensitive."""
    advice1 = kb.get_advice("HEADACHE", "en")
    advice2 = kb.get_advice("headache", "en")
    advice3 = kb.get_advice("Headache", "en")
    
    assert advice1 is not None
    assert advice2 is not None
    assert advice3 is not None
    assert advice1 == advice2 == advice3


def test_get_advice_whitespace_handling(kb):
    """Test that get_advice handles whitespace correctly."""
    advice1 = kb.get_advice("headache", "en")
    advice2 = kb.get_advice("  headache  ", "en")
    
    assert advice1 is not None
    assert advice2 is not None
    assert advice1 == advice2


def test_kb_structure(kb):
    """Test that KB entries have expected structure."""
    entry = kb.get_entry("headache")
    assert "category" in entry
    assert "common_causes" in entry
    assert "self_care" in entry
    assert "red_flags" in entry
    assert "disclaimer" in entry
    assert "hi" in entry  # Hindi translations


def test_hindi_translations_exist(kb):
    """Test that Hindi translations exist for entries."""
    entry = kb.get_entry("headache")
    assert "hi" in entry
    hi_data = entry["hi"]
    assert "self_care" in hi_data
    assert "disclaimer" in hi_data
    assert len(hi_data.get("self_care", [])) > 0
    assert len(hi_data.get("disclaimer", "")) > 0

