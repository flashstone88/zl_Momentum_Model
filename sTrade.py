from pprint import pprint

class sTrade:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self._all_trades = {}        # 策略运行期间全部成交
        self._today_trades = {}      # 当前交易日全部成交
        self._synced_trades = {}


        print("")
        print("Initializing s_Trade...")

        # state_persistence = self.context.pf.state_persistence
        # # 如果持久话记录中有数据，直接读取数据恢复
        # all_trades = state_persistence.all_trades
        # if all_trades:
        #     self._all_trades = all_trades
        #     print(f"restore all trades from persistence: {all_trades}")


    @property
    def appcxt(self):
        return self._appcxt

    @property
    def observable(self):
        return self.appcxt.observable

    @property
    def context(self):
        return self.appcxt.strategy_backtester.context

    @property
    def data(self):
        return self.appcxt.strategy_backtester.data

    @property
    def all_trades(self):
        return self._all_trades

    @property
    def today_trades(self):
        return self._today_trades


    @property
    def synced_trades(self):
        return self._synced_trades



    def on_trade_executed(self, event_type, data_dict):

        if event_type != self.appcxt.event_type.TRADE_EXECUTED:
            return

        if not data_dict:
            return

        print("")
        print("[sTrade] Received TRADE_EXECUTED event")

        print(f"sid: {data_dict['sid']}")
        print(f"amount: {data_dict['amount']}")
        print(f"price: {data_dict['price']}")
        print(f"dt: {data_dict['dt']}")
        print(f"order_id: {data_dict['order_id']}")
        print(f"commission: {data_dict['commission']}")

        self.record_trade_info(data_dict)




    def record_trade_info(self, data_dict):

        order_id = data_dict["order_id"]

        trade_info = {
            "sid": data_dict["sid"],
            "amount": data_dict["amount"],
            "price": data_dict["price"],
            "dt": data_dict["dt"],
            "order_id": order_id,
            "commission": data_dict["commission"]
        }

        self._all_trades.setdefault(order_id, []).append(trade_info)
        self._today_trades.setdefault(order_id, []).append(trade_info)


        print("Trade recorded:")
        pprint(trade_info, sort_dicts=False)


    def clear_trade_records(self):
        self._today_trades.clear()
        self._synced_trades.clear()