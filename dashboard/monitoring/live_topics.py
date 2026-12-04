"""What the dashboard's live connection can announce: which topic moved when which file changed.

The kernel reports the change (inotify), so nothing here asks on a timer. A topic carries no data: the page that
cares reads its own endpoint again, which stays the one place that decides what may be shown.
"""
from __future__ import annotations

import ctypes
import os
import struct
import threading
from pathlib import Path

_MODIFY, _MOVED_FROM, _MOVED_TO, _CREATE, _DELETE, _OVERFLOW = 0x2, 0x40, 0x80, 0x100, 0x200, 0x4000
_HEADER = struct.Struct('iIII')


def dashboard_topics() -> dict[str, list[Path]]:
    """Topic -> the files (or whole folders) whose change it stands for."""
    import adw_prompts
    from adw_debugger.settings import FileAndEnvSettings
    from monitoring import agent_bridge_poll, worker_activity
    from voice import note_repository

    package = Path(os.environ.get('ADW_AGENT_BLOCKS_PACKAGE', '~/agent_blocks/lancedb_memory')).expanduser()
    snapshot = Path(os.environ.get('WORKER_ACTIVITY_SNAPSHOT') or worker_activity.DEFAULT_SNAPSHOT).expanduser()
    supervisor = Path(os.environ.get('MACHINE_SUPERVISOR_ROOT') or '~/.local/share/machine_supervisor').expanduser()
    return {
        'poll': [agent_bridge_poll.STATE_PATH],
        'worker': [snapshot, worker_activity.DEFAULT_ESCALATION_STATE],
        'activity': [package.parent / 'adws' / 'adw_data' / 'post_office' / 'events.jsonl'],
        'notes': [Path(note_repository.build_note_repository().directory)],
        'prompts': [Path(adw_prompts.PROMPTS_FILE)],
        'adws': [Path(FileAndEnvSettings().load().db_path + '-wal')],     # a write lands here; a read changes nothing
        'supervisor': [supervisor, supervisor / 'incidents', supervisor / 'mail_outbox',
                       *(path for path in (supervisor / 'handoffs').rglob('*') if path.is_dir())],
    }


class FileTopics:
    """One watcher for every connected page. A topic whose folder does not exist is simply not offered."""

    def __init__(self, topics: dict[str, list[Path]]) -> None:
        self._moved = threading.Condition()
        self._libc = ctypes.CDLL(None, use_errno=True)
        self._fd = self._libc.inotify_init1(os.O_CLOEXEC)
        if self._fd < 0:
            raise OSError(ctypes.get_errno(), 'inotify is not available')
        self._watched: dict[tuple[int, str | None], set[str]] = {}
        self.counts: dict[str, int] = {}
        for topic, paths in topics.items():
            if all([self._watch(topic, path) for path in paths]):
                self.counts[topic] = 0
        threading.Thread(target=self._listen, name='live-topics', daemon=True).start()

    def _watch(self, topic: str, path: Path) -> bool:
        folder, name = (path, None) if path.is_dir() else (path.parent, path.name)
        mask = _MODIFY | _MOVED_FROM | _MOVED_TO | _CREATE | _DELETE
        number = self._libc.inotify_add_watch(self._fd, os.fsencode(folder), mask)
        if number >= 0:
            self._watched.setdefault((number, name), set()).add(topic)
        return number >= 0

    def wait(self, seen: dict[str, int], seconds: float) -> dict[str, int]:
        """The counts now: at once if they moved past `seen`, otherwise after `seconds` at most."""
        with self._moved:
            self._moved.wait_for(lambda: self.counts != seen, seconds)
            return dict(self.counts)

    def _listen(self) -> None:
        while True:
            data, at, touched = os.read(self._fd, 65536), 0, set()
            while at < len(data):
                number, mask, _, length = _HEADER.unpack_from(data, at)
                name = data[at + _HEADER.size:at + _HEADER.size + length].rstrip(b'\0').decode(errors='replace')
                touched |= self._watched.get((number, name), set()) | self._watched.get((number, None), set())
                if mask & _OVERFLOW:
                    touched |= set(self.counts)
                at += _HEADER.size + length
            with self._moved:
                for topic in touched & set(self.counts):
                    self.counts[topic] += 1
                self._moved.notify_all()
