import pandas as pd
import numpy as np
import copy

from pprint import pprint

from zipline.api import order, order_target_percent, get_order,get_open_orders,cancel_order

# 实现的是一个典型的动量选股 + 反向波动率配置权重 + 定期调仓策略。

class TradingEngine:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self.candi_targets = {}
        self.order_info = {}
        self.failed_orders = {}
        self.re_order_targets = {}
        self._pending_volume_output = {}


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

        portfolio_positions = self.context.portfolio.positions

        execute_targets = {}

        for sid, position in portfolio_positions.items():

            if sid not in self.candi_targets:
                execute_targets[sid] = 0

        execute_targets.update(self.candi_targets)


        print("")
        print(f"[Trading Engine - execute orders]")

        print("\nexecute_targets:")
        pprint(execute_targets, sort_dicts=False)


        for sid, target_amount in execute_targets.items():

            current_amount = 0

            if sid in portfolio_positions:
                current_amount = portfolio_positions[sid].amount

            order_amount = target_amount - current_amount

            min_lot = 200 if sid.symbol.startswith("68") else 100

            if order_amount > 0:
                order_amount = (order_amount // min_lot) * min_lot

            if abs(order_amount) < min_lot:
                continue

            if order_amount == 0:
                continue

            self._order_execute(sid, target_amount, "rebalance", order_amount)

            print(f"{sid}: current={current_amount}, target={target_amount}, order amount={order_amount}")


    def _order_execute(self, sid, target_amount, target_type, order_amount):

        current_dt = self.context.blotter.current_dt

        # 1. Failed order cooldown
        if sid in self.failed_orders:
            last_fail_time = self.failed_orders[sid]
            elapsed = (current_dt - last_fail_time).total_seconds()

            if elapsed < self.context.config.retry_interval:
                return

        # 2. Check pending orders
        open_amount, filled, _ = self._get_pending_volume(sid)

        if open_amount != 0:
            norm_sid = self.appcxt.helper.standardize_sid(sid)

            pending_orders_per_sid = {
                order_id: info
                for order_id, info in self.order_info.items()
                if info["sid"] == norm_sid and not info.get("is_terminal", False)
            }

            if not pending_orders_per_sid:
                print(f"Pending order information missing: sid={sid}, open_amount={open_amount}")
                return

            for order_id, info in pending_orders_per_sid.items():
                elapsed = (current_dt - info["create_time"]).total_seconds()

                if elapsed <= self.appcxt.config.order_timeout:

                    print(f"Pending order: sid={sid}, order_id={order_id},elapsed={elapsed:.1f}s "
                          f"open amount={open_amount}, filled={filled},order amount={order_amount}")
                    continue

                print(f"Order timeout: sid={sid}, order_id={order_id}, elapsed={elapsed:.1f}s "
                        f"open amount={open_amount}, filled={filled},order amount={order_amount}")

                cancel_order(order_id)

                info["last_update_time"] = current_dt

            return

        # 3. Get current price
        _, current_price = self.appcxt.helper.get_current_price(sid)

        if not current_price:
            return

        # 4. Check available cash for buying
        if order_amount > 0:
            required_cash = current_price * order_amount
            available_cash = self.context.portfolio.cash

            if required_cash > available_cash:
                # print(f"Insufficient cash: sid={sid}, order_amount={order_amount}, "
                #       f"available_cash={available_cash:.2f}, required_cash={required_cash:.2f}")

                raise ValueError(f"Insufficient cash: sid={sid}, order_amount={order_amount}, "
                                 f"available_cash={available_cash:.2f}, required_cash={required_cash:.2f}")
                return

        # 5. Submit order
        order_id = order(sid, order_amount)

        if not order_id:
            print(f"Order submission failed: sid={sid}, order_amount={order_amount}")
            self.failed_orders[sid] = current_dt
            return

        # 6. Record order information
        std_sid = self.appcxt.helper.standardize_sid(sid)

        self.order_info[order_id] = {
            "sid": std_sid,
            "create_time": current_dt,
            "last_update_time": current_dt,
            "status": None,
            "filled": 0,
            "order_amount": order_amount,
            "target_amount": target_amount,
            "is_terminal": False,
            "cancelled": False
        }

        if sid in self.failed_orders:
            del self.failed_orders[sid]

        print(f"Order submitted: sid={sid}, order_id={order_id}, "
              f"target amount={target_amount}, order_amount={order_amount}, current price={current_price:.2f}\n")


    def _get_pending_volume(self, sid):

        open_orders = get_open_orders(sid)

        total_open_amount = 0
        total_filled = 0
        total_order_amount = 0

        if not open_orders:
            return 0, 0, 0

        msg_list = []

        for order in open_orders:

            order_id = order.id
            order_amount = order.amount
            filled = order.filled
            status = order.status

            open_amount = order.amount - filled

            # if open_amount == 0:
            # continue

            total_open_amount += open_amount

            total_filled += filled
            total_order_amount += order_amount

            msg_list.append(f"[id: {order_id}, status: {status}, order_amount: {int(order_amount)},"
                            f" filled: {int(filled)}, open_amount: {int(open_amount)}]")

        msg = f"sid: {sid}, total_open_amount: {int(total_open_amount)} {' '.join(msg_list)}"

        if self._pending_volume_output.get(sid) != msg:
            print(msg)
            self._pending_volume_output[sid] = msg

        return total_open_amount, total_filled, total_order_amount




    def generate_trading_targets(self):

        candi_targets = {}

        current_dt = self.context.blotter.current_dt

        print(f"\n[Trading Engine - generate targets] current_dt: {current_dt}\n")

        portfolio_value = self.context.portfolio.portfolio_value
        portfolio_size = self.appcxt.config.portfolio_size

        target_weight = 1 / portfolio_size
        target_value = portfolio_value * target_weight/2  # 永远半仓，保留cash

        print(f"portfolio_value: {portfolio_value:.2f}, target_weight: {target_weight:.4f}, "
                 f"target_value: {target_value:.2f}\n")

        if self.ranking_table is None or self.ranking_table.empty:

            print("ranking_table is None or empty, skip trading")
            self.candi_targets = candi_targets

            return

        target_series = self.ranking_table.head(portfolio_size)

        for sid, rank in target_series.items():

            price = self.data.current(sid, "price")

            if price is None or price <= 0:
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
    
    
    
    
    

'''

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
        target_weight = 1 / self.appcxt.config.portfolio_size

        for sid, rank in new_portfolio_series.items():
        
            # weight = vola_target_weights[sid]
            weight = target_weight

            price = self.data.current(sid, "price")

            target_value = portfolio_value * weight
            target_amount = int(target_value / price/200)*200

            current_amount = 0
            if sid in self.context.portfolio.positions:
                current_amount = self.context.portfolio.positions[sid].amount

            order_amount = target_amount - current_amount
            print(f"{sid}: current={current_amount}, target={target_amount}, order={order_amount}")


            if order_amount != 0:

                order_id = order(sid, order_amount)

                if order_id is None:
                    print(f"{sid}: order submission failed")
                    continue

                order_info = get_order(order_id)

            print(f"{sid}: id={order_id}, status={order_info.status}, amount={order_info.amount}, filled={order_info.filled}")


    def generate_trading_targets(self):

        pass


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