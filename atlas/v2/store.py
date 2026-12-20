"""Saving Version 2 jobs and the source registry. Owner: Nikhil.

Two backends with the same three methods: the Databricks Volume (through atlas.storage) and memory (for tests, so no
test ever touches Databricks). Jobs live at v2/jobs/<job_id>.json.
"""
from __future__ import annotations

import threading
from typing import Any, Optional, Protocol

from atlas.models import utc_now_iso
from atlas.v2.models import JOB_ID, Job

JOBS_DIR = "v2/jobs"


class Backend(Protocol):
    def read(self, path: str) -> Optional[Any]: ...
    def write(self, path: str, obj: Any) -> None: ...
    def names(self, folder: str) -> list[str]: ...


class MemoryBackend:
    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._lock = threading.Lock()

    def read(self, path: str) -> Optional[Any]:
        import copy
        with self._lock:
            return copy.deepcopy(self._data.get(path))

    def write(self, path: str, obj: Any) -> None:
        import json
        with self._lock:
            self._data[path] = json.loads(json.dumps(obj))  # what is saved is plain JSON, like the Volume

    def names(self, folder: str) -> list[str]:
        with self._lock:
            return sorted(p.rsplit("/", 1)[-1] for p in self._data if p.rsplit("/", 1)[0] == folder.rstrip("/"))


class VolumeBackend:
    """The Databricks Volume. Imports atlas.storage only when used, so tests never need a token."""

    def read(self, path: str) -> Optional[Any]:
        from atlas import storage
        return storage.read_json_or_none(path)

    def write(self, path: str, obj: Any) -> None:
        from atlas import storage
        storage.write_json(path, obj)

    def names(self, folder: str) -> list[str]:
        from databricks.sdk.errors import NotFound
        from atlas import storage
        try:
            return sorted(n for n in storage.list_dir(folder) if not n.endswith("/"))
        except NotFound:
            return []


class JobStore:
    def __init__(self, backend: Optional[Backend] = None) -> None:
        self.backend: Backend = backend or MemoryBackend()

    @staticmethod
    def _path(job_id: str) -> str:
        if not JOB_ID.match(job_id or ""):
            raise KeyError(f"not a job id: {job_id!r}")
        return f"{JOBS_DIR}/{job_id}.json"

    def save(self, job: Job) -> Job:
        job.updated_at = utc_now_iso()
        self.backend.write(self._path(job.job_id), job.model_dump(mode="json"))
        return job

    def load(self, job_id: str) -> Job:
        data = self.backend.read(self._path(job_id))
        if data is None:
            raise KeyError(f"no job {job_id}")
        return Job.model_validate(data)

    def list_all(self) -> list[Job]:
        from concurrent.futures import ThreadPoolExecutor
        names = [n for n in self.backend.names(JOBS_DIR) if n.endswith(".json")]
        if not names:
            return []
        with ThreadPoolExecutor(max_workers=min(8, len(names))) as pool:  # the Volume answers slowly: ask in parallel
            rows = list(pool.map(lambda n: self.backend.read(f"{JOBS_DIR}/{n}"), names))
        jobs = [Job.model_validate(d) for d in rows if d is not None]
        return sorted(jobs, key=lambda j: j.created_at, reverse=True)
