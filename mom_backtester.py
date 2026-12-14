import zipline
import pandas as pd
import numpy as np

import matplotlib.pyplot as plt
import pyfolio as pf

from zipline.api import (
    order_target_percent,
    symbol,
    set_commission,
    set_slippage,
    schedule_function,
    date_rules,
    time_rules
)

from zipline.finance.commission import PerDollar
from zipline.finance.slippage import VolumeShareSlippage, FixedSlippage


class MomentumBacktester:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self.perf = None

        self.daily_stock_members = {}


    @property
    def appcxt(self):
        return self._appcxt


    def mom_backtest_run(self):


        self.perf = zipline.run_algorithm(
            start =self.appcxt.config.start_dt,
            end = self.appcxt.config.end_dt,
            initialize = self.initialize,
            analyze= self.analyze,
            capital_base = self.appcxt.config.initial_capital,
            data_frequency = 'daily',
            bundle = self.appcxt.config.bundle
        )

        # Save portfolio value.
        data = self.perf['portfolio_value'].copy()
        data.index = data.index.date
        data.to_csv('systematic_momentum.csv')

        # PyFolio analysis.

        print("Performance columns:", self.perf.columns.tolist())
        print("Positions type:", type(self.perf["positions"].iloc[-1]))
        print("Positions sample:")
        print(self.perf["positions"].iloc[-1])

        returns, positions, transactions = pf.utils.extract_rets_pos_txn_from_zipline(self.perf)
        pf.create_returns_tear_sheet(returns, benchmark_rets=None)

        plt.show()

        return self.perf


    def initialize(self, context):

        # Set commission and slippage.
        if self.appcxt.config.enable_commission:
            comm_model = PerDollar(cost=self.appcxt.config.commission_pct)
        else:
            comm_model = PerDollar(cost=0.0)
        set_commission(comm_model)

        if self.appcxt.config.enable_slippage:
            slippage_model = VolumeShareSlippage(
                volume_limit=self.appcxt.config.slippage_volume_limit,
                price_impact=self.appcxt.config.slippage_impact
            )
        else:
            slippage_model = FixedSlippage(spread=0.0)

        set_slippage(slippage_model)

        # Used only for progress output.
        self.last_month_ptf_value = self.appcxt.config.initial_capital

        # Fetch and store daily stock membership.
        stock_basic_df = pd.read_csv(
            self.appcxt.config.stock_basic_csv,
            usecols=["ts_code", "list_date"],
            dtype={"ts_code": str, "list_date": str}
        )

        stock_list_date = {
            row.ts_code: row.list_date
            for row in stock_basic_df.itertuples()
        }



        for parquet_file in sorted(self.appcxt.config.bak_basic_path.glob("*.parquet")):

            trade_date = parquet_file.stem
            stock_mem_df = pd.read_parquet(parquet_file, columns=["ts_code"])

            members = []

            for ts_code in stock_mem_df["ts_code"].tolist():

                if ts_code not in stock_list_date:
                    members.append(ts_code)

                elif stock_list_date[ts_code] <= trade_date:
                    members.append(ts_code)

            self.daily_stock_members[trade_date] = members


        # Schedule rebalance monthly.
        schedule_function(
            func=self.rebalance,
            date_rule=date_rules.month_start(),
            time_rule=time_rules.market_open()
        )


               
    def rebalance(self,context, data):
    
        # 实现的是一个典型的动量选股 + 反向波动率配置权重 + 定期调仓策略。

        # Write some progress output during the backtest.
        self.output_progress(context)

        # Get today's date.
        # today = zipline.api.get_datetime()

        today = zipline.api.get_datetime().strftime("%Y%m%d")
        
        # Get the latest daily stock members before today.
        prior_dates = [
            trade_date
            for trade_date in self.daily_stock_members
            if trade_date < today
        ]

        latest_date = max(prior_dates)
        list_of_tickers = self.daily_stock_members[latest_date]

        todays_universe = [symbol(ticker) for ticker in list_of_tickers]
        

        # Get historical data.
        hist = data.history(todays_universe, "close", self.appcxt.config.momentum_window, "1d")

        print("\n========== History Data Diagnostics ==========")

        print(f"History shape: {hist.shape}")
        print(f"Total NaN values: {hist.isna().sum().sum()}")
        print(f"Stocks with NaN: {hist.isna().any().sum()}")
        print(f"Stocks without NaN: {hist.notna().all().sum()}")
        print(f"Non-positive prices: (hist <= 0).sum(): {(hist <= 0).sum().sum()}")
        print(f"Infinite values: {np.isinf(hist).sum().sum()}")

        print("\nNaN count distribution:")
        print(hist.isna().sum(axis=0).value_counts().sort_index())

        sample_security = hist.isna().sum().idxmin()

        print(f"\nSample security: {sample_security}")
        print("First 10 prices:")
        print(hist[sample_security].head(10))
        print("Last 10 prices:")
        print(hist[sample_security].tail(10))

        # Make momentum ranking table.
        ranking_table = hist.apply(self.appcxt.mom_strategy.momentum_score).sort_values(ascending=False)

        print("\n========== Momentum Diagnostics ==========")
        print(f"Universe size: {len(todays_universe)}")
        print(f"History shape: {hist.shape}")
        print(f"Valid momentum scores: {ranking_table.notna().sum()}")
        print(f"Momentum scores above threshold: {(ranking_table > self.appcxt.config.minimum_momentum).sum()}")
        print(f"Maximum momentum score: {ranking_table.max()}")
        print("Top 10 momentum scores:")
        print(ranking_table.head(10))


        """
        Sell Logic

        Sell if stock is no longer part of candidate universe.
        Sell if stock has too low momentum value.
        """
        kept_positions = list(context.portfolio.positions.keys())

        for security in context.portfolio.positions:
            if security not in todays_universe:
                order_target_percent(security, 0.0)
                kept_positions.remove(security)

            elif ranking_table[security] < self.appcxt.config.minimum_momentum:
                order_target_percent(security, 0.0)
                kept_positions.remove(security)

        """
        Stock Selection Logic

        Fill from top of ranking list until reaching
        the desired total number of portfolio holdings.
        """
        replacement_stocks = self.appcxt.config.portfolio_size - len(kept_positions)

        buy_list = ranking_table.loc[~ranking_table.index.isin(kept_positions)][:replacement_stocks]

        new_portfolio = pd.concat((buy_list,ranking_table.loc[ranking_table.index.isin(kept_positions)]))

        """
        Calculate inverse volatility for stocks
        and make target position weights.
        """
        
        vola_table = hist[new_portfolio.index].apply(self.appcxt.mom_strategy.volatility)

        print("\n========== Volatility Diagnostics ==========")
        print(vola_table.describe())
        print(f"Valid volatility: {vola_table.notna().sum()}")
        print(f"Invalid volatility: {vola_table.isna().sum()}")
        
        inv_vola_table = 1 / vola_table
        sum_inv_vola = np.sum(inv_vola_table)
        vola_target_weights = inv_vola_table / sum_inv_vola

        for security, rank in new_portfolio.items():
            weight = vola_target_weights[security]

            if security in kept_positions:
                order_target_percent(security, weight)
            else:
                if ranking_table[security] > self.appcxt.config.minimum_momentum:
                    order_target_percent(security, weight)

    def output_progress(self,context):
        """
        Output some performance numbers during backtest run.
        """
        today = zipline.api.get_datetime().date()
        perf_pct = (context.portfolio.portfolio_value / self.last_month_ptf_value) - 1
        print("{} - Last Month Portfolio Value Result: {:.2%}".format(today, perf_pct))

        self.last_month_ptf_value = context.portfolio.portfolio_value

    def analyze(self,context, perf):

        perf['max'] = perf.portfolio_value.cummax()
        perf['dd'] = (perf.portfolio_value / perf['max']) - 1
        maxdd = perf['dd'].min()

        ann_ret = (
            np.power(
                (perf.portfolio_value.iloc[-1] / perf.portfolio_value.iloc[0]),
                (252 / len(perf))
            ) - 1
        )

        print("Annualized Return: {:.2%} Max Drawdown: {:.2%}".format(ann_ret, maxdd))