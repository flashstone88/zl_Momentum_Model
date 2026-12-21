import json
import os
import pandas as pd

from datetime import datetime, date,timedelta, time as dt_time

from pathlib import Path

class Config:

    def __init__(self):

        self.strategy_name = "zlstockdatamanager"

        self.stock_data_path = Path(r"D:\strategygo\marketdata\stocksdata")
        self.etf_data_path = Path(r"D:\strategygo\marketdata\etfdata")

        self.stock_meta_path = self.stock_data_path / "meta"

        # 股票基础信息存放
        self.stock_basic_csv = self.stock_meta_path / "stock_basic.csv"

        # 历史每天股票存放目录
        self.bak_basic_path = self.stock_data_path / "bak_basic"

        self.config_path = Path(r"D:\strategygo\shared_infra\future_shared_infra\tq\config.json")

        self.file_path_base = str(Path(__file__).resolve().parent)
        self.filename_for_final_state = f"{self.strategy_name}.pkl"

        self.initial_capital = 1000000

        self.momentum_window = 6
        self.minimum_momentum = 40
        self.candidate_size = 50
        self.portfolio_size = 10
        self.vola_window = self.momentum_window -1

        self.emafast = 3
        self.emaslow = 6

        self.enable_commission = True
        self.commission_ratio = 0.001
        self.tax_ratio = 0.001
        self.transfer_ratio = 0.001

        self.enable_slippage = True
        self.slippage_volume_limit = 0.25
        self.slippage_impact = 0.1

        self.start_date= date(2026, 9,1)
        # self.start_dt = date(2026, 9,1)
        # self.end_dt   = date(2026, 9,14)

        self.start_dt = pd.Timestamp(2026, 1, 1)
        self.end_dt = pd.Timestamp(2026, 1, 31)

        self.order_timeout = 600

        self.rebalance_interval_days = 5

        self.bundle = 'stockdl'

        self.ts_token = None


        self._load_runtime_config()

        self.custom_initial_built_list = {}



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