from typing import Dict, Tuple, List

class MemoryManager:
    def __init__(self, total_frames: int = 512,
                 page_size_mb: int = 4, quota_mb: int = 256):
        self.page_size = page_size_mb
        self.total_frames = total_frames
        self.quota_pages = quota_mb // page_size_mb
        self.free_frames: List[int] = list(range(total_frames))
        self.page_tables: Dict[int, Dict[int, int]] = {}
        self.history: List[Dict] = []

    def allocate(self, pid: int, pages: int) -> Tuple[bool, str]:
        used = len(self.page_tables.get(pid, {}))
        if used + pages > self.quota_pages:
            msg = (f"RAM quota exceeded (requested {pages} pages, "
                   f"using {used}, quota {self.quota_pages} pages)")
            self.history.append({"pid": pid, "op": "alloc", "pages": pages,
                                 "ok": False, "msg": msg})
            return False, msg

        if len(self.free_frames) < pages:
            msg = "Physical RAM full"
            self.history.append({"pid": pid, "op": "alloc", "pages": pages,
                                 "ok": False, "msg": msg})
            return False, msg

        table = self.page_tables.setdefault(pid, {})
        for p in range(used, used + pages):
            table[p] = self.free_frames.pop(0)
        msg = f"Allocated {pages} pages ({pages * self.page_size} MB)"
        self.history.append({"pid": pid, "op": "alloc", "pages": pages,
                             "ok": True, "msg": msg})
        return True, msg

    def free(self, pid: int):
        table = self.page_tables.pop(pid, {})
        for frame in table.values():
            self.free_frames.append(frame)

    def usage_report(self) -> Dict[int, int]:
        return {pid: len(t) * self.page_size
                for pid, t in self.page_tables.items()}

    def total_used_mb(self) -> int:
        return sum(self.usage_report().values())

    def total_mb(self) -> int:
        return self.total_frames * self.page_size
