import os, time
from dataclasses import dataclass, field
from typing import Dict, List, Set

@dataclass
class FSNode:
    name: str
    owner: str
    is_dir: bool = False
    acl: Dict[str, Set[str]] = field(default_factory=dict)
    content: str = ""

class VirtualFS:
    def __init__(self, mirror_root: str = "/tmp/securelab_fs", persistence=None):
        self.mirror_root = mirror_root
        self.persistence = persistence
        os.makedirs(mirror_root, exist_ok=True)
        self.nodes: Dict[str, FSNode] = {}
        self.audit: List[Dict] = []
        self._bootstrap()

    def _bootstrap(self):
        self.mkdir("/", "admin")
        self.mkdir("/home", "admin")
        self.mkdir("/shared", "admin")
        self.mkdir("/admin", "admin")

    def mkdir(self, path: str, owner: str):
        self.nodes[path] = FSNode(name=os.path.basename(path),
                                  owner=owner, is_dir=True)
        os.makedirs(self._real_path(path), exist_ok=True)
        try:
            os.chmod(self._real_path(path), 0o750)
        except Exception:
            pass

    def create_file(self, path: str, owner: str, content: str = ""):
        parent = os.path.dirname(path)
        if parent not in self.nodes:
            raise FileNotFoundError(f"parent dir {parent} missing")
        self.nodes[path] = FSNode(name=os.path.basename(path),
                                  owner=owner, is_dir=False, content=content)
        real = self._real_path(path)
        with open(real, "w") as f:
            f.write(content)
        try:
            os.chmod(real, 0o600)
        except Exception:
            pass

    def set_acl(self, path: str, user: str, perms: Set[str]):
        self.nodes[path].acl[user] = perms

    def _real_path(self, path: str) -> str:
        return self.mirror_root + path

    def _check(self, user: str, path: str, action: str) -> bool:
        node = self.nodes.get(path)
        if not node:
            return False
        if node.owner == user:
            return True
        return action in node.acl.get(user, set())

    def open_file(self, user: str, path: str, mode: str):
        action = "r" if "r" in mode else "w"
        ok = self._check(user, path, action)
        self._audit(user, path, action, ok)
        if not ok:
            raise PermissionError(f"{user} cannot {action} {path}")
        return self.nodes[path]

    def _audit(self, user, path, action, ok):
        entry = {"ts": time.strftime("%H:%M:%S"), "user": user,
                 "path": path, "action": action,
                 "result": "OK" if ok else "DENIED"}
        self.audit.append(entry)
        if self.persistence:
            self.persistence.append_audit(entry)
        if len(self.audit) > 500:
            self.audit = self.audit[-500:]

    def recent_audit(self, n: int = 20) -> List[Dict]:
        return self.audit[-n:][::-1]
