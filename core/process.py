from dataclasses import dataclass, field
from enum import Enum
from typing import List

class ProcessState(Enum):
    NEW        = "NEW"
    READY      = "READY"
    RUNNING    = "RUNNING"
    WAITING    = "WAITING"
    TERMINATED = "TERMINATED"

@dataclass
class Process:
    pid: int
    name: str
    burst_time: int
    remaining: int = 0
    level: int = 0
    quantum_left: int = 0
    cpu_time: int = 0
    waiting_time: int = 0
    turnaround_time: int = 0
    arrival_time: int = 0
    state: ProcessState = ProcessState.NEW
    yielded: bool = False
    memory_pages: int = 0
    max_need: List[int] = field(default_factory=list)
    allocation: List[int] = field(default_factory=list)
    need: List[int] = field(default_factory=list)

    def __post_init__(self):
        if self.remaining == 0:
            self.remaining = self.burst_time
        if not self.allocation:
            self.allocation = [0] * len(self.max_need)
        if not self.need:
            self.need = self.max_need[:]

    def __repr__(self):
        return f"<P{self.pid}:{self.name} state={self.state.value} rem={self.remaining}>"
