import json
import os
from pathlib import Path

from config import Config
from mom_strategy import MomentumStrategy
from strategy_backtester import StrategyBacktester
from trade_day_scheduler import TradeDayScheduler

from sTrade import sTrade
from sPositions import sPositions
from sPortfolio import sPortfolio
from observable import Observable
from event_type import EventType

from trading_engine import TradingEngine
from excute_candi_targets import ExcuteCandiTargets

from state_persistence import StatePersistence
from helper import Helper


class AppContext:

    def __init__(self):

        self.config = Config()

        self.observable = None
        self.event_type = EventType

        self.mom_strategy = None
        self.strategy_backtester = None

        self.sPositions = None
        self.sPortfolio = None
        self.sTrade =None

        self.trading_engine = None
        self.excute_candi_targets = None

        self.state_persistence = None
        self.helper = None


        self._bootstrap()

        self.observable.add_observer(self.sPortfolio.on_price_updated)
        self.observable.add_observer(self.sTrade.on_trade_executed)
        self.observable.add_observer(self.sPortfolio.on_trade_executed)


    def _bootstrap(self):

        self.strategy_backtester = StrategyBacktester(self)
        self.mom_strategy = MomentumStrategy(self)
        self.state_persistence = StatePersistence(self)

        self.trade_day_scheduler = TradeDayScheduler(self)


        self.observable = Observable(self)
        self.sPositions = sPositions(self)
        self.sPortfolio = sPortfolio(self)
        self.sTrade = sTrade(self)

        self.trading_engine = TradingEngine(self)
        self.excute_candi_targets = ExcuteCandiTargets(self)

        self.helper = Helper(self)


    def run_backtest(self):

        self.strategy_backtester.backtest_run()





