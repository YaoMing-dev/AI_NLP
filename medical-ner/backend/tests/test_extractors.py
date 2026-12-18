"""Offline unit tests for the rule-based and dictionary extractors and the ensemble."""
import pytest

from app.ml.extractors.dictionary import DictionaryExtractor
from app.ml.extractors.rule_based import RuleBasedExtractor
from app.ml.ensemble import MedicalNERPipeline


def spans(entities, entity_type=None):
    return {(e.entity_type, e.text, e.start, e.end) for e in entities
            if entity_type is None or e.entity_type == entity_type}


@pytest.fixture(scope="module")
def rules():
    return RuleBasedExtractor()


@pytest.fixture(scope="module")
def dictionary():
    return DictionaryExtractor()


@pytest.mark.parametrize("text", [
    "Bệnh nhân nam 45 tuổi nhập viện.",
    "Sau phẫu thuật, bệnh nhân được theo dõi.",
    "Bệnh viện Bạch Mai tiếp nhận bệnh nhi.",
    "Bác sĩ ghi bệnh án và bệnh sử đầy đủ.",
])
def test_patient_and_hospital_are_not_diseases(rules, text):
    assert not spans(rules.extract(text), "DISEASE")


def test_real_disease_after_benh_still_matches(rules):
    found = {e.text.lower() for e in rules.extract("Ông mắc bệnh tiểu đường lâu năm.") if e.entity_type == "DISEASE"}
    assert "bệnh tiểu đường" in found


@pytest.mark.parametrize("text", [
    "Bệnh nhân sốt và ho nhiều ngày.",
    "Bệnh nhân bị sốt cao, ho khan.",
    "Phẫu thuật xong thì hóa trị liệu.",
])
def test_rule_offsets_match_text(rules, text):
    for e in rules.extract(text):
        assert text[e.start:e.end] == e.text, e
        assert e.text == e.text.strip()


def test_multiword_therapy_is_captured_whole(rules):
    text = "Bệnh nhân được hóa trị liệu và xạ trị liệu."
    treatments = {e.text for e in rules.extract(text) if e.entity_type == "TREATMENT"}
    assert {"hóa trị liệu", "xạ trị liệu"} <= treatments


def test_dictionary_loaded_independent_of_cwd(dictionary, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert DictionaryExtractor().is_available()


def test_dictionary_is_case_insensitive_with_exact_offsets(dictionary):
    text = "Kết quả CHỤP X-QUANG bình thường, dùng Paracetamol."
    found = spans(dictionary.extract(text))
    for _, surface, start, end in found:
        assert text[start:end] == surface
    assert any(t == "TEST" and s.lower() == "chụp x-quang" for t, s, _, _ in found)
    assert any(t == "DRUG" and s == "Paracetamol" for t, s, _, _ in found)


def test_ensemble_drops_patient_false_positive():
    pipeline = MedicalNERPipeline(use_phobert=False)
    entities = pipeline.extract("Bệnh nhân nam 45 tuổi bị viêm phổi, sốt cao và ho có đờm.")
    texts = {(e.entity_type, e.text) for e in entities}
    assert ("DISEASE", "viêm phổi") in texts
    assert not any(t == "DISEASE" and s.lower().startswith("bệnh nhân") for t, s in texts)
