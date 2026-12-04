from pathlib import Path, PurePosixPath


class LocalFilesystemArtifactStorage:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        logical = PurePosixPath(key)
        if not key or logical.is_absolute() or ".." in logical.parts or "\\" in key:
            raise ValueError("Artifact key must be a relative POSIX path")
        target = self.root.joinpath(*logical.parts).resolve()
        if not target.is_relative_to(self.root):
            raise ValueError("Artifact key escapes the configured root")
        return target

    def put(self, key: str, content: bytes) -> None:
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)
