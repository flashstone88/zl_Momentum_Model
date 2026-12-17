
from zipline.api import order, order_target_percent, get_order,get_open_orders,cancel_order

class sPortfolio:

    def __init__(self, appcxt):

        # super().__init__()  # 继承观察模式父类

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        print("")
        print("Initializing s Portfolio...")

        # self._config = config
        # self._strategy_name = config.strategy_name
        # self._initial_capital = config.initial_capital
        # self._file_name = config.filename
        # self._file_path = config.file_path_base
        # self._start_date = config.start_date
        # if not self._start_date:
        #     self._start_date = get_trading_day()

        self._positions = None
        self._start_positions = None
        self._start_cash = None

        self._realized_pnl = 0.0

        self.init_cash(self.appcxt.config.initial_capital)

        print("context.pf initialized done")
        print("strategy_name={}".format(self.appcxt.config.strategy_name))
        print("initial_capital={}".format(self.appcxt.initial_capital))
        print("self._cash={}".format(self._cash))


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
    def cash(self):
        return self._cash

    @property
    def start_positions(self):
        return self._start_positions

    @property
    def start_cash(self):
        return self._start_cash

    @property
    def positions(self):
        return self._positions

    @positions.setter
    def positions(self, value):
        self._positions = value

    @property
    def positions_value(self):
        return sum(p.position_value for p in self._positions.values())

    @property
    def capital_used(self):
        return sum(p.capital_used for p in self._positions.values())

    @property
    def portfolio_value(self):
        return self.cash + self.positions_value

    @property
    def pnl(self):
        return self.portfolio_value - self.appcxt.config.initial_capital

    @property
    def returns(self):
        if self.appcxt.config.initial_capital == 0:
            return 0.0
        return (self.portfolio_value - self.appcxt.config.initial_capital) / self.appcxt.config.initial_capital

    @property
    def position_sids(self):
        return [sid for sid in self._positions.keys() if abs(self._positions[sid].amount) > 1e-6]

    @property
    def active_positions(self):
        return [self._positions[sid] for sid in self._positions.keys() if abs(self._positions[sid].amount) > 1e-6]

    def init_start_positions(self):

        if self._start_positions is not None:
            return

        self._start_positions = {
            position.sid: int(position.amount)
            for position in self.active_positions
        }

        print(f"start position init done !")

    def init_start_cash(self):

        if self._start_cash is not None:
            return

        self._start_cash = self._cash

        print(f"start cash init done !")

    def reset_start_positions(self):
        self._start_positions = None
    def reset_start_cash(self):
        self._start_cash = None

    def mark_to_market(self, data):

        if not self._positions or len(self._positions) == 0:
            return

        for sid, position in self._positions.items():

            if sid not in data:
                continue

            tick = data[sid]

            new_price = tick["last_px"]

            if new_price is None or new_price <= 0:
                continue

            if position.latest_price == new_price:
                continue

            position.update_field("latest_price", updated_value=new_price)

    def mark_to_market_backtest(self, data):

        if not self._positions or len(self._positions) == 0:
            return

        for sid, position in self._positions.items():

            _,new_price  = self.appcxt.help.get_current_price(sid)

            if new_price is None or new_price <= 0:
                print("invalid price skip sid: {}, price={}".format(sid, new_price))
                continue

            position.update_field("latest_price", updated_value=new_price)

    def init_cash(self, value):
        self._cash = float(value)

    def update_cash(self, amount):
        self._cash += float(amount)

    def close_positions(self, sids=None):
        """
        关闭指定持仓（或全部持仓）：
        - sids: str 或 list, 要关闭的持仓 sid；不传则关闭全部持仓
        """

        if not self._positions:
            return

        if sids is None:
            sids = list(self._positions.keys())
        elif isinstance(sids, str):
            sids = [sids]  # 单个 sid 转为列表

        print("")
        print("------ CLOSE POSITIONS START ------")

        for sid in sids:

            pos = self._positions.get(sid)

            if pos is None:
                print("skip missing position sid={}".format(sid))
                continue

            if pos.closed_at:
                continue


            # 1. 保存平仓前的资金和已实现收益
            released_capital = pos.capital_used
            realized_pnl = pos.realized_pnl

            # 2. 先关闭持仓（状态由 position 自己维护）
            pos.close_position()

            # 3. 释放占用资金，并结转已实现收益
            self.update_cash(released_capital + realized_pnl)
            self._realized_pnl += realized_pnl

            print("")
            print(f"[close position: sid={sid}, released_capital={released_capital}, "
                     f"realized_pnl={realized_pnl}, cash={self.cash:.2f}]")
            print("")

        print("------- CLOSE POSITIONS END ------")
        print("")

    def clean_reset_position(self):  # """带风控参数的增强版，重置所有持仓状态"""

        threshold = 0.001  # 考虑浮点精度误差的容忍阈值
        to_keep = {}

        for sid, pos in self._positions.items():

            pos.reset_pos_amount()

            if abs(pos.position_value) > threshold or pos.amount > 0:
                to_keep[sid] = pos
            else:
                print("removing zero-position: {} (value={:.2f})".format(sid, pos.position_value))

        self._positions = to_keep

        # 4. 一致性校验（仍然保留，但更合理）
        for pos in self._positions.values():
            assert pos.enable_amount == pos.amount, "enable_amount mismatch for {}".format(pos.sid)
            assert pos.today_amount == 0, "today_amount not reset for {}".format(pos.sid)

        print("CLEAN RESET COMPLETED")

        # print('')
        # print('output positions for checking before Cleaning & Reset')
        # self.output_positions()
        # print('')

    def _update_position_after_exrights(self, pos, exrights_row):
        """
        更新单个持仓 pos 的分红、配股、送股信息
        """
        amount = pos.amount
        capital_used = pos.capital_used

        # cash update
        cash_bonus = amount * exrights_row['bonus_ps']
        cash_paid_for_rationed = amount * exrights_row['rationed_ps'] * exrights_row['rationed_px']

        self.update_cash(cash_bonus - cash_paid_for_rationed)

        print(
            f"sid:{pos.sid} cash update: +{cash_bonus} (bonus) -{cash_paid_for_rationed} (rationed) = {self._cash}")

        # amount update
        rationed_amount = amount * exrights_row['rationed_ps']
        allotted_amount = amount * exrights_row['allotted_ps']

        add_amount = int(rationed_amount + allotted_amount)  # 取整预防小数股如仓，这里可能会将送股和配股量的和减少

        new_amount = amount + rationed_amount + allotted_amount

        new_avg_cost = (capital_used + cash_paid_for_rationed) / new_amount if new_amount > 0 else 0.0

        new_price = (pos.latest_price - exrights_row['bonus_ps']) / (
                    1 + exrights_row['allotted_ps'] + exrights_row['rationed_ps'])

        pos.update_field("latest_price", updated_value=new_price)
        pos.update_field("avg_cost", updated_value=new_avg_cost)
        pos.update_field("amount", updated_value=new_amount, increased_value=add_amount, increment=True)

        print(
            f"sid:{pos.sid} updated pos -> amount: {new_amount}, latest_price: {new_price}, avg_cost: {new_avg_cost}")

    def handle_splits_and_dividends(self, current_date):

        # print('')
        # print('checking & update div, allotted送股, rationed配股, bonus... beginning...')
        # print('')

        if not self._positions:
            print('')
            print('self._positions is None, no need to do splits_and_dividends.')
            print('')
            return

        # print('Current cash of sPortfolio before processing: {}'.format(self._cash))

        for sid in list(self._positions.keys()):  # 只快照 key
            pos = self._positions[sid]  # 每次从真实 dict 取对象

            sid_base_position = get_position(sid)
            # print("sid_base_position of sid:{}: {}".format(sid,sid_base_position))

            if sid_base_position is None or sid_base_position.amount is None or sid_base_position.amount == 0:
                print("No sid_base_position for sid: {}. Removing zeroing pos in self._positions.".format(sid))

                pos.update_field("amount", updated_value=0)
                pos.update_field("enable_amount", updated_value=0)
                pos.update_field("amount_ratio", updated_value=0)

                continue

            '''      
            print(f"Processing sid: {sid} current amount: {pos.amount}, latest_price: {pos.latest_price}, avg_cost: {pos.avg_cost}")            
            '''

            exrights_data = get_stock_exrights(sid, current_date)

            # print("sid:{} exrights_data: {}".format(sid, exrights_data))

            if exrights_data is not None and not exrights_data.empty:
                exrights_row = exrights_data.iloc[0]

                # print('\n')
                # self._update_position_after_exrights(pos, exrights_row)
                # print('\n')

            pos_amount = self._positions[sid].amount

            pos.update_field("enable_amount", updated_value=pos_amount)

            base_amt = sid_base_position.amount

            if base_amt == 0:
                pos.update_field("amount_ratio", updated_value=0)
            else:
                pos.update_field("amount_ratio", updated_value=(pos_amount / base_amt))

        print('handle splits_&_dividends completed. current cash of sPortfolio: {}'.format(self._cash))

    def fresh_field(self, name, value, notify=True):

        if name.startswith("__"):
            print("invalid field: {}".format(name))
            return

        internal_name = name if name.startswith("_") else "_" + name

        if not hasattr(self, internal_name):
            print("invalid field: {}".format(name))
            return

        old_value = getattr(self, internal_name)

        if old_value == value:
            return

        setattr(self, internal_name, value)

        self._updated_at = self._current_dt_func()

        if notify and name in self._important_attrs:
            print("")
            print("{:-^60}".format("attribute changed of sPortfolio"))
            print("field: {}".format(name))
            print("old: {} -> new: {}".format(old_value, value))

            self.notify_observers(
                event_type=EventType.ATTRIBUTE_CHANGED,
                data={
                    "attr": name,
                    "old": old_value,
                    "new": value
                }
            )

    def to_dict(self):

        return {
            "_version": 1,
            "strategy_name": self._strategy_name,
            "initial_capital": self._initial_capital,
            "cash": self._cash,
            "realized_pnl": self._realized_pnl,
            "positions_value": self.positions_value,
            "portfolio_value": self.portfolio_value,
            "capital_used": self.capital_used,
            "pnl": self.pnl,
            "start_date": self._start_date,
            "_file_name": self._file_name,
            "_file_path": str(self._file_path),
            "positions": {sid: p.to_dict() for sid, p in self._positions.items()},
            'start_positions': self._start_positions,
        }

    def get_sportfolio(self):
        return self.to_dict()

    def load_dict(self, d):

        self.fresh_field("strategy_name", d.get("strategy_name"), notify=False)
        self.fresh_field("initial_capital", d.get("initial_capital"), notify=False)
        self.fresh_field("cash", d.get("cash"), notify=False)
        self.fresh_field("start_date", d.get("start_date"), notify=False)
        self.fresh_field("realized_pnl", d.get("realized_pnl", 0.0), notify=False)

        file_name = d.get("_file_name")
        if file_name is not None:
            self.fresh_field("_file_name", file_name, notify=False)

        file_path = d.get("_file_path")
        if file_path:
            self.fresh_field("_file_path", Path(file_path), notify=False)

        self._positions = {}
        positions_data = d.get("positions", {})
        for sid, pos_dict in positions_data.items():
            self._positions[sid] = sPosition.from_dict(pos_dict, self._current_dt_func)

        self._start_positions = d.get('start_positions')

    def _restore_cash(self):

        total_capital_used = 0.0

        for sid, mpos in self._positions.items():

            if not mpos:
                continue

            amount = mpos.amount or 0
            avg_cost = mpos.avg_cost or 0
            total_capital_used += avg_cost * amount


        cash = self._initial_capital + self._realized_pnl - total_capital_used
        self.init_cash(cash)


        print("\n")
        print("updated portfolio data:")
        print("cash: {}".format(self._cash))
        print("positions value: {}".format(self.positions_value))
        print("pnl: {}".format(self.pnl))
        print("portfolio value: {}".format(self.portfolio_value))
        print("returns: {}".format(self.returns))
        print("initial capital: {}".format(self._initial_capital))
        print("strategy_name: {}".format(self.config.strategy_name))

    def restore_from_backup(self, context):

        portfolio_dict = context.pf.state_persistence.sportfolio

        if portfolio_dict is None:
            print("No portfolio data found.")
            return False

        self.load_dict(portfolio_dict)

        self._restore_cash()

        self._last_save_hash = None

        print("Portfolio restored successfully from persistence.")

        return True

    def custom_pf_built(self, all_positions_raw, custom_initial_built_list):

        current_dt = self._current_dt_func()
        # mPortfolio=context.pf

        if not all_positions_raw:
            print("context.portfolio.positions is a empty, can NOT custom context.pf list built.")

            return

        # 将 all_positions 的键转成统一的 ".SS"/".SZ" 格式
        all_positions = {
            standardize_sid(sid): pos
            for sid, pos in all_positions_raw.items()
        }

        # print('output portfolios details of all strategies:')
        # output_positions_of_all_strategies(all_positions)

        # print('\n')
        # print("custom_initial_built_list: {}".format(custom_initial_built_list))

        # 标准化 custom_initial_built_list
        normalized_built_list = {
            normalize_sid(sid): info
            for sid, info in custom_initial_built_list.items()
        }

        print("normalized_built_list: \n{}".format(normalized_built_list))

        # 删除不在 all_positions 的 context.pf 股票
        sids_to_remove = [
            sid
            for sid in self._positions
            if sid not in all_positions.keys()
        ]

        for sid in sids_to_remove:
            self._positions.pop(sid, None)  # safer deletion

        print('\n')
        print("sids_to_remove: {}".format(sids_to_remove))
        # print('\n')
        # print('output sPortfolio after stock_to_remove:')
        # output_Portfolio(self)

        print('self._positions:')
        print(self._positions)
        print('\n')

        for sid, pos in all_positions.items():
            # print("sid: {}, pos: {}".format(sid, pos))

            if sid not in normalized_built_list:
                continue  # 只处理 custom_initial_built_list 内的股票

            built_info = normalized_built_list[sid]
            target_amount = built_info['amount']
            base_amount = pos.amount if pos.amount else 0.0

            ratio = 0.0
            if base_amount > 0:
                ratio = float(target_amount) / float(base_amount)
                if ratio > 1.0:
                    ratio = 1.0

            # 创建或获取 position 对象
            mpos = self._positions.get(sid)

            if mpos is None:
                mpos = sPosition(
                    sid=sid,
                    symbol=ex_standardize_sid(sid),
                    current_dt_func=self._current_dt_func,
                )

                self._positions[sid] = mpos

            # =========================
            # ALL updates via update_field
            # =========================

            avg_cost = pos.cost_basis

            latest_price = pos.last_sale_price

            enable_amount = min(target_amount, int(pos.enable_amount * ratio))

            capital_used = avg_cost * target_amount

            position_value = latest_price * target_amount

            pnl = (latest_price - avg_cost) * target_amount

            mpos.update_field("strategy_name", updated_value=self.appcxt.config.strategy_name)
            mpos.update_field("name", updated_value=built_info.get("name"))
            mpos.update_field("business_type", updated_value=str(pos.business_type).upper())
            mpos.update_field("today_amount", updated_value=0)
            mpos.update_field("amount", updated_value=target_amount)
            mpos.update_field("amount_ratio", updated_value=ratio)
            mpos.update_field("latest_price", updated_value=latest_price)
            mpos.update_field("enable_amount", updated_value=enable_amount)
            mpos.update_field("avg_cost", updated_value=avg_cost)
            mpos.update_field("capital_used", updated_value=capital_used)

            # mpos.update_field("position_value", position_value)
            # mpos.update_field("pnl", pnl)

            if not mpos.created_at:
                mpos.update_field("created_at", updated_value=current_dt)

            print("-" * 50)

            print("original position for {}:".format(sid))
            print("name: {}".format(built_info.get('name')))
            print("amount: {}".format(pos.amount))
            print("enable_amount: {}".format(pos.enable_amount))
            print("cost_basis: {}".format(pos.cost_basis))
            print("last_sale_price: {}".format(pos.last_sale_price))
            print("market_value: {}".format(pos.last_sale_price * pos.amount))
            print("pnl: {}".format(pos.pnl))
            print("business_type: {}".format(pos.business_type))

            print('')

            print("rebuilt position for {}:".format(sid))

            print("strategy_name: {}".format(mpos.strategy_name))
            print("amount_ratio: {}".format(mpos.amount_ratio))
            print("amount: {}".format(mpos.amount))
            print("enable_amount: {}".format(mpos.enable_amount))
            print("latest_price: {}".format(mpos.latest_price))
            print("avg_cost: {}".format(mpos.avg_cost))
            print("capital_used: {}".format(mpos.capital_used))
            print("position_value: {}".format(mpos.position_value))
            print("pnl: {}".format(mpos.pnl))
            print("created_at: {}".format(mpos.created_at))

            print("-" * 50)

        self._restore_cash()

    def output_positions(self):

        if not self.active_positions:
            print("No active positions available.")
            return

        for position in self.active_positions:
            sid = position.sid
            position_dict = position.to_dict()  # 将 sPosition 转为字典

            print('')
            print("Position of {}:".format(sid))

            for key, value in position_dict.items():
                print("  {}: {}".format(key, value))
            print('')
