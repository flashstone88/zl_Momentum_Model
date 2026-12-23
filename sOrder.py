import pandas as pd
import numpy as np
import copy


from pprint import pprint
from pathlib import Path
from zipline.api import order, order_target_percent, get_order,get_open_orders,cancel_order


class sOrder:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self._strategy_name = self.appcxt.config.strategy_name

        self._orders = {}

        self._history_orders = {}


    @property
    def appcxt(self):
        return self._appcxt


    @property
    def orders(self):
        return self._orders



    def order_create(self, contract, direction, offset, volume, insert_date_time, tqorder):

        order_id = tqorder.order_id

        if order_id in self._orders:
            return

        self._orders[order_id] = {
            "strategy_name": self._strategy_name,
            "order_id": order_id,
            "contract": contract,
            "direction": direction,
            "offset": offset,
            "volume": volume,
            "insert_date_time": insert_date_time,
            "order": tqorder
        }


        print(f"{self._strategy_name}, order: {order_id}, created for contract:{contract}")


    def order_change(self):

        pass

    # ==================================================
    # dump runtime state/restore runtime state
    # ==================================================

    def dump_runtime_state(self):

        orders = {}

        for order_id, order_data in self._orders.items():
            orders[order_id] = {
                "strategy_name": order_data["strategy_name"],
                "order_id": order_data["order_id"],
                "contract": order_data["contract"],
                "direction": order_data["direction"],
                "offset": order_data["offset"],
                "volume": order_data["volume"],
                "insert_date_time": order_data["insert_date_time"]
            }

        return orders

    def restore_runtime_state(self, state):

        if state is None:
            return

        self._orders = {}
        self._history_orders = {}

        for order_id, order_data in state.items():
            order = self.appcxt.api.get_order(order_id)

            # 天勤系统查不对的订单，也必要恢复，order恢复为 None

            self._orders[order_id] = {
                "strategy_name": order_data["strategy_name"],
                "order_id": order_data["order_id"],
                "contract": order_data["contract"],
                "direction": order_data["direction"],
                "offset": order_data["offset"],
                "volume": order_data["volume"],
                "insert_date_time": order_data["insert_date_time"],
                "order": order
            }

    # ==================================================
    # dump runtime state/restore runtime state
    # ==================================================
