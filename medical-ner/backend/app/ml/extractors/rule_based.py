import re
from typing import List, Dict, Pattern

from .base import BaseExtractor, Entity

# "bệnh" followed by these words is not a disease mention:
# bệnh nhân/nhi (patient), bệnh viện (hospital), bệnh án (medical record),
# bệnh sử (history), bệnh phòng (ward).
_NOT_DISEASE_AFTER_BENH = r'(?!(?:nhân|nhi|viện|án|sử|phòng)\b)'


class RuleBasedExtractor(BaseExtractor):
    """Regex pattern-based Vietnamese medical entity extraction"""

    def _initialize(self):
        self.patterns: Dict[str, List[str]] = {
            'DISEASE': [
                r'\bviêm\s+\w+',
                r'\bbệnh\s+' + _NOT_DISEASE_AFTER_BENH + r'\w+(?:\s+\w+)?',
                r'\b\w+\s+mãn tính',
                r'\b\w+\s+cấp tính',
                r'\bung thư\s+\w+',
                r'\b\w+\s+ác tính',
            ],
            'SYMPTOM': [
                r'\bsốt(?:\s+(?:cao|nhẹ))?\b',
                r'\bđau\s+\w+',
                r'\bbuồn nôn',
                r'\bchóng mặt',
                r'\bmệt mỏi',
                r'\bho(?:\s+(?:khan|có đờm))?\b',
            ],
            'TREATMENT': [
                r'\bphẫu thuật(?:\s+\w+)?',
                r'\bhóa\s+trị(?:\s+liệu)?\b',
                r'\bxạ\s+trị(?:\s+liệu)?\b',
                r'\bvật lý\s+trị liệu',
                r'\bđiều trị\s+\w+',
            ],
            'DRUG': [
                r'\bthuốc\s+\w+',
                r'\b\w+cillin\b',
                r'\bvitamin\s+[A-Za-z]\d?',
            ]
        }
        self._compiled: Dict[str, List[Pattern]] = {
            entity_type: [re.compile(p, re.IGNORECASE) for p in patterns]
            for entity_type, patterns in self.patterns.items()
        }

        self._is_available = True
        total = sum(len(p) for p in self.patterns.values())
        print(f"[Rule-Based] Loaded {total} patterns")

    def extract(self, text: str) -> List[Entity]:
        if not self._is_available:
            return []

        entities = []
        for entity_type, patterns in self._compiled.items():
            for pattern in patterns:
                for match in pattern.finditer(text):
                    raw = match.group()
                    matched = raw.strip()
                    if not matched:
                        continue
                    # Keep offsets consistent with the stripped text.
                    start = match.start() + (len(raw) - len(raw.lstrip()))
                    end = start + len(matched)
                    entities.append(Entity(
                        text=matched,
                        normalized_text=self.normalize_text(matched),
                        entity_type=entity_type,
                        start=start,
                        end=end,
                        confidence=0.7,
                        source='rule_based'
                    ))

        return entities
