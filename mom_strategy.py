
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

        self._daily_stock_members = self.build_daily_stock_members()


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

        trade_date = self._get_latest_trade_date()
        stock_list = self._get_stock_list(trade_date)

        print(f"\nstock_list built @ {zipline.api.get_datetime()}:")
        print(f"Total stocks: {len(stock_list)} @ {trade_date}")
        print(f"Random 5: {random.sample(stock_list, 5)}")

        previous_trade_date, current_trade_date, next_trade_date = (
            self.appcxt.trade_day_scheduler.get_trade_dates()
        )

        print(f"\nprevious_trade_date: {previous_trade_date}, current_trade_date: {current_trade_date},"
              f"next trade_date: {next_trade_date}")

        hist = self.data.history(
            stock_list,
            "close",
            self.appcxt.config.momentum_window *2,
            "1d"
        )

        hist = hist.loc[hist.index.date < current_trade_date]
        hist = hist.tail(self.appcxt.config.momentum_window)


        print(f"\nhist shape: {hist.shape}")
        print(f"\nhist preview:\n{hist.iloc[:5, :10]}")
        print(f"\nhist tail preview:\n{hist.iloc[-5:, -10:]}")

        momentum_top, momentum_hist = self._get_momentum_top(hist)

        print(f"\nmomentum_top total: {len(momentum_top)}")
        print(f"\nmomentum_top:\n{momentum_top.head(6)}\n...\n{momentum_top.tail(6)}")

        # print("\nmomentum_top K-line data:")
        # for sid in momentum_top.index:
        #     print(f"\n{sid}")
        #     print(hist[sid].to_string())

        final_candidates = self._filter_moving_average(momentum_top, hist)

        print(f"\nfinal_candidates total: {len(final_candidates)}")
        print(f"\nfinal_candidates:\n{final_candidates}")

        self._ranking_table = final_candidates
        self._hist = momentum_hist

        return self._ranking_table, self._hist


    def _get_latest_trade_date(self):

        previous_trade_date, current_trade_date, next_trade_date = self.appcxt.trade_day_scheduler.get_trade_dates()

        return current_trade_date

    def _get_stock_list(self, trade_date):

        trade_date = trade_date.strftime("%Y%m%d")

        list_of_tickers = self.daily_stock_members[trade_date]

        symboled_stock_list = [symbol(ticker) for ticker in list_of_tickers]

        return symboled_stock_list



    def _get_momentum_top(self, hist):

        ranking_table = hist.apply(self.momentum_score).sort_values(ascending=False)

        ranking_table = ranking_table[
            ranking_table >= self.appcxt.config.minimum_momentum
            ]

        momentum_top = ranking_table.head(self.appcxt.config.candidate_size)

        momentum_hist = hist[momentum_top.index]

        return momentum_top, momentum_hist




    def _filter_moving_average(self, momentum_top,hist):

        emafast = hist.ewm(span=self.appcxt.config.emafast, adjust=False).mean().iloc[-1]
        emaslow = hist.ewm(span=self.appcxt.config.emaslow, adjust=False).mean().iloc[-1]

        final_candidates = momentum_top[emafast > emaslow]
        final_candidates = final_candidates.head(self.appcxt.config.portfolio_size)

        return final_candidates




    def build_daily_stock_members(self):

        excluded_stock_codes = ["300114.SZ"]

        # 从股票基础数据表内读取全市场的股票（代码+上市日期）
        stock_basic_df = pd.read_csv(
            self.appcxt.config.stock_basic_csv,
            usecols=["ts_code", "list_date", "delist_date"],
            dtype={"ts_code": str, "list_date": str, "delist_date": str}
        )

        # 建立股票代码-上市日期映射表
        stock_list_date = {
            row.ts_code: row.list_date
            for row in stock_basic_df.itertuples()
        }

        # 建立股票代码-退市日期映射表
        stock_delist_date = {
            row.ts_code: row.delist_date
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
            for tscode in stock_mem_df["ts_code"].tolist():

                if tscode in excluded_stock_codes:
                    continue

                list_date = stock_list_date.get(tscode)
                delist_date = stock_delist_date.get(tscode)

                if pd.notna(list_date) and list_date and list_date > trade_date:
                    continue

                if pd.notna(delist_date) and delist_date and delist_date <= trade_date:
                    continue

                members.append(tscode)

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
