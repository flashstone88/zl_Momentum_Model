

class sPositions:

    def __init__(self, appcxt):

        # super().__init__()  #继承观察模式父类

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        self._sid = None # self.appcxt.helper.standardize_sid(sid)
        self._symbol = None #self.appcxt.helper.ex_standardize_sid(symbol)

        self._current_dt_func = None #current_dt_func

        self._important_attrs = ["amount"]

        self._update_interval = 5.0
        self._strategy_name = None
        self._business_type = 'STOCK'

        self._init_price = 0.0
        self._latest_price = 0.0
        self._avg_cost = 0.0

        self._commission_ratio = 0.0
        self._tax_ratio = 0.0
        self._transfer_ratio = 0.0

        self._commission_paid = 0.0
        self._tax_paid = 0.0
        self._transfer_paid = 0.0

        self._capital_used = 0.0

        self._name = None
        self._amount = 0.0
        self._enable_amount = 0.0
        self._today_amount = 0.0
        self._dividend_received_amount = 0.0
        self._dividend_cash_received = 0.0
        self._amount_ratio = 1.0

        self._realized_pnl = 0.0

        self._created_at = None
        self._updated_at = None #self._current_dt_func()
        self._closed_at = None

        self._last_update_time = None #self._current_dt_func()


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
    def sid(self):
        return self._sid

    @property
    def symbol(self):
        return self._symbol

    @property
    def strategy_name(self):
        return self._strategy_name

    @property
    def amount(self):
        return self._amount

    @property
    def enable_amount(self):
        return self._enable_amount

    @property
    def today_amount(self):
        return self._today_amount

    @property
    def capital_used(self):
        return self._capital_used

    @property
    def avg_cost(self):
        return self._avg_cost

    @property
    def latest_price(self):
        return self._latest_price

    @property
    def amount_ratio(self):
        return self._amount_ratio

    @property
    def init_price(self):
        return self._init_price

    @property
    def created_at(self):
        return self._created_at

    @property
    def closed_at(self):
        return self._closed_at

    @property
    def name(self):
        return self._name

    @property
    def position_value(self) -> float:
        return self._amount * self._latest_price if self._amount and self._latest_price else 0.0

    @property
    def unrealized_pnl(self) -> float:
        cost_basis = self._avg_cost * self._amount
        return self.position_value - cost_basis

    @property
    def realized_pnl(self):
        return self._realized_pnl

    @property
    def pnl(self) -> float:
        return self._realized_pnl + self.unrealized_pnl

    @classmethod
    def from_dict(cls, d, current_dt_func):

        obj = cls(d.get("sid"), d.get("symbol"), current_dt_func)

        obj._latest_price = d.get("latest_price", 0.0)
        obj._avg_cost = d.get("avg_cost", 0.0)
        obj._commission_ratio = d.get("commission_ratio", 0.0)
        obj._tax_ratio = d.get("tax_ratio", 0.0)
        obj._commission_paid = d.get("commission_paid", 0.0)
        obj._tax_paid = d.get("tax_paid", 0.0)
        obj._transfer_paid = d.get('transfer_paid', 0.0)
        obj._capital_used = d.get("capital_used", 0.0)
        obj._name = d.get("name")
        obj._amount = d.get("amount", 0.0)
        obj._enable_amount = d.get("enable_amount", 0.0)
        obj._today_amount = d.get("today_amount", 0.0)
        obj._dividend_received_amount = d.get("dividend_received_amount", 0.0)
        obj._dividend_cash_received = d.get("dividend_cash_received", 0.0)
        obj._init_price = d.get("init_price", 0.0)
        obj._amount_ratio = d.get("amount_ratio", 1.0)
        obj._business_type = d.get("business_type", "STOCK")
        obj._strategy_name = d.get("strategy_name")
        obj._created_at = d.get("created_at")
        obj._updated_at = d.get("updated_at", current_dt_func())
        obj._closed_at = d.get("closed_at")
        obj._realized_pnl = d.get("realized_pnl", 0.0)

        return obj

    @classmethod
    def create(cls, record, current_dt_func, total_cost):
        obj = cls(record.sid, record.symbol, current_dt_func)

        avg_cost = total_cost / record.filled

        obj.update_field("name", updated_value=record.name)
        obj.update_field("strategy_name", updated_value=record.strategy_name)
        obj.update_field("init_price", updated_value=record.deal_price)
        obj.update_field("latest_price", updated_value=record.deal_price)
        obj.update_field("avg_cost", updated_value=avg_cost)
        obj.update_field("commission_ratio", updated_value=record.commission_ratio)
        obj.update_field("tax_ratio", updated_value=record.tax_ratio)

        obj.update_field("commission_paid", increased_value=abs(record.commission_paid), increment=True)
        obj.update_field("tax_paid", increased_value=abs(record.tax_paid), increment=True)

        obj.update_field("capital_used", increased_value=total_cost, increment=True)
        obj.update_field("amount", increased_value=record.filled, increment=True)
        obj.update_field("today_amount", increased_value=record.filled, increment=True)
        obj.update_field("created_at", updated_value=record.deal_time)

        return obj

    def update_field(self, name, updated_value=None, increased_value=None, increment=False):

        if name.startswith("__"):
            print("invalid field: {}".format(name))
            return

        internal_name = name if name.startswith("_") else "_" + name

        if not hasattr(self, internal_name):
            print("invalid field: {}".format(name))
            return

        old_value = getattr(self, internal_name)

        if increment:
            if increased_value is None:
                print(f"invalid increased_value for field: {name}")
                return
            update_value = old_value + increased_value
        else:
            if updated_value is None:
                print(f"invalid updated_value for field: {name}")
                return
            update_value = updated_value

        if old_value == update_value:
            return

        setattr(self, internal_name, update_value)

        if name == "realized_pnl":
            self.appcxt.observable.notify_observers(
                event_type=EventType.POSITION_REALIZED_PNL_CHANGED,
                data_dict={
                    "sid": self._sid,
                    "old_realized_pnl": old_value,
                    "new_realized_pnl": update_value,
                    "delta_realized_pnl": update_value - old_value
                }
            )

        self._updated_at = self._current_dt_func()

        if name in self._important_attrs:
            # print("\n")
            # print("{:-^60}".format("attribute changed of sPosition"))
            # print("sid: {}".format(self._sid))
            # print("field: {}".format(name))
            # print("old: {} -> update_value: {}".format(old_value, update_value))

            self.appcxt.observable.notify_observers(
                event_type=EventType.ATTRIBUTE_CHANGED,
                data_dict={
                    "sid": self._sid,
                    "attr": name,
                    "old value": old_value,
                    "new value": update_value
                }
            )

    # ==================================================
    # close position
    # ==================================================

    def close_position(self):

        if self._closed_at:
            print("[sPosition] {} already closed at {} skip.".format(self._sid, self._closed_at))
            return

        prev_amount = self._amount
        pnl_this_close = self._realized_pnl

        self.update_field("amount", updated_value=0)
        self.update_field("enable_amount", updated_value=0)
        self.update_field("today_amount", updated_value=0)
        self.update_field("capital_used", updated_value=0)
        self.update_field("avg_cost", updated_value=0)
        # self.update_field("realized_pnl", 0)

        self.update_field("closed_at", updated_value=self._current_dt_func())

        print("")
        print(
            f"close_position: {self._sid}, at:{self._closed_at}, previous amount={prev_amount}, realized_pnl={pnl_this_close}")
        print("")

        self.appcxt.observable.notify_observers(
            event_type=EventType.POSITION_CLOSED,
            data_dict={
                "sid": self._sid,
                "amount": self._amount,
                "avg_cost": self._avg_cost,
                "realized_pnl": pnl_this_close,
                "closed_at": self._closed_at,
                "close_position": True
            }
        )

    def reset_pos_amount(self):

        self.update_field("enable_amount", updated_value=self._amount)
        self.update_field("today_amount", updated_value=0.0)

        # print("")
        # print("[sPosition] reset_pos_amount: {}".format(self._sid))

    # ==================================================
    # serialization of sPositions
    # ==================================================

    def to_dict(self):

        return {
            "sid": self._sid,
            "symbol": self._symbol,
            "latest_price": self._latest_price,
            "avg_cost": self._avg_cost,

            "commission_ratio": self._commission_ratio,
            "tax_ratio": self._tax_ratio,
            'transfer_ratio': self._transfer_ratio,

            "commission_paid": self._commission_paid,
            "tax_paid": self._tax_paid,
            'transfer_paid': self._transfer_paid,

            "capital_used": self._capital_used,

            "name": self._name,

            "amount": self._amount,
            "enable_amount": self._enable_amount,
            "today_amount": self._today_amount,

            "dividend_received_amount": self._dividend_received_amount,
            "dividend_cash_received": self._dividend_cash_received,

            "init_price": self._init_price,

            "amount_ratio": self._amount_ratio,

            "business_type": self._business_type,
            "strategy_name": self._strategy_name,

            "created_at": self._created_at,
            "updated_at": self._updated_at,
            "closed_at": self._closed_at,

            "realized_pnl": self._realized_pnl,
        }

