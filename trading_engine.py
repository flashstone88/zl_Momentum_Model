import pandas as pd
import numpy as np
import copy

from pprint import pprint

from zipline.api import order, order_target_percent, get_order,get_open_orders,cancel_order

import excute_candi_targets


# 实现的是一个典型的动量选股 + 反向波动率配置权重 + 定期调仓策略。

class TradingEngine:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        # self.candi_targets = {}
        self.order_info = {}
        self.failed_orders = {}
        self.re_order_targets = {}
        self._pending_volume_output = {}


    @property
    def appcxt(self):
        return self._appcxt

    @property
    def ranking_table(self):
        return self.appcxt.mom_strategy.ranking_table

    @property
    def hist(self):
        return self.appcxt.mom_strategy.hist



    def execute_orders(self):

        strategy_positions = self.appcxt.sPortfolio.positions
        # strategy_positions = self.appcxt.sPortfolio.active_positions

        execute_targets = self.appcxt.excute_candi_targets.execute_targets
        print("\n[Trading Engine - execute orders] execute_targets:")
        pprint(execute_targets, sort_dicts=False)
        print(f"\n")


        for sid, target_amount in execute_targets.items():

            current_amount = 0

            if sid in strategy_positions:

                position = strategy_positions.get(sid)
                current_amount = position.amount if position else 0

            order_amount = target_amount - current_amount

            min_lot = 200 if sid.symbol.startswith("68") else 100

            if order_amount > 0:
                order_amount = (order_amount // min_lot) * min_lot

            if abs(order_amount) < min_lot:
                continue

            if order_amount == 0:
                continue

            print(f"{sid}: current amount @ stragegy positon={current_amount}, target amount={target_amount}, "
                  f"order amount={order_amount}")

            self._order_execute(sid, target_amount, "rebalance", order_amount)




    def _order_execute(self, sid, target_amount, target_type, order_amount):

        current_dt = self.appcxt.context.blotter.current_dt

        # 1. Failed order cooldown
        if sid in self.failed_orders:
            last_fail_time = self.failed_orders[sid]
            elapsed = (current_dt - last_fail_time).total_seconds()

            if elapsed < self.appcxt.context.config.retry_interval:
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
            available_cash = self.appcxt.context.portfolio.cash

            if required_cash > available_cash:
                # print(f"Insufficient cash: sid={sid}, order_amount={order_amount}, "
                #       f"available_cash={available_cash:.2f}, required_cash={required_cash:.2f}")

                raise ValueError(f"Insufficient cash: sid={sid}, order_amount={order_amount}, "
                                 f"available_cash={available_cash:.2f}, required_cash={required_cash:.2f}")
                # return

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

