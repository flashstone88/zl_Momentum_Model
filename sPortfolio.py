from pprint import pprint
from pathlib import Path
from zipline.api import order, order_target_percent, get_order,get_open_orders,cancel_order

class sPortfolio:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt

        print(f"\nInitializing s Portfolio...")

        self._positions = {}
        self._start_positions = {}
        self._start_cash = None

        self._realized_pnl = 0.0

        self._important_attrs =[]

        self.init_positions()

        print("sPortfolio initialized done")
        print(f"strategy_name={self.appcxt.config.strategy_name}")
        print(f"initial_capital={self.appcxt.config.initial_capital}")
        print(f"self._cash={self._cash}")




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



    def on_trade_executed(self, event_type, data_dict):

        if event_type != self.appcxt.event_type.TRADE_EXECUTED:
            return

        if not data_dict:
            return

        sid = data_dict['sid']
        print("")
        print("[sPortfolio] Received TRADE_EXECUTED event")

        print(f"sid: {data_dict['sid']}")
        print(f"amount: {data_dict['amount']}")
        print(f"price: {data_dict['price']}")
        print(f"dt: {data_dict['dt']}")
        print(f"order_id: {data_dict['order_id']}")
        print(f"commission: {data_dict['commission']}")



        self.update_positions(data_dict)



    def on_price_updated(self, event_type,data_dict):

        if event_type != self.appcxt.event_type.PRICE_UPDATED:
            return

        sid = data_dict["sid"]
        new_price = data_dict["new_price"]

        position = self._positions.get(sid)

        if not position:
            return

        position.update_field("latest_price", updated_value=new_price)


    def init_positions(self):

        restored = self.restore_from_backup(self.context)

        if not restored:
            self.init_cash(self.appcxt.config.initial_capital)

        all_positions_raw = self.context.portfolio.positions

        self.custom_pf_built(
            all_positions_raw,
            self.appcxt.config.custom_initial_built_list
        )

        self._restore_cash()

        self.init_start_positions()
        self.init_start_cash()




    def get_cash(self):

        if self._start_cash is not None:
            return

        self._start_cash = self._cash


    def init_cash(self, value):
        self._cash = float(value)


    def update_cash(self, amount):
        self._cash += float(amount)

    def reset_start_cash(self):
        self._start_cash = None


    def reset_start_positions(self):
        self._start_positions = None


    def get_positions(self):

        if self._start_positions is not None:
            return

        self._start_positions = {
            position.sid: int(position.amount)
            for position in self.active_positions
        }

    def update_positions(self, data_dict):


        sid = data_dict['sid']
        # amount = data_dict['amount']
        # price = data_dict['price']
        # dt = data_dict['dt']
        # order_id = data_dict['order_id']
        # commission = data_dict['commission']

        if sid not in self._positions:
            self._open_sid_position(data_dict)
            return

        pos = self._positions[sid]

        self._update_sid_position(pos, data_dict)



    def _open_sid_position(self, data_dict):

        deal_value,commission,tax,transfer = self._calc_trade_cost(data_dict)

        fees = commission + tax + transfer
        trade_cost = deal_value + fees

        sid = data_dict['sid']

        print(f"[open new pos] self._cash before update: {self._cash:.2f}, total_cost={trade_cost:.2f}")

        self.update_cash(-trade_cost)

        print(f"[open new pos] self_cash after update: {self._cash:.2f}")

        pos = self.appcxt.sPositions.create(
            data_dict=data_dict,
            deal_value=deal_value,
            commission=commission,
            tax=tax,
            transfer=transfer,
        )

        print(f"\n[open new pos] pos is going to be created for: {sid}:")
        pprint(pos.to_dict(), sort_dicts=False)

        self._positions[sid] = pos



    def _update_sid_position(self, pos, data_dict):


        deal_value,commission,tax,transfer = self._calc_trade_cost(data_dict)

        fees = commission + tax + transfer
        trade_cost = deal_value + fees

        add_commission_paid = commission
        add_tax_paid = tax
        add_transfer_paid = transfer

        prev_amount = pos.amount
        prev_capital_used = pos.capital_used
        add_amount = data_dict['amount']

        add_capital_used = trade_cost
        add_enable_amount = 0
        realized_pnl = 0

        if add_amount < 0:

            if abs(add_amount) > abs(pos.enable_amount):
                raise ValueError(f"Insufficient position: filled={add_amount}, "
                                 f"enable_amount={pos.enable_amount}, amount={pos.amount}, sid={pos.sid}")

            cost_released = pos.avg_cost * abs(add_amount)
            add_capital_used = -cost_released
            add_enable_amount = add_amount
            realized_pnl = (data_dict['price'] - pos.avg_cost) * abs(add_amount) - fees

            print(f"[update position] realized_pnl: {realized_pnl:.2f}")


        new_amount = prev_amount + add_amount

        if new_amount > 0:
            if add_amount > 0:
                new_avg_cost = (prev_capital_used + trade_cost) / new_amount
            else:
                new_avg_cost = pos.avg_cost
        else:
            new_avg_cost = 0.0



        add_today_amount = add_amount


        print(f"[update position] amount: {prev_amount} -> {new_amount}, new_avg_cost: {new_avg_cost:.6f}, "
                 f"capital_used updated: {prev_capital_used + add_capital_used:.2f}")

        print(f"[update position] self. _cash before update: {self._cash:.2f}")

        cash_change = -trade_cost #deal_value + add_commission_paid + add_tax_paid + add_transfer_paid

        print(f"[update position] cash deduction details: deal_value={deal_value:.2f}, "
                 f"add_commission_paid={add_commission_paid:.2f}, add_tax_paid={add_tax_paid:.2f}, "
                 f"add_transfer_paid={add_transfer_paid:.2f},cash change={cash_change:.2f}")

        self.update_cash(cash_change) # 这里不再区分买卖，以实际计算数值的正负更新cash

        print(f"[update position] self._  cash after update: {self._cash:.2f}")

        pos.update_field("latest_price", updated_value=data_dict['price'])
        pos.update_field("avg_cost", updated_value=new_avg_cost)
        pos.update_field("commission_paid", increased_value=add_commission_paid, increment=True)
        pos.update_field("tax_paid", increased_value=add_tax_paid, increment=True)
        pos.update_field("transfer_paid", increased_value=add_transfer_paid, increment=True)
        pos.update_field("capital_used", increased_value=add_capital_used, increment=True)
        pos.update_field("amount", increased_value=add_amount, increment=True)
        pos.update_field("today_amount", increased_value=add_today_amount, increment=True)
        pos.update_field("enable_amount", increased_value=add_enable_amount, increment=True)
        pos.update_field("realized_pnl", increased_value=realized_pnl, increment=True)

        # execute trade  (类成员函数)



    def _calc_trade_cost(self, data_dict):

        sid = data_dict['sid']
        amount = data_dict['amount']
        price = data_dict['price']
        dt = data_dict['dt']
        order_id = data_dict['order_id']

        commission = data_dict['commission']
        # tax = data_dict.get('tax')
        # transfer = data_dict.get('transfer')

        if commission is None:
            commission = 0.0

        deal_value = price * amount  #如何amount负数表示卖出，成交金额也是负数

        commission = abs(commission)

        tax = commission
        transfer = commission

        # fees = commission + tax + transfer
        # trade_cost = deal_value + fees

        return deal_value,commission,tax,transfer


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
        print("------ Close Positons Start ------")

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

            print(f"\n[close position: sid={sid}, released_capital={released_capital}, "
                     f"realized_pnl={realized_pnl}, cash={self.cash:.2f}]\n")


        print(f"\n------- Close Positions End ------\n")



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

        print(f"\n{self.context.blotter.current_dt}, Clean & Reset Done")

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
            print(f"invalid field: {name}")
            return

        internal_name = name if name.startswith("_") else "_" + name

        if not hasattr(self, internal_name):
            print(f"invalid field: {name}")
            return

        old_value = getattr(self, internal_name)

        if old_value == value:
            return

        setattr(self, internal_name, value)

        self._updated_at = self.appcxt.context.current_dt()

        if notify and name in self._important_attrs:

            print(f"\n{'attribute changed of sPortfolio':-^60}")
            print(f"field: {name}")
            print(f"old value: {old_value} -> new value: {value}")

            self.appcxt.observable.notify_observers(
                event_type=self.appcxt.event_type.ATTRIBUTE_CHANGED,
                data_dict={
                    "attr": name,
                    "old value": old_value,
                    "new value": value
                }
            )


    def get_sportfolio(self):
        return self.to_dict()

    def to_dict(self):

        return {
            "_version": 1,
            "strategy_name": self.appcxt.config.strategy_name,
            "initial_capital": self.appcxt.config.initial_capital,
            "cash": self._cash,
            "realized_pnl": self._realized_pnl,
            "positions_value": self.positions_value,
            "portfolio_value": self.portfolio_value,
            "capital_used": self.capital_used,
            "pnl": self.pnl,
            "start_date": self.appcxt.config.start_date,
            "_file_name": self.appcxt.config.file_name,
            "_file_path": str(self.appcxt.config.file_path),
            "positions": {sid: p.to_dict() for sid, p in self._positions.items()},
            'start_positions': self._start_positions,
        }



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
            self._positions[sid] = self.appcxt.sPositions.from_dict(pos_dict)

        self._start_positions = d.get('start_positions')


    def _restore_cash(self):

        total_capital_used = 0.0

        for sid, mpos in self._positions.items():

            if not mpos:
                continue

            amount = mpos.amount or 0
            avg_cost = mpos.avg_cost or 0
            total_capital_used += avg_cost * amount


        cash = self.appcxt.config.initial_capital + self._realized_pnl - total_capital_used
        self.init_cash(cash)

        print("\n")
        print("updated portfolio data:")
        print(f"cash: {self._cash}")
        print(f"positions value: {self.positions_value}")
        print(f"pnl: {self.pnl}")
        print(f"portfolio value: {self.portfolio_value}")
        print(f"returns: {self.returns}")
        print(f"initial capital: {self.appcxt.config.initial_capital}")
        print(f"strategy_name: {self.appcxt.config.strategy_name}")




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

        current_dt = self.context.blotter.current_dt
        # mPortfolio=context.pf

        if not all_positions_raw:
            print("context.portfolio.positions is a empty, can NOT custom context.pf list built.")

            return

        # 将 all_positions 的键转成统一的 ".SS"/".SZ" 格式
        all_positions = {
            self.appcxt.helper.standardize_sid(sid): pos
            for sid, pos in all_positions_raw.items()
        }

        # print('output portfolios details of all strategies:')
        # output_positions_of_all_strategies(all_positions)

        # print('\n')
        # print("custom_initial_built_list: {}".format(custom_initial_built_list))

        # 标准化 custom_initial_built_list
        normalized_built_list = {
            self.appcxt.helper.standardize_sid(sid): info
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
                mpos = self.appcxt.sPositions(
                    sid=sid,
                    symbol=self.appcxt.helper.ex_standardize_sid(sid),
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

        print(f"Total Strategy positions: {len(self._positions)}")
        print(f"Active Strategy positions: {len(self.active_positions)}")

        for sid, pos in self._positions.items():
            print(f"sid: {sid}, amount: {pos.amount}")

        if not self.active_positions:
            print("No active stragety positions available.")
            return

        for position in self.active_positions:
            sid = position.sid
            position_dict = position.to_dict()  # 将 sPosition 转为字典

            print('')
            print("Strategy Position of {}:".format(sid))

            for key, value in position_dict.items():
                print("  {}: {}".format(key, value))
            print('')



    def output_compare_positions(self):

        zipline_positions = self.context.portfolio.positions

        strategy_positions = {
            pos.sid.symbol if not isinstance(pos.sid, str) else pos.sid: pos
            for pos in self._positions.values()
        }

        zipline_position_dict = {
            sid.symbol: position
            for sid, position in zipline_positions.items()
        }

        all_sids = sorted(set(strategy_positions) | set(zipline_position_dict))

        print("")
        print("=" * 150)
        print("Strategy Positions vs Zipline Positions")
        print("=" * 150)

        print(f"Strategy total positions: {len(self._positions)}")
        print(f"Strategy active positions: {len(self.active_positions)}")
        print(f"Zipline total positions: {len(zipline_positions)}")
        print("-" * 150)

        print(
            f"{'SID':<14}"
            f"{'Strategy Amount':>16}"
            f"{'Zipline Amount':>16}"
            f"{'Amount Diff':>14}"
            f"{'S L.Price':>16}"
            f"{'ZL LS.Price':>16}"
            f"{'Price Diff':>14}"
            f"{'S avtcost':>16}"
            f"{'ZL.costbasis Cost':>16}"
            f"{'Cost Diff':>14}"
            f"{'Status':>12}"
        )
        print("-" * 150)

        for sid in all_sids:

            strategy_position = strategy_positions.get(sid)
            zipline_position = zipline_position_dict.get(sid)

            strategy_amount = strategy_position.amount if strategy_position else 0
            zipline_amount = zipline_position.amount if zipline_position else 0

            strategy_price = strategy_position.latest_price if strategy_position else 0
            zipline_price = zipline_position.last_sale_price if zipline_position else 0

            strategy_cost = strategy_position.avg_cost if strategy_position else 0
            zipline_cost = zipline_position.cost_basis if zipline_position else 0

            amount_diff = strategy_amount - zipline_amount
            price_diff = strategy_price - zipline_price
            cost_diff = strategy_cost - zipline_cost

            status = "MATCH" if (
                amount_diff == 0
                and abs(price_diff) < 1e-6
                and abs(cost_diff) < 1e-6
            ) else "MISMATCH"

            print(
                f"{sid:<14}"
                f"{strategy_amount:>16,.0f}"
                f"{zipline_amount:>16,.0f}"
                f"{amount_diff:>14,.0f}"
                f"{strategy_price:>16,.3f}"
                f"{zipline_price:>16,.3f}"
                f"{price_diff:>14,.3f}"
                f"{strategy_cost:>16,.3f}"
                f"{zipline_cost:>16,.3f}"
                f"{cost_diff:>14,.3f}"
                f"{status:>12}"
            )

        print("=" * 150)