import pandas as pd
from mom_strategy import MomentumStrategy
from sOrder import sOrder
from trade_day_scheduler import TradeDayScheduler

from sOrder import sOrder
from sTrade import sTrade
from sPositions import sPositions
from sPortfolio import sPortfolio
from observable import Observable
from event_type import EventType

from trading_engine import TradingEngine
from excute_candi_targets import ExcuteCandiTargets

from state_persistence import StatePersistence
from helper import Helper


class AppContext:

    def __init__(self, config, context, calendar, data):


        self.config = config
        self.context = context

        self.calendar = calendar
        self.data = data

        self.observable = None
        self.event_type = EventType

        self.mom_strategy = None
        self.strategy_backtester = None

        self.sOrder = None
        self.sPositions = None
        self.sPortfolio = None
        self.sTrade =None

        self.trading_engine = None
        self.excute_candi_targets = None

        self.state_persistence = None
        self.helper = None

        self._last_market_prices = {}
        self._published_transactions = set()


        self._bootstrap()


    def _bootstrap(self):


        self.mom_strategy = MomentumStrategy(self)
        self.state_persistence = StatePersistence(self)

        self.trade_day_scheduler = TradeDayScheduler(self)


        self.observable = Observable(self)

        self.sOrder = sOrder(self)
        self.sPositions = sPositions(self)
        self.sPortfolio = sPortfolio(self)
        self.sTrade = sTrade(self)

        self.trading_engine = TradingEngine(self)
        self.excute_candi_targets = ExcuteCandiTargets(self)

        self.helper = Helper(self)

        self.observable.add_observer(self.event_type.PRICE_UPDATED,self.sPortfolio.on_price_updated)
        self.observable.add_observer(self.event_type.TRADE_EXECUTED,self.sTrade.on_trade_executed)
        self.observable.add_observer(self.event_type.TRADE_EXECUTED,self.sPortfolio.on_trade_executed)

        self.trade_day_scheduler.init_schedule()
        self.sPortfolio.init_positions()

        self.context.transaction_callback = self.on_transactions




    def on_transactions(self, new_transactions):

        for transaction in new_transactions:

            if transaction in self._published_transactions:
                continue

            self._published_transactions.add(transaction)

            transaction_dict = {
                "amount": transaction.amount,
                "commission": None,
                "dt": transaction.dt,
                "order_id": transaction.order_id,
                "price": transaction.price,
                "sid": transaction.asset
            }

            self.observable.notify_observers(
                event_type=self.event_type.TRADE_EXECUTED,
                data_dict=transaction_dict
            )
            


    def on_price_response(self, data):


        for position in self.sPortfolio.active_positions:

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

            self.observable.notify_observers(
                event_type=self.event_type.PRICE_UPDATED,
                data_dict={
                    "sid": sid,
                    "new_price": new_price,
                    "old_price": old_price,
                }
            )

