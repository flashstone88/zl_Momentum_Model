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

from sPortfolio import sPortfolio


class StrategyBacktester:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self._calendar = get_calendar("XSHG")

        self.context = None
        self.data = None

        self.perf = None

        self._last_market_prices = {}
        self._published_transactions = set()



    @property
    def appcxt(self):
        return self._appcxt


    @property
    def calendar(self):
        return self._calendar



    def initialize(self, context):

        self.context = context

        self._schedule_initialized = False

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

        set_slippage(slippage_model)

        # Used only for progress output.

        # Schedule rebalance monthly.
        '''
        schedule_function(
            func=self.rebalance,
            date_rule=date_rules.month_start(),
            time_rule=time_rules.market_open()
        )

        
        schedule_function(
            func=self.after_trading_end,
            date_rule = date_rules.every_day()
        )
        '''



    def before_trading_start(self,context, data):

        self.data = data

        if not self._schedule_initialized:

            self.appcxt.trade_day_scheduler.init_schedule()
            self._schedule_initialized = True



    def handle_data(self,context, data):

        # print(f"context type: {type(context)}")
        # print(f"context attrs: {context.__dict__.keys()}")
        #
        # print(f"metrics_tracker type: {type(context.metrics_tracker)}")
        # print(f"metrics_tracker attrs: {context.metrics_tracker.__dict__.keys()}")

        self.on_price_changes(data)

        is_balance_day = self.appcxt.trade_day_scheduler.check_rebalance_day()

        if is_balance_day:
            self.rebalance(context, data)

        self.get_transactions()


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

        # 正常这个要放在盘后（zipline日线模拟盘后无法捕捉，暂时放在再平衡前清洗重置持仓数据）
        self.appcxt.sPortfolio.clean_reset_position()

        self.output_progress()

        self.appcxt.mom_strategy.build_candidate()

        self.appcxt.excute_candi_targets.generate_trading_targets()

        # 这 2个函数需要循环执行
        self.appcxt.excute_candi_targets.generate_candi_targets()
        self.appcxt.trading_engine.execute_orders()


    def analyze(self, context, perf):

        initial_value = perf.portfolio_value.iloc[0]
        current_value = perf.portfolio_value.iloc[-1]

        total_ret = current_value / initial_value - 1

        perf['max'] = perf.portfolio_value.cummax()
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


    def on_price_changes(self, data):

        for position in self.appcxt.sPortfolio.active_positions:

            sid = position.sid

            new_price = data.current(sid, "price")

            if pd.isna(new_price) or new_price <= 0:
                continue

            old_price = self._last_market_prices.get(sid)

            if old_price is None:
                old_price = position.latest_price

            if old_price == new_price:
                continue

            self._last_market_prices[sid] = new_price

            self.appcxt.observable.notify_observers(
                event_type=self.appcxt.event_type.PRICE_UPDATED,
                data_dict={
                    "sid": sid,
                    "new_price": new_price,
                    "old_price": old_price,
                }
            )

    def get_transactions(self):

        transactions = self.context.metrics_tracker._ledger.transactions()

        for transaction in transactions:

            transaction_id = (
                transaction["order_id"],
                transaction["dt"],
                transaction["sid"],
                transaction["amount"],
                transaction["price"],
                transaction["commission"]
            )

            if transaction_id in self._published_transactions:
                continue

            print("")
            print("========== New Transaction ==========")
            pprint(transaction, sort_dicts=False)

            self.appcxt.observable.notify_observers(
                event_type=self.appcxt.event_type.TRADE_EXECUTED,
                data_dict=transaction
            )

            self._published_transactions.add(transaction_id)

        return transactions



    def output_progress(self):

        today = zipline.api.get_datetime().date()

        initial_value = self.appcxt.config.initial_capital
        current_value = self.context.portfolio.portfolio_value

        perf_pct = current_value / initial_value - 1

        print(f"\n{today} - Portfolio Performance")
        print(f"Initial Portfolio Value: {initial_value:,.2f}")
        print(f"Current Portfolio Value: {current_value:,.2f}")
        print(f"Cumulative Return: {perf_pct:.2%}")

        self.appcxt.sPortfolio.output_positions()

        self.appcxt.sPortfolio.output_compare_positions()


'''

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



'''