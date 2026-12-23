import pandas as pd
import numpy as np

from pprint import pprint

import matplotlib.pyplot as plt
import pyfolio as pf

import zipline
from zipline.utils.calendar_utils import get_calendar
from zipline.finance.commission import PerDollar
from zipline.finance.slippage import VolumeShareSlippage, FixedSlippage

from zipline.api import set_commission,set_slippage,schedule_function, date_rules,time_rules

from config import Config
from app_context import AppContext


class StrategyBacktester:

    def __init__(self):

        self.config = Config()

        self._appcxt = None   # Appcontext,

        self._calendar = get_calendar("XSHG")

        self.data = None
        self.perf = None



    @property
    def appcxt(self):
        return self._appcxt


    @property
    def calendar(self):
        return self._calendar


    def initialize(self, context):

        # 初始化self._appcxt,传入config ,context,data,calendar

        self._appcxt = AppContext(
            config=self.config,
            context=context,
            calendar = self._calendar,
            data = None
        )

        # self._schedule_initialized = False

        # Set commission and slippage.
        if self.appcxt.config.enable_commission:
            comm_model = PerDollar(cost=self.appcxt.config.commission_ratio)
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


        slippage_model.data_frequency = "daily"

        set_slippage(slippage_model)



        # Schedule rebalance monthly.
        '''
        schedule_function(
            func=self.rebalance,
            date_rule=date_rules.month_start(),
            time_rule=time_rules.market_open()
        )
        '''

    def before_trading_start(self,context, data):

        self.data = data
        self.appcxt.data = data

        # if not self._schedule_initialized:
        #     self.appcxt.trade_day_scheduler.init_schedule()
        #     self._schedule_initialized = True

        '''
        is_balance_day = self.appcxt.trade_day_scheduler.check_rebalance_day()
        print(f"is_balance_day: {is_balance_day}")

        if is_balance_day:
            self.appcxt.mom_strategy.build_candidate()
            self.appcxt.excute_candi_targets.generate_trading_targets()
        '''

        self.appcxt.mom_strategy.build_candidate()
        self.appcxt.excute_candi_targets.generate_trading_targets()
        self.appcxt.excute_candi_targets.generate_excute_targets()

    def handle_data(self,context, data):

        if self.appcxt.data is None:
            self.appcxt.data = data

        self.appcxt.on_price_response(data)  # 这个回调函数似乎可以也放入self.appcxt

        self.appcxt.trading_engine.execute_orders()



    def after_trading_end(self, context, data):

        self.appcxt.sPortfolio.clean_reset_position()
        self.output_performance()




    def backtest_run(self):

        self.perf = zipline.run_algorithm(
            start=self.config.start_dt,
            end=self.config.end_dt,

            initialize=self.initialize,
            before_trading_start=self.before_trading_start,
            after_trading_end=self.after_trading_end,
            handle_data=self.handle_data,
            analyze=self.analyze,

            capital_base=self.config.initial_capital,
            data_frequency="daily",

            bundle=self.config.bundle,
            # bundle_timestamp=None,
            trading_calendar= self.calendar,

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

        if self.appcxt.data is None:
            self.appcxt.data = data


        # self.output_performance()
        #
        # self.appcxt.mom_strategy.build_candidate()
        #
        # self.appcxt.excute_candi_targets.generate_trading_targets()
        #
        # # 这 2个函数需要循环执行
        # self.appcxt.excute_candi_targets.generate_excute_targets()
        # self.appcxt.trading_engine.execute_orders()


    def analyze(self, context, perf):


        print(f"perf length: {len(perf)}")
        print(f"perf index: {perf.index}")

        initial_value = self.config.initial_capital
        current_value = perf.portfolio_value.iloc[-1]

        total_ret = current_value / initial_value - 1

        perf['max'] = perf.portfolio_value.cummax().clip(lower=initial_value)
        perf['dd'] = (perf.portfolio_value / perf['max']) - 1
        maxdd = perf['dd'].min()

        ann_ret = (
                np.power(
                    current_value / initial_value,
                    252 / len(perf)
                ) - 1
        )

        print("\n========== Backtest Performance ==========\n")

        print(f"Initial Portfolio Value: {initial_value:,.2f}")
        print(f"Current Portfolio Value: {current_value:,.2f}")
        print(f"Total Return: {total_ret:.2%}")
        print(f"Annualized Return: {ann_ret:.2%}")
        print(f"Max Drawdown: {maxdd:.2%}")

        print(f"\nanalyze called end: {context.blotter.current_dt}\n")



    def output_performance(self):

        initial_value = self.appcxt.config.initial_capital
        current_value = self.appcxt.sPortfolio.portfolio_value

        perf_pct = current_value / initial_value - 1

        print(f"\n{self.appcxt.context.blotter.current_dt} - Zipline Portfolio Performance")
        print(f"Initial Zilpine Portfolio Value: {initial_value:,.2f}")
        print(f"Current Zipline Portfolio Value: {current_value:,.2f}")
        print(f"Zipline Cumulative Return: {perf_pct:.2%}")

        # self.appcxt.sPortfolio.output_positions()
        # self.appcxt.sPortfolio.output_compare_positions()

