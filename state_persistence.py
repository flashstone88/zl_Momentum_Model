import pandas as pd
import numpy as np
from typing import Dict, Tuple, Optional

import pickle
from pathlib import Path
import json
import hashlib

import time
from datetime import datetime, date,timedelta, time as dt_time

from functools import partial
from pprint import pformat

import builtins
import math
from zipline.api import order, order_target_percent, get_order

class StatePersistence:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        
        self._last_save_hash = None

        self._save_output_changed_fields = set()
        self._last_save_output_time = None

        self._trade_date_record = None
        self._ind_drawdown_record = None
        self._ind_peak_records = None
        self._limit_down_record = None
        self._sportfolio = None
        self._all_trades = None

        self._last_hashes = {
            "trade_date_record": None,
            "ind_drawdown_record": None,
            "ind_peak_records": None,
            "limit_down_record": None,
            "sportfolio": None,
            "all_trades": None,
        }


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
    def trade_date_record(self):
        return self._trade_date_record

    @property
    def ind_drawdown_record(self):
        return self._ind_drawdown_record

    @property
    def ind_peak_records(self):
        return self._ind_peak_records

    @property
    def limit_down_record(self):
        return self._limit_down_record

    @property
    def sportfolio(self):
        return self._sportfolio

    @property
    def all_trades(self):
        return self._all_trades

    def save_state_to_file(self):

        base_path = Path(self.appcxt.config.file_path_base)
        file_path = base_path / self.appcxt.config.filename_for_final_state
        tmp_file = file_path.with_suffix(".tmp")

        # ==================================================
        # get latest state
        # ==================================================

        trade_date_record = self.appcxt.trade_day_scheduler.get_trade_date_record()

        # ind_drawdown_record, ind_peak_records = (self.context.pf.ind_drawdown_manager.get_ind_drawdown_r_peak_records())
        ind_drawdown_record ={}
        ind_peak_records = {}
        limit_down_record = {} #self.context.pf.limit_manager.get_limit_down_record()

        sportfolio = self.appcxt.sPortfolio.get_sportfolio()

        # ==================================================
        # per-field hash
        # ==================================================

        current_hashes = {

            "trade_date_record": self._safe_hash(trade_date_record),
            "ind_drawdown_record": self._safe_hash(ind_drawdown_record),
            "ind_peak_records": self._safe_hash(ind_peak_records),
            "limit_down_record": self._safe_hash(limit_down_record),
            "sportfolio": self._safe_hash(sportfolio),
            "all_trades": self._safe_hash(self.all_trades),
        }

        changed = False
        changed_fields = []

        for k in current_hashes:

            if current_hashes[k] == self._last_hashes[k]:
                continue

            changed = True
            changed_fields.append(k)

            if k == "trade_date_record":
                self._trade_date_record = trade_date_record

            elif k == "ind_drawdown_record":
                self._ind_drawdown_record = ind_drawdown_record

            elif k == "ind_peak_records":
                self._ind_peak_records = ind_peak_records

            elif k == "limit_down_record":
                self._limit_down_record = limit_down_record

            elif k == "sportfolio":
                self._sportfolio = sportfolio

            elif k == "all_trades":
                self._all_trades = self.all_trades

            self._last_hashes[k] = current_hashes[k]

        if not changed:
            # print("[save_state_to_file] state unchanged, skip save.")
            return

        self._save_output_changed_fields.update(changed_fields)

        state_bundle = {
            "trade_date_record": self._trade_date_record,
            "ind_drawdown_record": self._ind_drawdown_record,
            "ind_peak_records": self._ind_peak_records,
            "limit_down_record": self._limit_down_record,
            "sportfolio": self._sportfolio,
            "all_trades": self._all_trades,

        }

        # ==================================================
        # atomic write
        # ==================================================

        state_bytes = pickle.dumps(state_bundle)

        with open(tmp_file, "wb") as f:
            f.write(state_bytes)

        tmp_file.replace(file_path)

        self._last_save_hash = hashlib.md5(state_bytes).hexdigest()

        # ==================================================
        # output once per 10 minutes
        # ==================================================

        current_dt = self.context.blotter.current_dt

        if self._last_save_output_time is None or (
                current_dt - self._last_save_output_time >= timedelta(minutes=15)):
            changed_text = ",".join(sorted(self._save_output_changed_fields))
            print("[save_state_to_file] state saved. changed={}".format(changed_text))
            self._save_output_changed_fields.clear()
            self._last_save_output_time = current_dt

    def _safe_hash(self, obj):

        data = json.dumps(obj, default=str, sort_keys=True)

        md5_value = hashlib.md5(data.encode("utf-8")).hexdigest()

        return md5_value


    def load_state_from_file(self):

        base_path = Path(self.appcxt.config.file_path_base)
        file_path = base_path / self.appcxt.config.filename_for_final_state

        if not file_path.exists():
            print(f"[load state_from_file] state file not found: {file_path}")
            return {}

        if file_path.stat().st_size == 0:
            print(f"[load state_from_file] state file is empty: {file_path}")
            return {}

        try:

            with open(file_path, "rb") as f:
                state = pickle.load(f)

            if not isinstance(state, dict):
                raise TypeError(f"Invalid state file format: {file_path}")

            self._trade_date_record = state.get("trade_date_record")
            self._ind_drawdown_record = state.get("ind_drawdown_record")
            self._ind_peak_records = state.get("ind_peak_records")
            self._limit_down_record = state.get("limit_down_record")
            self._sportfolio = state.get("sportfolio")
            self._all_trades = state.get("all_trades")

            self._last_hashes["trade_date_record"] = self._safe_hash(self._trade_date_record)
            self._last_hashes["ind_drawdown_record"] = self._safe_hash(self._ind_drawdown_record)
            self._last_hashes["ind_peak_records"] = self._safe_hash(self._ind_peak_records)
            self._last_hashes["limit_down_record"] = self._safe_hash(self._limit_down_record)
            self._last_hashes["sportfolio"] = self._safe_hash(self._sportfolio)
            self._last_hashes["all_trades"] = self._safe_hash(self._all_trades)

            print(f"[load state_from_file] state loaded: {file_path}")

            return state

        except Exception as e:
            print(f"load_state failed: {e}")
            return None

