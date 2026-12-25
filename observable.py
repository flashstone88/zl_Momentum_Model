import time
from datetime import timedelta,datetime,date

from typing import List, Dict, Callable, Optional, Any, Tuple


# """观察者模式基类（支持泛型事件）"""
class Observable:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self._observers = {}


    @property
    def appcxt(self):
        return self._appcxt


    def add_observer(self, event_type, observer: Callable[..., None]):
        """Add observer for a specific event."""

        if event_type not in self._observers:
            self._observers[event_type] = []

        if observer not in self._observers[event_type]:
            self._observers[event_type].append(observer)
            print("[{}] Observer added: {} -> {}".format(
                time.strftime("%Y-%m-%d %H:%M:%S"),
                event_type,
                observer
            ))


    def remove_observer(self, event_type, observer: Callable[..., None]):
        """Remove observer for a specific event."""

        if event_type in self._observers and observer in self._observers[event_type]:
            self._observers[event_type].remove(observer)

            print("[{}] Observer removed: {} -> {}".format(
                time.strftime("%Y-%m-%d %H:%M:%S"),
                event_type,
                observer
            ))

            if not self._observers[event_type]:
                del self._observers[event_type]



    def notify_observers(self, event_type, data_dict):
        """Notify observers registered for the specified event."""

        print('')

        formatted_data = dict(
            (k, "{0:.4f}".format(v) if isinstance(v, (float, int)) else v)
            for k, v in data_dict.items()
        )

        all_keys = sorted(data_dict.keys())
        max_key_len = max(len(k) for k in all_keys) if all_keys else 0

        print("Notifying observers:")
        print(f"event_type: {event_type}")
        print("notify event with data:")

        for i, k in enumerate(all_keys):
            print(
                f" '{k}'{' ' * (max_key_len - len(k))}: "
                f"{formatted_data[k]}{',' if i != len(all_keys) - 1 else ''}"
            )

        for observer in self._observers.get(event_type, []):
            observer(event_type, data_dict)


