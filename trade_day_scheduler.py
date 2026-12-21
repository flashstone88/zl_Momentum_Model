import pandas as pd

import time
from datetime import datetime, date,timedelta, time as dt_time


from pprint import pformat

import zipline


class TradeDayScheduler:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self._first_trade_date = None
        self._current_trade_date = None
        self._next_rebalance_date = None

        # self._init_schedule()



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

    @property
    def first_trade_date(self):
        return self._first_trade_date

    @property
    def current_trade_date(self):
        return self._current_trade_date

    @property
    def next_rebalance_date(self):
        return self._next_rebalance_date


    def init_schedule(self):

        # 根据当前的时间找到第一个交易日
        self._current_trade_date = self._get_current_trade_date()


        # start = self.appcxt.config.start_dt,
        # end = self.appcxt.config.end_dt,

        first_trade_date = pd.Timestamp(self.appcxt.config.start_dt)
        first_session = self.calendar.date_to_session(first_trade_date,direction="next")

        self._first_trade_date = first_session.date()

        print(f"\nfirst trade_date: {self._first_trade_date}, current trade_date: {self._current_trade_date},"
              f"per config start_date:{self.appcxt.config.start_date}")


        # =====================================
        # Restore persistence state
        # =====================================

        trade_date_record = self._load_persist_state()

        if trade_date_record:
            print(f"\ntrade_date_record:\n{pformat(trade_date_record, width=1)}")


            self._first_trade_date = trade_date_record.get(
                "first_trade_date",
                self._first_trade_date
            )

            self._next_rebalance_date = trade_date_record.get(
                "next_rebalance_date"
            )

        print("")
        print(f"current_trade_date={self._current_trade_date}")
        print(f"self._first_trade_date={self._first_trade_date}")
        print(f"self._next_rebalance_date={self._next_rebalance_date}")


    def _get_current_trade_date(self):

        today = pd.Timestamp(self.context.blotter.current_dt)
        today = today.tz_convert(self.calendar.tz)
        today = today.tz_localize(None).normalize()

        current_session = self.calendar.date_to_session(today, direction="next")
        current_trade_date = current_session.date()

        return current_trade_date

    # ==================================================
    # state loader
    # ==================================================

    def _load_persist_state(self):

        state_bundle = self.appcxt.state_persistence.load_state_from_file()

        trade_date_record = state_bundle.get("trade_date_record", {})

        if trade_date_record:

            if self._first_trade_date is None:
                self._first_trade_date = trade_date_record.get("first_trade_date")

            self._next_rebalance_date = trade_date_record.get("next_rebalance_date")

            print(f"trade_date_record loaded:\n{pformat(trade_date_record, width=1)}")
            print(f"\nself._first_trade_date: {self._first_trade_date}")
            print(f"self._next_rebalance_date: {self._next_rebalance_date}\n")

        return trade_date_record


    def _load_persist_state(self):

        state_bundle = self.appcxt.state_persistence.load_state_from_file()

        trade_date_record = state_bundle.get("trade_date_record", {})

        if trade_date_record:

            if self._first_trade_date is None:
                self._first_trade_date = trade_date_record.get("first_trade_date")

            self._next_rebalance_date = trade_date_record.get("next_rebalance_date")

            # print(f"\ntrade_date_record loaded:\n{trade_date_record}")
            print(f"trade_date_record loaded:\n{pformat(trade_date_record, width=1)}")
            print(f"\nself._first_trade_date: {self._first_trade_date}")
            print(f"self._next_rebalance_date: {self._next_rebalance_date}\n")

        return trade_date_record


    def check_rebalance_day(self):

        # 根据当前的时间找到第一个交易日
        self._current_trade_date = self._get_current_trade_date()

        if self._first_trade_date is None:
            self._first_trade_date = self._current_trade_date

        if self._next_rebalance_date is None:
            self._next_rebalance_date = self._first_trade_date

        # self._next_rebalance_date = pd.Timestamp(self._next_rebalance_date).date()

        while self._next_rebalance_date < self._current_trade_date:
            self._next_rebalance_date = self.get_next_rebalance_day_after(self._next_rebalance_date)

        is_rebalance_day = (self._current_trade_date == self._next_rebalance_date)

        if is_rebalance_day:
            self._next_rebalance_date = self.get_next_rebalance_day_after(self._next_rebalance_date)


        print(f"\ncurrent dt: {self.context.blotter.current_dt}")
        print(f"Is a rebalance_day?: {is_rebalance_day}")
        print(f"next_rebalance_date: {self._next_rebalance_date}, "
              f"first_trade_date: {self._first_trade_date}, "
              f"current_trade_date: {self._current_trade_date}\n")


        return is_rebalance_day


    # -----------------------------
    # 获取当前交易日后的下一个换仓日
    # -----------------------------

    def get_next_rebalance_day_after(self, trade_date):

        rebalance_interval_days = self.appcxt.config.rebalance_interval_days

        if rebalance_interval_days <= 0:
            raise ValueError("rebalance_interval_days must be positive")

        trade_session = self.calendar.date_to_session(
            pd.Timestamp(trade_date),
            direction="none"
        )

        next_session = self.calendar.session_offset(
            trade_session,
            rebalance_interval_days
        )

        next_rebalance_date = next_session.date()

        return next_rebalance_date


    def get_trade_dates(self):

        today = pd.Timestamp(self.context.blotter.current_dt)
        today = today.tz_convert(self.calendar.tz)
        today = today.tz_localize(None).normalize()

        current_session = self.calendar.date_to_session(
            today,
            direction="next"
        )

        previous_session = self.calendar.session_offset(current_session, -1)
        next_session = self.calendar.session_offset(current_session, 1)

        previous_trade_date = previous_session.date()
        current_trade_date = current_session.date()
        next_trade_date = next_session.date()

        return previous_trade_date, current_trade_date, next_trade_date



    def get_trade_date_record(self):

        is_balance_day = (
            self._current_trade_date == self._next_rebalance_date
            if self._current_trade_date is not None and self._next_rebalance_date is not None
            else False
        )

        trade_date_record = {
            "first_trade_date": self._first_trade_date,
            "current_trade_date": self._current_trade_date,
            "is_balance_day": is_balance_day,
            "next_rebalance_date": self._next_rebalance_date,
        }

        return trade_date_record

