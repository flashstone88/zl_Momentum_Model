import zipline
import pandas as pd
import numpy as np


import matplotlib.pyplot as plt
import pyfolio as pf

from zipline.utils.calendar_utils import get_calendar
from zipline.finance.commission import PerDollar
from zipline.finance.slippage import VolumeShareSlippage, FixedSlippage


from zipline.api import set_commission,set_slippage,schedule_function, date_rules,time_rules



class StrategyBacktester:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self.perf = None


    @property
    def appcxt(self):
        return self._appcxt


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

        # Schedule rebalance monthly.
        schedule_function(
            func=self.rebalance,
            date_rule=date_rules.month_start(),
            time_rule=time_rules.market_open()
        )


        # schedule_function(
        #     func=self.after_trading_end,
        #     date_rule = date_rules.every_day()
        # )


    def before_trading_start(self,context, data):
        pass

    def handle_data(self,context, data):
        self.appcxt.trading_engine.execute_orders()

    def after_trading_end(self, context, data):
        pass




    def backtest_run(self):

        self.perf = zipline.run_algorithm(
            start=self.appcxt.config.start_dt,
            end=self.appcxt.config.end_dt,

            initialize=self.initialize,
            before_trading_start=self.before_trading_start,
            handle_data=self.handle_data,
            analyze=self.analyze,

            capital_base=self.appcxt.config.initial_capital,
            data_frequency="daily",

            bundle=self.appcxt.config.bundle,
            # bundle_timestamp=None,
            trading_calendar=get_calendar("XSHG"),

            # metrics_set="default",
            # benchmark_returns=None,
            # default_extension=True,
            # extensions=(),
            # strict_extensions=True,
            # environ=os.environ,
            # custom_loader=None,
            # blotter="default"
        )


        # Save portfolio value.
        perf_output = self.perf['portfolio_value'].copy()
        perf_output.index = perf_output.index.date
        perf_output.to_csv('systematic_momentum.csv')

        # PyFolio analysis.

        print(f"\nlast positons:")
        # pprint(self.perf["positions"].iloc[-1], sort_dicts=False, width=120)

        positions_df = pd.DataFrame(self.perf["positions"].iloc[-1])
        print(positions_df.to_string(index=False))


        returns, positions, transactions = pf.utils.extract_rets_pos_txn_from_zipline(self.perf)
        pf.create_returns_tear_sheet(returns, benchmark_rets=None)

        fig = plt.gcf()
        fig.savefig("pyfolio_report.png", dpi=150, bbox_inches="tight")
        # plt.show()


        return self.perf


               
    def rebalance(self,context, data):

        self.output_progress(context)

        self.appcxt.mom_strategy.build_candidate(context,data)

        self.appcxt.trading_engine.generate_trading_targets(context,data)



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

        print("\nAnnualized Return: {:.2%} Max Drawdown: {:.2%}".format(ann_ret, maxdd))


    def output_progress(self,context):

        today = zipline.api.get_datetime().date()
        perf_pct = (context.portfolio.portfolio_value / self.last_month_ptf_value) - 1
        print("{} - Last Month Portfolio Value Result: {:.2%}".format(today, perf_pct))

        self.last_month_ptf_value = context.portfolio.portfolio_value

'''
    def build_daily_stock_members(self):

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

    def build_candidate(self,daily_stock_members):

        today = zipline.api.get_datetime().strftime("%Y%m%d")

        # Get the latest daily stock members before today.
        prior_dates = [
            trade_date
            for trade_date in self.daily_stock_members
            if trade_date < today
        ]

        latest_date = max(prior_dates)
        list_of_tickers = daily_stock_members[latest_date]

        candidate_list = [symbol(ticker) for ticker in list_of_tickers]

        return candidate_list
        
        
        
        # """
        # Stock Selection Logic
        # 
        # Fill from top of ranking list until reaching
        # the desired total number of portfolio holdings.
        # """
        # replacement_stocks = self.appcxt.config.portfolio_size - len(kept_positions)
        # print(f"\nreplacement_stocks:\n{replacement_stocks}")
        # 
        # buy_list = ranking_table.loc[~ranking_table.index.isin(kept_positions)][:replacement_stocks]
        # print(f"\nbuy_list:\n{buy_list}")
        # 
        # new_portfolio = pd.concat((buy_list,ranking_table.loc[ranking_table.index.isin(kept_positions)]))
        # print(f"\nnew_portfolio:\n{new_portfolio}")
        # 
        # """
        # Calculate inverse volatility for stocks
        # and make target position weights.
        # """
        # 
        # vola_table = hist[new_portfolio.index].apply(self.appcxt.mom_strategy.volatility)
        # 
        # print(f"\nvola_table:\n{vola_table}")
        # 
        # 
        # inv_vola_table = 1 / vola_table
        # sum_inv_vola = np.sum(inv_vola_table)
        # vola_target_weights = inv_vola_table / sum_inv_vola
        # 
        # print(f"\ninv_vola_table:\n{inv_vola_table}")
        # print(f"sum_inv_vola:\n{sum_inv_vola}")
        # print(f"vola_target_weights:\n{vola_target_weights}")
        # 
        # for security, rank in new_portfolio.items():
        #     weight = vola_target_weights[security]
        # 
        #     if security in kept_positions:
        #         order_target_percent(security, weight)
        #     else:
        #         if ranking_table[security] > self.appcxt.config.minimum_momentum:
        #             order_target_percent(security, weight)

'''



