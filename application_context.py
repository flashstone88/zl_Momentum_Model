import json
import os
from pathlib import Path

from stock_data_fetcher import StockDataFetcher
from etf_data_fetcher import EtfDataFetcher



class ApplicationContext:

    def __init__(self,config):

        self.config = config

        self.momentum_backtester = None




    def appli_bootstrap(self):


        self.momentum_backtester = MomentumBacktester(self)
        self.momentum_backtester.run()





