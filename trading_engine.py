import pandas as pd
import numpy as np
import copy


from zipline.api import order_target_percent


# 实现的是一个典型的动量选股 + 反向波动率配置权重 + 定期调仓策略。

class TradingEngine:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self.context = None
        self.data = None

        self._ranking_table = None
        self._hist = None


    @property
    def appcxt(self):
        return self._appcxt



    def generate_trading_targets(self,context,data):

        self.context =context
        self.data = data
        self._rank_table = self.appcxt.mom_strategy.rank_table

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


    def execute_orders(self):


        """
        Sell Logic

        Sell if stock is no longer part of candidate universe.
        Sell if stock has too low momentum value.
        """
        self._hist = self.appcxt.mom_strategy.hist

        kept_positions = list(self.context.portfolio.positions.keys())
        print(f"\nkept_positions:\n{kept_positions}")

        for security in self.context.portfolio.positions:
            if security not in self._rank_table:
                order_target_percent(security, 0.0)
                kept_positions.remove(security)

            elif self._ranking_table[security] < self.appcxt.config.minimum_momentum:
                order_target_percent(security, 0.0)
                kept_positions.remove(security)

        """
        Stock Selection Logic

        Fill from top of ranking list until reaching
        the desired total number of portfolio holdings.
        """
        replacement_stocks = self.appcxt.config.portfolio_size - len(kept_positions)
        print(f"\nreplacement_stocks:\n{replacement_stocks}")

        buy_list = self._ranking_table.loc[~self._ranking_table.index.isin(kept_positions)][:replacement_stocks]
        print(f"\nbuy_list:\n{buy_list}")

        new_portfolio = pd.concat((buy_list, self._ranking_table.loc[self._ranking_table.index.isin(kept_positions)]))
        print(f"\nnew_portfolio:\n{new_portfolio}")

        """
        Calculate inverse volatility for stocks
        and make target position weights.
        """

        vola_table = self._hist[new_portfolio.index].apply(self.appcxt.mom_strategy.volatility)

        print(f"\nvola_table:\n{vola_table}")

        inv_vola_table = 1 / vola_table
        sum_inv_vola = np.sum(inv_vola_table)
        vola_target_weights = inv_vola_table / sum_inv_vola

        print(f"\ninv_vola_table:\n{inv_vola_table}")
        print(f"sum_inv_vola:\n{sum_inv_vola}")
        print(f"vola_target_weights:\n{vola_target_weights}")

        for security, rank in new_portfolio.items():
            weight = vola_target_weights[security]

            if security in kept_positions:
                order_target_percent(security, weight)
            else:
                if self._ranking_table[security] > self.appcxt.config.minimum_momentum:
                    order_target_percent(security, weight)