import time
from datetime import timedelta,datetime,date

from typing import List, Dict, Callable, Optional, Any, Tuple


# """观察者模式基类（支持泛型事件）"""
class Observable:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self._observers = []


    @property
    def appcxt(self):
        return self._appcxt

    @property
    def context(self):
        return self.appcxt.strategy_backtester.context

    @property
    def data(self):
        return self.appcxt.strategy_backtester.data

    @property
    def calendar(self):
        return self.appcxt.strategy_backtester.calendar


    def add_observer(self, observer: Callable[..., None]):
        """添加观察者"""

        if observer not in self._observers:
            self._observers.append(observer)
            print("[{}] Observer added: {}".format(time.strftime("%Y-%m-%d %H:%M:%S"), observer))

    def remove_observer(self, observer: Callable[..., None]):
        """移除观察者"""

        if observer in self._observers:
            self._observers.remove(observer)
            print("[{}] Observer removed: {}".format(time.strftime("%Y-%m-%d %H:%M:%S"), observer))

    def notify_observers(self, event_type, data_dict):
        # """统一事件通知接口"""

        print('')
        formatted_data = dict(
            (k, "{0:.4f}".format(v) if isinstance(v, (float, int)) else v)
            for k, v in data_dict.items()
        )

        # 获取所有键并确定最大键长度用于对齐
        all_keys = sorted(data_dict.keys())
        max_key_len = max(len(k) for k in all_keys) if all_keys else 0

        # 优化后的日志输出
        print(f"Notifying observers:")
        print(f"event_type: {event_type}")
        print(f"notify event with data:")

        for i, k in enumerate(all_keys):
            print(
                f" '{k}'{' ' * (max_key_len - len(k))}: {formatted_data[k]}{',' if i != len(all_keys) - 1 else ''}")

        for observer in self._observers:
            observer(event_type, data_dict)


