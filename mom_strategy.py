
import os
import pandas as pd
import numpy as np
from scipy import stats

import random
from pprint import pprint

import zipline
from zipline.api import symbol

class MomentumStrategy:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self._ranking_table = None
        self._hist = None

        self._candidate_list = []

        self._daily_stock_members = self._build_daily_stock_members()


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
    def daily_stock_members(self):
        return self._daily_stock_members

    @property
    def ranking_table(self):
        return self._ranking_table

    @property
    def hist(self):
        return self._hist



    def build_candidate(self):

        today = zipline.api.get_datetime().strftime("%Y%m%d")
        daily_stock_members = self._daily_stock_members

        # Get the latest daily stock members before today.
        prior_dates = [
            trade_date
            for trade_date in self.daily_stock_members
            if trade_date < today
        ]

        latest_date = max(prior_dates)
        list_of_tickers = daily_stock_members[latest_date]

        stock_list = [symbol(ticker) for ticker in list_of_tickers]


        print(f"\nstock_list built @ {zipline.api.get_datetime()}:")
        print(f"Total: {len(stock_list)}")
        print(f"Random 5: {random.sample(stock_list, 5)}")

        # Get historical data.
        hist = self.data.history(stock_list, "close", self.appcxt.config.momentum_window, "1d")

        print(f"\nhist shape: {hist.shape}")
        print(f"\nhist preview:\n{hist.iloc[:5, :10]}")
        print(f"\nhist tail preview:\n{hist.iloc[-5:, -10:]}")

        # print(hist.to_string(index=False))

        # Make momentum ranking table.
        ranking_table = hist.apply(self.momentum_score).sort_values(ascending=False)

        ranking_table = ranking_table[
            ranking_table >= self.appcxt.config.minimum_momentum
            ].head(self.appcxt.config.candidate_size)

        print(f"\nranking_table total: {len(ranking_table)}")
        print(f"\nranking_table top 10:\n{ranking_table.head(10)}")
        print(f"\nranking_table bottom 10:\n{ranking_table.tail(10)}")

        # print(ranking_table.to_string(index=False))

        self._ranking_table = ranking_table
        self._hist = hist

        return self._ranking_table,self._hist





    def _build_daily_stock_members(self):

        # 从股票基础数据表内读取全市场的股票（代码+上市日期）
        stock_basic_df = pd.read_csv(
            self.appcxt.config.stock_basic_csv,
            usecols=["ts_code", "list_date"],
            dtype={"ts_code": str, "list_date": str}
        )

        # 建立股票代码-上市日期映射表
        stock_list_date = {
            row.ts_code: row.list_date
            for row in stock_basic_df.itertuples()
        }

        daily_stock_members = {}

        # 从每日的股票列表里面按日期读取数据
        for parquet_file in sorted(self.appcxt.config.bak_basic_path.glob("*.parquet")):

            # 从文件名称前缀提取日期
            trade_date = parquet_file.stem

            # 从该文件里读取"ts_code"列
            stock_mem_df = pd.read_parquet(parquet_file, columns=["ts_code"])

            members = []


            # 按照 股票代码ts_code 遍历
            for ts_code in stock_mem_df["ts_code"].tolist():

                list_date = stock_list_date.get(ts_code)

                if pd.isna(list_date) or not list_date or list_date <= trade_date:
                    members.append(ts_code)

            daily_stock_members[trade_date] = members

        return daily_stock_members



    def momentum_score(self, ts):

        x = np.arange(len(ts))
        log_ts = np.log(ts)

        slope, intercept, r_value, p_value, std_err = stats.linregress(x, log_ts)

        annualized_slope = (np.exp(slope) ** 252 - 1) * 100
        score = annualized_slope * (r_value ** 2)

        return score

    def volatility(self, ts):
        return ts.pct_change(fill_method=None).rolling(self.appcxt.config.vola_window).std().iloc[-1]
