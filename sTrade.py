

class sTrade(Observable):

    def __init__(self, context):

        super().__init__()

        self._context = context

        self._config = context.config

        self._current_dt_func = lambda: self.context.blotter.current_dt

        self._all_trades = {}        # 策略运行期间全部成交
        self._today_trades = {}      # 当前交易日全部成交
        self._synced_trades = {}


        log.info("")
        log.info("Initializing s_Trade...")

        state_persistence = self.context.pf.state_persistence

        # 如果持久话记录中有数据，直接读取数据恢复
        all_trades = state_persistence.all_trades
        if all_trades:
            self._all_trades = all_trades
            log.info(f"restore all trades from persistence: {all_trades}")


    @property
    def context(self):
        return self._context


    @property
    def config(self):
        return self._config

    @property
    def all_trades(self):
        return self._all_trades

    @property
    def today_trades(self):
        return self._today_trades


    @property
    def synced_trades(self):
        return self._synced_trades


    def _sync_unsynced_trades_to_sportfolio (self, unsynced_trades):

        log.info(f'Received unsynced_trades dict:')

        self._output_trade_lists(unsynced_trades)

        # action_buy = {'BUY': 'BUY', '买': 'BUY'}
        # action_sell = {'SELL': 'SELL', '卖': 'SELL'}

        action_map = {'BUY': 'BUY', '买': 'BUY', 'SELL': 'SELL', '卖': 'SELL'}


        for key, info in unsynced_trades.items():

            log.info('')
            log.info('接收到 unsynced trade-record:')

            # record = TradeRecord(**info)
            record = TradeRecord(info)

            log.info('')
            log.info('unsynced trade record:')
            log.info(record)

            assert record.filled > 0, "交易数量必须为正"
            assert record.deal_price > 0, "交易价格必须为正"
            # assert not record.updated_to_portfolio , "updated_to_portfolio==False"

            log.info('')
            log.info(f"unsynced trade record.sellrrbuy: {record.sellrrbuy}, sid: {record.sid}, "
                     f"trade_id: {record.trade_id}, filled: {record.filled}, updated_to_portfolio: {record.updated_to_portfolio}")
            log.info("")


            action = action_map.get(record.sellrrbuy, None)

            log.info('')
            log.info(f'sync trade- action:{action}:')


            if action is None:
                log.info(f"sync trade- Unknown action: {record.sellrrbuy}, skip")
                continue


            deal_value, fees, trade_cost = self._calc_trade_cost(record)

            self._output_trade_info(action, deal_value, fees, trade_cost)

            if record.sid in self.context.pf.positions:

                pos= self.context.pf.positions[record.sid]
                self._update_position(pos, record, trade_cost, action)

            else:
                self._open_new_position(record, trade_cost, action)


            if key not in self._synced_trades:

                info['updated_to_portfolio'] = True
                self._synced_trades[key] = info

                log.info(f"Added trade to synced_trades: {key},trade record details:{info}")



    def _calc_trade_cost(self, record):

        deal_value = record.deal_price * record.filled
        commission = abs(record.commission_paid)
        tax = abs(record.tax_paid)
        fees = commission + tax

        trade_cost = deal_value + fees

        return deal_value, fees, trade_cost


    def _output_trade_info(self, action, deal_value, fees, trade_cost):

        log.info(f" sync trade {action}_deal_value: {deal_value:.2f}, "
                 f"{action}_fee (佣金+税): {fees:.2f}, {action}_cost (不含佣税过户): {trade_cost:.2f}")



    def _update_position(self, pos, record, trade_cost, action):

        if action in ['BUY', '买']:
            self._update_position_buy(pos, record, trade_cost)

        elif action in ['SELL', '卖']:
            self._update_position_sell(pos, record, trade_cost)



    # execute trade  (类成员函数)
    def _update_position_buy(self, pos, record, trade_cost):

        add_commission_paid = abs(record.commission_paid)   #输入为0.0值，故为0值
        add_tax_paid = abs(record.tax_paid)            #输入为0.0值，故为0值

        prev_amount = pos.amount
        prev_capital_used = pos.capital_used

        add_capital_used = trade_cost

        add_amount = record.filled
        new_amount = prev_amount + add_amount

        # 防护：如果 new_amount == 0 （理论上不会发生，因为 record.filled>0），避免除零
        if new_amount > 0:
            new_avg_cost = (prev_capital_used + trade_cost) / (prev_amount + add_amount)
        else:
            new_avg_cost = record.deal_price

        add_today_amount = record.filled
        # capital_used = total_capital_used

        log.info("[Update-positons] amount: {} -> {}, avg_cost set to: {:.6f}, "
                 "capital_used set to: {:.2f}".format(prev_amount, new_amount, new_avg_cost, prev_capital_used + add_capital_used))

        self.context.pf.update_cash(-(trade_cost + add_commission_paid + add_tax_paid))
        log.info(f"[update-positons] --self.context.pf.cash: {self.context.pf.cash:.2f}")

        pos.update_field("latest_price", updated_value=record.deal_price)
        pos.update_field("avg_cost", updated_value=new_avg_cost)
        pos.update_field("commission_paid", increased_value=add_commission_paid, increment=True)
        pos.update_field("tax_paid", increased_value=add_tax_paid, increment=True)
        pos.update_field("capital_used", increased_value=add_capital_used, increment=True)
        pos.update_field("amount", increased_value=add_amount, increment=True)
        pos.update_field("today_amount", increased_value=add_today_amount, increment=True)

        # execute trade  (类成员函数)


    def _update_position_sell(self, pos, record, trade_cost):

        add_commission_paid = abs(record.commission_paid)  #输入为0.0值，故为0值
        add_tax_paid = abs(record.tax_paid)            #输入为0.0值，故为0值

        if record.filled > pos.enable_amount:
            raise ValueError("可用仓位不足")

        if record.filled > pos.enable_amount:

            raise ValueError(
                "❌ 程序退出：执行卖出更新发现可用仓位不足\n"
                "record.filled = {}\n"
                "pos.enable_amount = {}\n"
                "pos.amount = {}\n"
                "sid = {}\n"
                .format(record.filled, pos.enable_amount, pos.amount, pos.sid)
            )

        sell_deal_value = record.deal_price * record.filled  # record.market_value

        sell_fees = add_commission_paid + add_tax_paid
        sell_cost = sell_deal_value + sell_fees

        log.info("sell_deal_value: {:.2f},sell_fee (佣金+税): {:.2f}, "
                 "sell_cost (含佣金+税): {:.2f}".format(sell_deal_value, sell_fees, sell_cost))

        cost_released = pos.avg_cost * record.filled
        prev_capital_used = pos.capital_used
        add_capital_used = -cost_released
        pre_amount = pos.amount

        realized_pnl = (record.deal_price - pos.avg_cost) * record.filled - sell_fees

        log.info('[sync trade SELL] add_realized_pnl: {:.2f}'.format(realized_pnl))

        add_amount = -record.filled
        add_enable_amount = -record.filled
        add_today_amount = -record.filled

        self.context.pf.update_cash(trade_cost - sell_fees)
        log.info(f"[sync trade-update-positons] ++ self.context.pf.cash: {self.context.pf.cash:.2f}")


        pos.update_field("latest_price", updated_value=record.deal_price)
        pos.update_field("commission_paid", increased_value=add_commission_paid, increment=True)
        pos.update_field("tax_paid", increased_value=add_tax_paid, increment=True)
        pos.update_field("capital_used", increased_value=add_capital_used, increment=True)
        pos.update_field("amount", increased_value=add_amount, increment=True)
        pos.update_field("enable_amount", increased_value=add_enable_amount, increment=True)
        pos.update_field("today_amount", increased_value=add_today_amount, increment=True)
        pos.update_field("realized_pnl", increased_value=realized_pnl, increment=True)

        if pos.amount <= 0:
            self.context.pf.close_positions([pos.sid])

            # execute trade  (类成员函数)


    def _open_new_position(self, record, total_cost, action):

        # only BUY action can open a new position

        if action not in ['BUY', '买']:
            return

        avg_cost = total_cost / record.filled
        capital_used = total_cost

        self.context.pf.update_cash(-total_cost)  # 这里没有包括commission+tax和过户费等，输入值就是0.0
        log.info(f"[sync trade-update-positons] --self.context.pf.cash: {self.context.pf.cash:.2f}")

        pos = sPosition.create(record, self._current_dt_func, total_cost)

        log.info('')
        log.info('[sync trade]  pos:')
        log.info(pos)

        self.context.pf.positions[record.sid] = pos

        log.info("[sync trade] 新建持仓: {}".format(record.sid))
        log.info(self.context.pf.positions[record.sid])
        log.info('')




    def portfolio_update_under_trades_info(self, order_id, contract, filled_qty):

        log.info('')
        log.info('You are at updating positions under_trades_info ....:')
        log.info('------------------------------------------------------------')

        all_trades_info = get_trades()
        self._output_trade_lists(all_trades_info)

        trades_info = self._extract_trades_by_order_id(all_trades_info, order_id)

        unsynced_trades = self._get_unsynced_trades_dict(trades_info)

        log.info('\n')
        log.info("un synced_trades:")
        self._output_trade_lists(unsynced_trades)

        self._sync_unsynced_trades_to_sportfolio(unsynced_trades)

        log.info('')
        log.info(f"portfolio update under_trades_info -{contract}-{order_id}-{filled_qty}")

        log.info('\n')
        output_Portfolio(self)
        log.info('\n')



    def _extract_trades_by_order_id(self, all_trades_info, order_id):

        trade_list = all_trades_info[order_id] if order_id in all_trades_info else []
        return {order_id: trade_list}



    def _get_unsynced_trades_dict(self, trades_info):

        unsynced_trades_dict = {}

        for trade_id, trade_list in trades_info.items():

            for trade in trade_list:

                deal_no = trade[0]  # 交易号
                entrust_no = trade[1]  # 委托号
                symbol = trade[2]  # 股票代码 -格式'XSHG'
                sellrrbuy = trade[3]  # 买/卖
                filled = trade[4]  # 成交量
                deal_price = trade[5]  # 成交价格
                deal_value = trade[6]  # 成交金额
                # deal_time = trade[7]  # 成交时间

                deal_time = datetime.strptime(trade[7], "%Y-%m-%d %H:%M:%S")
                trade_date = deal_time.date()

                sid = normalize_sid(symbol)  # 自己添加 # 'XSHG'-->'SS'
                updated_to_portfolio = False  # 自己添加

                commission_ratio = self.config.commission_ratio
                tax_ratio = self.config.tax_ratio
                commission_paid = 0.0 # max(5, deal_value * commission_ratio)--盘后统一结算
                tax_paid = 0.0 # deal_value * tax_ratio--盘后统一结算
                strategy_name = self.config.strategy_name
                name = get_stock_name(sid)[sid]

                key = (trade_id, deal_no)

                trade_record = {

                    'trade_id': trade_id,
                    'deal_no': deal_no,
                    'entrust_no': entrust_no,
                    'sid': sid,
                    'symbol': symbol,
                    'name': name,
                    'sellrrbuy': sellrrbuy,
                    'filled': filled,
                    'deal_price': deal_price,
                    'deal_value': deal_value,
                    'commission_ratio': commission_ratio,
                    'tax_ratio': tax_ratio,
                    'commission_paid': commission_paid,
                    'tax_paid': tax_paid,
                    'deal_time': deal_time,
                    'trade_date': trade_date,
                    'strategy_name': strategy_name,
                    'updated_to_portfolio': updated_to_portfolio  # 是否mPortfolio execute trade更新的标志

                }

                self._today_trades[key] = trade_record
                self._append_to_all_trades(key, trade_record)

                if key in self._synced_trades:

                    log.info(f"trade-record already processed: trade_id={trade_id} deal_no={deal_no} "
                             f"entrust_no={entrust_no} sid={sid} symbol={symbol}")

                    continue

                unsynced_trades_dict[key] = trade_record


        return unsynced_trades_dict




    def _append_to_all_trades(self, key, trade_record):

        trade_date = trade_record['trade_date']

        if trade_date not in self._all_trades:
            self._all_trades[trade_date] = {}

        self._all_trades[trade_date][key] = trade_record



    def _output_trade_lists(self ,process_lists):

        if not process_lists:
            log.info("No valid data to input in output trade_lists to execute.")
            return

        for key, record in process_lists.items():

            values = []

            if isinstance(record, dict):                           # record 是 dict
                iterable = record.values()
            elif isinstance(record, (list, tuple)):                # record 是 list / tuple
                iterable = record
            else:                                                   # 兜底保护
                iterable = [record]

            for v in iterable:
                if isinstance(v, str):
                    values.append("'{}'".format(v))
                else:
                    values.append(str(v))

            log.info("{0}, ({1})".format(key, ", ".join(values)))

        log.info('')




