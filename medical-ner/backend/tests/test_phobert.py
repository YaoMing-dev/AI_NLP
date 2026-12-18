"""PhoBERT trainer / extractor tests on a tiny randomly-initialised PhoBERT built
locally (no download: vinai/phobert-base is gated on the Hub)."""
import pytest

transformers = pytest.importorskip("transformers")
from transformers import PhobertTokenizer, RobertaConfig, RobertaForTokenClassification  # noqa: E402

from app.ml.trainer import PhoBERTNERTrainer  # noqa: E402
from app.ml.extractors import phobert as phobert_mod  # noqa: E402

SENTENCES = [
    "Bệnh nhân bị viêm phổi và sốt cao , phổi tổn thương",
    "Dùng paracetamol hạ sốt",
]


def _build_tiny_phobert(path):
    chars = sorted({c for s in SENTENCES for c in s.replace(" ", "")})
    vocab = [c for c in chars] + [c + "@@" for c in chars]
    (path / "vocab.txt").write_text("\n".join(f"{t} 1" for t in vocab) + "\n", encoding="utf-8")
    (path / "bpe.codes").write_text("#version: 0.2\n", encoding="utf-8")
    tok = PhobertTokenizer(vocab_file=str(path / "vocab.txt"), merges_file=str(path / "bpe.codes"))
    labels = PhoBERTNERTrainer.LABELS
    config = RobertaConfig(
        vocab_size=len(tok), hidden_size=16, num_hidden_layers=8, num_attention_heads=2,
        intermediate_size=32, max_position_embeddings=300, pad_token_id=tok.pad_token_id,
        bos_token_id=tok.bos_token_id, eos_token_id=tok.eos_token_id,
        num_labels=len(labels), id2label=dict(enumerate(labels)),
        label2id={label: i for i, label in enumerate(labels)},
    )
    RobertaForTokenClassification(config).save_pretrained(path)
    tok.save_pretrained(path)
    return path


@pytest.fixture(scope="module")
def tiny_model_dir(tmp_path_factory):
    return _build_tiny_phobert(tmp_path_factory.mktemp("tiny_phobert"))


@pytest.fixture(scope="module")
def trainer(tiny_model_dir):
    return PhoBERTNERTrainer(model_name=str(tiny_model_dir))


def _align(trainer, tokens, tags):
    out = trainer.tokenize_and_align_labels({"tokens": [tokens], "tags": [tags]})
    return out["input_ids"][0], out["labels"][0]


def test_only_first_subword_is_labelled(trainer):
    tokens = ["viêm phổi", "sốt"]
    tags = ["B-DISEASE", "B-SYMPTOM"]
    input_ids, labels = _align(trainer, tokens, tags)
    real = [lbl for lbl in labels if lbl != -100]
    assert real == [trainer.label2id["B-DISEASE"], trainer.label2id["B-SYMPTOM"]]
    assert labels[0] == -100  # <s>


def test_truncated_sentence_keeps_sep_unlabelled(trainer):
    # ~300 subwords > max_length=256: forces truncation
    tokens = ["phổi"] * 80
    tags = ["B-BODY_PART"] * 80
    input_ids, labels = _align(trainer, tokens, tags)
    assert len(input_ids) == 256
    sep_pos = max(i for i, t in enumerate(input_ids) if t == trainer.tokenizer.sep_token_id)
    assert labels[sep_pos] == -100
    assert labels[0] == -100
    # every labelled position is a word start, and no word is labelled twice
    assert all(lbl in (-100, trainer.label2id["B-BODY_PART"]) for lbl in labels)


def test_extractor_loads_tiny_model_and_runs(tiny_model_dir, monkeypatch):
    monkeypatch.setattr(phobert_mod, "MODEL_PATH", tiny_model_dir)
    ext = phobert_mod.PhoBERTExtractor()
    assert ext.is_available()
    text = SENTENCES[0]
    for e in ext.extract(text):
        assert text[e.start:e.end] == e.text


def test_repeated_words_get_their_own_offsets(monkeypatch):
    ext = phobert_mod.PhoBERTExtractor.__new__(phobert_mod.PhoBERTExtractor)
    ext.name, ext._is_available = "PhoBERTExtractor", True
    # Slow tokenizers give no offsets: the extractor must locate words itself.
    ext._pipeline = lambda text: [
        {"word": "phổi", "entity_group": "BODY_PART", "score": 0.9, "start": None, "end": None},
        {"word": "phổi", "entity_group": "BODY_PART", "score": 0.8, "start": None, "end": None},
    ]
    text = "viêm phổi nặng, phổi phải tổn thương"
    starts = [e.start for e in ext.extract(text)]
    assert starts == [text.index("phổi"), text.rindex("phổi")]
