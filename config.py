import json
import os
from pathlib import Path

class Config:

    def __init__(self):

        self.strategy_name = "zlstockdatamanager"
        self.stock_data_path = Path(r"D:\strategygo\marketdata\stocksdata")
        self.etf_data_path = Path(r"D:\strategygo\marketdata\etfdata")


        self.initial_capital = 10000000

        self.momentum_window = 125
        self.minimum_momentum = 40
        self.portfolio_size = 30
        self.vola_window = 20

        self.enable_commission = True
        self.commission_pct = 0.001

        self.enable_slippage = True
        self.slippage_volume_limit = 0.25
        self.slippage_impact = 0.1

        self.start_date = '2003-01-01'
        self.end_date = '2017-12-31'

        self.index_members_path = self.data_path / 'sp500.csv'
        self.bundle = 'quandl'

        self.ts_token = None


        self._load_runtime_config()



    # ---------------------------------
    # runtime config loader
    # ---------------------------------
    def _load_runtime_config(self):

        runtime_config = {}

        try:
            if self.config_path.exists():
                with open(self.config_path, "r", encoding="utf-8") as f:
                    runtime_config = json.load(f)
            else:
                print (f"⚠️ config.json not found at {self.config_path}, fallback env")

        except Exception as e:
            print (f"⚠️ config.json 读取失败: {e}, fallback env")


        # =========================
        # Tushare token 配置（严格读取）
        # =========================
        if "tushare" in runtime_config:
            self.ts_token = runtime_config["tushare"]["token"]

        else:
            self.ts_token = os.environ.get("tushare")


        # =========================
        # 强校验
        # =========================
        if not self.ts_token :
            raise Exception("❌ ts token 未配置")

        print(f"ts token was set")