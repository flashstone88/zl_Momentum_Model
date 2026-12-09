import json
import os
from pathlib import Path

from config import Config
from mom_strategy import MomentumStrategy
from mom_backtester import MomentumBacktester


class AppContext:

    def __init__(self):

        self.config = Config()

        self.mom_stragegy = None
        self.mom_backtester = None

        self._bootstrap()



    def _bootstrap(self):

        self.mom_stragegy = MomentumStrategy(self)
        self.mom_backtester = MomentumBacktester(self)


    def mom_run(self):

        self.mom_backtester.mom_backtest_run()





