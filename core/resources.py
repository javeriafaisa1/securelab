from dataclasses import dataclass, field
from typing import List, Dict

RESOURCE_NAMES = ["Printer", "Scanner", "PC", "InternetSlot"]

@dataclass
class ResourcePool:
    total: List[int] = field(default_factory=lambda: [2, 2, 30, 100])
    available: List[int] = field(default_factory=list)

    def __post_init__(self):
        if not self.available:
            self.available = self.total[:]

    def snapshot(self) -> Dict[str, Dict[str, int]]:
        return {
            name: {"total": self.total[i], "available": self.available[i]}
            for i, name in enumerate(RESOURCE_NAMES)
        }

    def usage_percent(self) -> Dict[str, float]:
        return {
            name: round(100 * (self.total[i] - self.available[i]) / self.total[i], 1)
            for i, name in enumerate(RESOURCE_NAMES)
        }
