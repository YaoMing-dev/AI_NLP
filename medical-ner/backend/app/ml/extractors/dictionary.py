import re
from pathlib import Path
from typing import List, Dict

from .base import BaseExtractor, Entity

BACKEND_DIR = Path(__file__).resolve().parents[3]


class DictionaryExtractor(BaseExtractor):
    """Dictionary-based exact entity matching"""

    def _initialize(self):
        dict_dir = BACKEND_DIR / "data" / "dicts"
        self.dictionaries: Dict[str, List[str]] = {}

        dict_files = {
            "DISEASE": "diseases.txt",
            "DRUG": "drugs.txt",
            "SYMPTOM": "symptoms.txt",
            "TREATMENT": "treatments.txt",
            "BODY_PART": "body_parts.txt",
            "TEST": "tests.txt"
        }

        for entity_type, filename in dict_files.items():
            filepath = dict_dir / filename
            if filepath.exists():
                with open(filepath, 'r', encoding='utf-8') as f:
                    terms = [
                        line.strip().lower()
                        for line in f
                        if line.strip() and not line.startswith('#')
                    ]
                self.dictionaries[entity_type] = terms

        # Compile once (longest term first). Matching runs case-insensitively on the
        # original text so offsets stay valid even if lower() changes string length.
        self._compiled = {
            entity_type: [
                (term, re.compile(r'\b' + re.escape(term) + r'\b', re.IGNORECASE))
                for term in sorted(set(terms), key=len, reverse=True)
            ]
            for entity_type, terms in self.dictionaries.items()
        }

        if self.dictionaries:
            self._is_available = True
            total_terms = sum(len(t) for t in self.dictionaries.values())
            print(f"[Dictionary] Loaded {total_terms} terms across {len(self.dictionaries)} categories")

    def extract(self, text: str) -> List[Entity]:
        if not self._is_available:
            return []

        entities = []

        for entity_type, compiled in self._compiled.items():
            for term, pattern in compiled:  # Longest match first
                for match in pattern.finditer(text):
                    entity = Entity(
                        text=text[match.start():match.end()],
                        normalized_text=term,
                        entity_type=entity_type,
                        start=match.start(),
                        end=match.end(),
                        confidence=1.0,
                        source='dictionary'
                    )
                    entities.append(entity)

        return entities
