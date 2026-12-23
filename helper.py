import pandas as pd
import numpy as np
from typing import Dict, Tuple, Optional

import pickle
from pathlib import Path

import time
from datetime import datetime, date,timedelta, time as dt_time

from functools import partial
from pprint import pformat

import builtins
import math
from zipline.api import order, order_target_percent, get_order


class Helper:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt



    @property
    def appcxt(self):
        return self._appcxt


    def get_current_price(self, sid):

        if self.appcxt.data is None or sid is None:
            return None, None

        try:
            price = self.appcxt.data.current(sid, "price")
            close = self.appcxt.data.current(sid, "close")

        except (KeyError, ValueError, LookupError) as e:
            print(f"Cannot get current price: sid={sid}, error={e}")
            return None, None

        if pd.notna(price) and price > 0:
            return None, price

        if pd.notna(close) and close > 0:
            return None, close

        print(f"Invalid current price: sid={sid}, price={price}, close={close}")

        return None, None



    def standardize_sid(self,sid):

        if not isinstance(sid, str):
            sid = sid.symbol

        sid = sid.strip().upper()

        if '.' in sid:
            code = sid.split('.')[0]
        else:
            code = sid

        if sid.endswith('.SS') or sid.endswith('.SZ'):
            return sid

        elif sid.endswith('.XSHG') or sid.endswith('.SH'):
            return code + '.SS'

        elif sid.endswith('.XSHE'):
            return code + '.SZ'

        elif code.startswith('6'):
            return code + '.SS'

        elif code.startswith(('0', '3')):
            return code + '.SZ'

        elif sid.endswith('.BJ'):
            return sid

        elif sid.endswith('.NQ'):
            return sid

        else:
            print(f"Unrecognized SID format: {sid}，保留原样")
            return sid


    def ex_standardize_sid(self,sid):

        sid = self.standardize_sid(sid)

        if sid.endswith('.SS'):
            return sid.replace('.SS', '.XSHG')
        elif sid.endswith('.SZ'):
            return sid.replace('.SZ', '.XSHE')
        else:
            return sid