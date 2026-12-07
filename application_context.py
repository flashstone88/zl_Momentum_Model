import json
import os
from pathlib import Path

from mom_strategy import MomentumStrategy
from mom_backtester import MomentumBacktester


class ApplicationContext:

    def __init__(self,config):

        self.config = config

        self.mom_stragegy = None
        self.mom_backtester = None



    def appli_bootstrap(self):

        self.mom_stragegy = MomentumStrategy(self)
        self.mom_backtester = MomentumBacktester(self)

        self.mom_backtester.mom_backtest_run()





