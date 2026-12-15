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

        self.context = None
        self.data = None

        self.perf = None



    @property
    def appcxt(self):
        return self._appcxt




    def initialize(self, context):

        self.context = context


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
        self.data = data


    def handle_data(self,context, data):
        # self.appcxt.trading_engine.execute_orders(context,data)
        pass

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

        self.context = context
        self.data = data

        self.output_progress()

        self.appcxt.mom_strategy.build_candidate()

        self.appcxt.trading_engine.generate_trading_targets()

        self.appcxt.trading_engine.execute_orders()


    def analyze(self, context,perf):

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


    def output_progress(self):

        today = zipline.api.get_datetime().date()
        perf_pct = (self.context.portfolio.portfolio_value / self.last_month_ptf_value) - 1
        print("{} - Last Month Portfolio Value Result: {:.2%}".format(today, perf_pct))

        self.last_month_ptf_value = self.context.portfolio.portfolio_value



