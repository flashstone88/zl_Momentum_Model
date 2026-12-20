import pandas as pd
import numpy as np
import copy

from pprint import pprint

from zipline.api import order, order_target_percent, get_order, get_open_orders, cancel_order


class ExcuteCandiTargets:


    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self.account_risk_tagets = {}
        self.sid_risk_tagets = {}

        self.re_order_targets = {}

        self.candi_targets = {}  # candi targets需要在rebalance当天清空，也就是收盘后清空
        self.execute_targets = {} # execute targets 交易完成后清空，收盘后必须清空，在下个rebalance执行前必须强制清空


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



    def generate_excute_targets(self):

        execute_targets = {}

        # 1. Account risk has the highest priority
        if self.account_risk_tagets:
            execute_targets.update(self.account_risk_tagets)
            self.execute_targets = execute_targets

            return execute_targets

        # 2. Remove positions not in candidate targets
        if self.candi_targets:
            strategy_positions = self.appcxt.sPortfolio.active_positions

            for position in strategy_positions:
                sid = position.sid
                if sid not in self.candi_targets:
                    execute_targets[sid] = 0

            # 3. Candidate targets
            execute_targets.update(self.candi_targets)

        # 4. Re-order targets
        if self.re_order_targets:
            execute_targets.update(self.re_order_targets)

        # 5. SID risk targets have the highest priority except account risk
        if self.sid_risk_tagets:
            execute_targets.update(self.sid_risk_tagets)

        self.execute_targets = execute_targets

        print("\nexecute_targets:")
        pprint(execute_targets, sort_dicts=False)

        return execute_targets




    def generate_trading_targets(self):

        candi_targets = {}

        current_dt = self.context.blotter.current_dt

        print(f"\n[Trading Engine - generate targets] current_dt: {current_dt}\n")

        portfolio_value = self.context.portfolio.portfolio_value
        portfolio_size = self.appcxt.config.portfolio_size

        target_weight = 1 / portfolio_size
        target_value = portfolio_value * target_weight / 2  # 永远半仓，保留cash

        print(f"portfolio_value: {portfolio_value:.2f}, target_weight: {target_weight:.4f}, "
              f"target_value: {target_value:.2f}\n")

        if self.ranking_table is None or self.ranking_table.empty:
            print("ranking_table is None or empty, skip trading")
            self.candi_targets = candi_targets

            return

        target_series = self.ranking_table.head(portfolio_size)

        for sid, rank in target_series.items():

            price = self.data.current(sid, "price")

            if pd.isna(price) or price <= 0:
                continue

            qty = int(target_value / price)

            min_lot = 200 if sid.symbol.startswith("68") else 100
            target_amount = (qty // min_lot) * min_lot

            if target_amount <= 0:
                continue

            candi_targets[sid] = target_amount

            print(f"sid: {sid}, rank: {rank:.4f}, price: {price:.2f}, target_amount: {target_amount}")

        self.candi_targets = candi_targets

        print("\ncandi_targets:")
        pprint(self.candi_targets, sort_dicts=False)

        return candi_targets


    def clean_canditargets(self):
        self.candi_targets.clear()

    def clean_executetargets(self):
        self.execute_targets.clear()


