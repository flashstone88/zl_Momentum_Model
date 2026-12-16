import json
import os
from pathlib import Path

from config import Config
from mom_strategy import MomentumStrategy
from strategy_backtester import StrategyBacktester
from trade_day_scheduler import TradeDayScheduler
from trading_engine import TradingEngine



class AppContext:

    def __init__(self):

        self.config = Config()

        self.mom_strategy = None
        self.strategy_backtester = None
        self.trading_engine = None

        self._bootstrap()



    def _bootstrap(self):

        self.mom_strategy = MomentumStrategy(self)
        self.strategy_backtester = StrategyBacktester(self)
        self.trade_day_scheduler = TradeDayScheduler(self)
        self.trading_engine = TradingEngine(self)


    def run_backtest(self):

        self.strategy_backtester.backtest_run()





