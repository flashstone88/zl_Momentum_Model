import pandas as pd
import numpy as np
import copy

from pprint import pprint

from zipline.api import order, order_target_percent, get_order, get_open_orders, cancel_order


class AccountRiskCheck(object):


    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self.account_risk_tagets = {}


    @property
    def appcxt(self):
        return self._appcxt

    @property
    def context(self):
        return self.appcxt.strategy_backtester.context

    @property
    def data(self):
        return self.appcxt.strategy_backtester.data