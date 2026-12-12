"""Single cancellable offline file-analysis job; no Tk or transport dependency."""
import queue
import threading
from .catalog_intelligence import ReviewCancelled


class OfflineJob:
    def __init__(self, function):
        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(function,), daemon=True)
        self.thread.start()

    def _run(self, function):
        try:
            result = function(self.stop_event.is_set, self._progress)
            if self.stop_event.is_set():
                raise ReviewCancelled('Offline review cancelled')
            self.events.put(('result', result))
        except ReviewCancelled:
            self.events.put(('cancelled', None))
        except Exception as exc:
            self.events.put(('error', exc))

    def _progress(self, message):
        self.events.put(('progress', message))

    def cancel(self):
        self.stop_event.set()
