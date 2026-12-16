import pandas as pd
import numpy as np
import copy

from zipline.api import order, order_target_percent


# 实现的是一个典型的动量选股 + 反向波动率配置权重 + 定期调仓策略。

class TradingEngine:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt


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
    def ranking_table(self):
        return self.appcxt.mom_strategy.ranking_table

    @property
    def hist(self):
        return self.appcxt.mom_strategy.hist


    def execute_orders(self):

        kept_positions_list = list(self.context.portfolio.positions.keys())
        print(f"\nkept_positions:\n{kept_positions_list}")

        for sid in self.context.portfolio.positions:

            if sid not in self.ranking_table.index:

                current_amount = self.context.portfolio.positions[sid].amount
                order(sid, -current_amount)

                kept_positions_list.remove(sid)


        replacement_stocks_num = self.appcxt.config.portfolio_size - len(kept_positions_list)
        print(f"\nreplacement_stocks:\n{replacement_stocks_num}")

        buy_series = self.ranking_table.copy().drop(kept_positions_list)
        buy_series = buy_series.head(replacement_stocks_num)

        print(f"\nbuy_list:\n{buy_series}")

        kept_series = self.ranking_table[
            self.ranking_table.index.isin(kept_positions_list)
        ]

        new_portfolio_series = pd.concat([buy_series, kept_series])

        print(f"\nnew_portfolio_series:\n{new_portfolio_series}")


        vola_table = self.hist[new_portfolio_series.index].apply(self.appcxt.mom_strategy.volatility)

        print(f"\nvola_table:\n{vola_table}")

        inv_vola_table = 1 / vola_table
        sum_inv_vola = np.sum(inv_vola_table)
        vola_target_weights = inv_vola_table / sum_inv_vola

        print(f"\ninv_vola_table:\n{inv_vola_table}")
        print(f"sum_inv_vola:\n{sum_inv_vola}")
        print(f"vola_target_weights:\n{vola_target_weights}")

        # for sid, rank in new_portfolio_series.items():
        #     weight = vola_target_weights[sid]
        #     order_target_percent(sid, weight)


        portfolio_value = self.context.portfolio.portfolio_value
        data = self.appcxt.strategy_backtester.data

        for sid, rank in new_portfolio_series.items():
        
            weight = vola_target_weights[sid]
            price = data.current(sid, "price")

            target_value = portfolio_value * weight
            target_amount = int(target_value / price)

            current_amount = 0
            if sid in self.context.portfolio.positions:
                current_amount = self.context.portfolio.positions[sid].amount

            order_amount = target_amount - current_amount

            print(
                f"\nsid: {sid}, "
                f"current_amount: {current_amount}, "
                f"target_amount: {target_amount}, "
                f"order_amount: {order_amount}"
            )

            if order_amount != 0:
                order(sid, order_amount)


    def generate_trading_targets(self):

        pass

        '''
        self._update_order_info()
        self._update_trade_info()

        self._clear_expired_stoped_sid()

        self._sid_risk_check()
        self._account_risk_check()

        self.execute_targets = {}

        current_time = self.context.blotter.current_dt.time()

        # target type =["reorder","sid_risk","account_risk","stop","remove","rebalance"]

        # 1. Normal rebalance (time restricted)
        if current_time >= self.context.config.rebalance_start_time:
            self.execute_targets.update(self.reorder_targets)
            self.execute_targets.update(self.targets)

        # 2. Individual stock risk (no time restriction)
        self.execute_targets.update(self.sid_risk_targets)

        # 3. Account risk (highest priority, no time restriction)
        self.execute_targets.update(self.account_risk_targets)

        # ==================================================
        # 4. execute
        # ==================================================
        if not self.execute_targets:
            return

        for sid, (target_amount, target_type) in self.execute_targets.items():

            effective_amount = self._get_effective_position(sid)
            delta = target_amount - effective_amount

            # A股最小交易单位保护
            min_lot = 200 if sid.startswith('68') else 100

            # 买入取整，卖出保留实际数量
            if delta > 0:
                delta = (delta // min_lot) * min_lot

            # ⚠️ 避免过度交易（非常关键）
            if abs(delta) < min_lot:
                continue

            if delta == 0:
                continue

            self._order_execute(sid, target_amount, target_type, delta)

        '''