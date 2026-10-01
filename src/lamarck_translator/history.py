from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

from .translation_pairs import TranslationPair


# Nothing is dropped automatically: translations accumulate until they are
# closed by hand. One costs roughly 1.1 MB of widgets, measured at ten sentence
# pairs, so a hundred of them add about 110 MB. Still nothing reaches the disk;
# closing the window forgets all of them.

# How many translations may be in flight at once. Each one is a separate codex
# process, which is the real cost, and five is enough to keep reading while the
# next few arrive.
MAX_IN_FLIGHT = 5

SELECTION = "selection"
SCREENSHOT = "screenshot"

RUNNING = "running"
DONE = "done"
FAILED = "failed"


@dataclass(slots=True)
class TranslationJob:
    """One translation, from the moment its hotkey fires until it is evicted."""

    job_id: int
    mode: str
    prompt: str
    label: str
    source_text: str | None = None
    image_path: Path | None = None
    status: str = RUNNING
    response: str = ""
    error: str = ""
    pairs: list[TranslationPair] = field(default_factory=list)
    started_at: float = field(default_factory=time.time)
    # False while a finished translation has not been looked at yet, which is
    # what puts the unread dot on its tab.
    seen: bool = True

    @property
    def is_running(self) -> bool:
        return self.status == RUNNING

    @property
    def is_screenshot(self) -> bool:
        return self.mode == SCREENSHOT

    @property
    def can_retry(self) -> bool:
        # A screenshot is deleted as soon as its translation returns, so there
        # is nothing left to send a second time.
        return not self.is_screenshot and not self.is_running

    def started_label(self) -> str:
        """Clock time is how a reader recalls which translation was which."""
        return time.strftime("%H:%M", time.localtime(self.started_at))

    def preview(self, width: int = 22) -> str:
        """Short label for the tab: enough to tell one translation from another."""
        if self.is_screenshot:
            return "Screenshot"
        text = " ".join((self.source_text or "").split())
        if not text:
            return "Selection"
        return text if len(text) <= width else text[: width - 1].rstrip() + "…"


class History:
    """Every translation still open, newest last, with one of them active."""

    def __init__(self) -> None:
        self._jobs: list[TranslationJob] = []
        self._active_id: int | None = None
        self._next_id = 1

    def __len__(self) -> int:
        return len(self._jobs)

    @property
    def jobs(self) -> list[TranslationJob]:
        return list(self._jobs)

    def add(
        self,
        mode: str,
        prompt: str,
        label: str,
        source_text: str | None = None,
        image_path: Path | None = None,
    ) -> TranslationJob:
        """Append a job. Nothing is pushed out; only close() removes one."""
        job = TranslationJob(
            job_id=self._next_id,
            mode=mode,
            prompt=prompt,
            label=label,
            source_text=source_text,
            image_path=image_path,
        )
        self._next_id += 1
        self._jobs.append(job)
        return job

    def close(self, job_id: int) -> TranslationJob | None:
        """Forget one translation, returning it, or None if it was not held.

        When the active one goes, the tab to its right takes over, or the one
        to its left when it was last. Closing a job that is still running is
        allowed: complete() later ignores an id the history no longer holds.
        """
        for index, job in enumerate(self._jobs):
            if job.job_id != job_id:
                continue
            self._jobs.pop(index)
            if self._active_id == job_id:
                self._active_id = None
                if self._jobs:
                    neighbour = self._jobs[min(index, len(self._jobs) - 1)]
                    self._active_id = neighbour.job_id
                    neighbour.seen = True
            return job
        return None

    @property
    def running(self) -> list[TranslationJob]:
        return [job for job in self._jobs if job.is_running]

    def get(self, job_id: int | None) -> TranslationJob | None:
        if job_id is None:
            return None
        for job in self._jobs:
            if job.job_id == job_id:
                return job
        return None

    @property
    def active(self) -> TranslationJob | None:
        return self.get(self._active_id)

    def activate(self, job_id: int) -> TranslationJob | None:
        job = self.get(job_id)
        if job is not None:
            self._active_id = job_id
            job.seen = True
        return job

    def complete(self, job_id: int, response: str) -> TranslationJob | None:
        job = self.get(job_id)
        if job is None:
            return None
        job.status = DONE
        job.response = response
        job.seen = job.job_id == self._active_id
        return job

    def fail(self, job_id: int, error: str) -> TranslationJob | None:
        job = self.get(job_id)
        if job is None:
            return None
        job.status = FAILED
        job.error = error
        job.seen = job.job_id == self._active_id
        return job
