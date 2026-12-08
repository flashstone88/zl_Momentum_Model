class TradeReconciler:

    def __init__(self, context):

        self.context = context


    def reconcile_trade_positions(self):

        all_trades = get_trades()
        synced_trades = self.context.pf.strade.synced_trades

        self._reconcile_trade_data(synced_trades, all_trades)
        self._reconcile_trade_positions(all_trades)
        self._reconcile_trade_cash(all_trades)

    def _reconcile_trade_data(self, synced_trades, all_trades):


        synced_trades_ids = set(synced_trades)
        all_trades_ids = set(all_trades)

        missing_trade_ids = all_trades_ids - synced_trades_ids
        extra_trade_ids = synced_trades_ids - all_trades_ids

        log.info('')
        log.info('========== Trade Data Reconcile ==========')

        if not missing_trade_ids and not extra_trade_ids:
            log.info(f'TRADE RECONCILE OK: total={len(all_trades_ids)}')
        else:
            for trade_id in sorted(missing_trade_ids):
                log.error(f'TRADE MISSING IN SYNCED: trade_id={trade_id}')

            for trade_id in sorted(extra_trade_ids):
                log.error(f'TRADE EXTRA IN SYNCED: trade_id={trade_id}')


        for trade_id in sorted(synced_trades_ids & all_trades_ids):

            synced_record = TradeRecord(synced_trades[trade_id])
            actual_record = TradeRecord(all_trades[trade_id])

            if (synced_record.sid != actual_record.sid
                    or synced_record.sellrrbuy != actual_record.sellrrbuy
                    or int(synced_record.filled) != int(actual_record.filled)
                    or abs(synced_record.deal_price - actual_record.deal_price) > 1e-6):

                log.error(
                    f'TRADE DATA MISMATCH: trade_id={trade_id}, '
                    f'synced_sid={synced_record.sid}, actual_sid={actual_record.sid}, '
                    f'synced_action={synced_record.sellrrbuy}, actual_action={actual_record.sellrrbuy}, '
                    f'synced_filled={synced_record.filled}, actual_filled={actual_record.filled}, '
                    f'synced_price={synced_record.deal_price}, actual_price={actual_record.deal_price}'
                )




    def _reconcile_trade_positions(self, all_trades):

        trade_position_changes = {}

        action_map = {'BUY': 'BUY', '买': 'BUY', 'SELL': 'SELL', '卖': 'SELL'}

        for key, info in all_trades.items():
            record = TradeRecord(info)
            action = action_map.get(record.sellrrbuy)

            if action is None:
                log.warning(f"Unknown trade action: {record.sellrrbuy}, trade_id: {record.trade_id}, skip")
                continue

            sid = record.sid
            filled = int(record.filled)

            if filled <= 0:
                log.warning(f"Invalid trade filled: sid={sid}, trade_id={record.trade_id}, filled={filled}")
                continue

            if sid not in trade_position_changes:
                trade_position_changes[sid] = {'buy': 0, 'sell': 0, 'net': 0}

            if action == 'BUY':
                trade_position_changes[sid]['buy'] += filled
                trade_position_changes[sid]['net'] += filled
            else:
                trade_position_changes[sid]['sell'] += filled
                trade_position_changes[sid]['net'] -= filled

        start_positions = self.context.pf.start_positions
        end_positions = {
            position.sid: int(position.amount)
            for position in self.context.pf.active_positions
        }

        all_sids = set(trade_position_changes) | set(start_positions) | set(end_positions)

        log.info('')
        log.info('========== Trade / Position Reconcile ==========')

        for sid in sorted(all_sids):
            trade_info = trade_position_changes.get(sid, {'buy': 0, 'sell': 0, 'net': 0})
            start_amount = int(start_positions.get(sid, 0))
            expected_amount = start_amount + trade_info['net']
            actual_amount = int(end_positions.get(sid, 0))

            difference = actual_amount - expected_amount

            if difference == 0:
                log.info(
                    f'POSITION RECONCILE OK: sid={sid}, start={start_amount}, '
                    f'buy={trade_info["buy"]}, sell={trade_info["sell"]}, '
                    f'expected={expected_amount}, actual={actual_amount}'
                )
                continue

            log.error(
                f'POSITION RECONCILE ERROR: sid={sid}, start={start_amount}, '
                f'buy={trade_info["buy"]}, sell={trade_info["sell"]}, '
                f'expected={expected_amount}, actual={actual_amount}, difference={difference}'
            )

        log.info('================================================')



    def _reconcile_trade_cash(self, all_trades):

        pf = self.context.pf
        action_map = {'BUY': 'BUY', '买': 'BUY', 'SELL': 'SELL', '卖': 'SELL'}

        trade_group_by_order_id = {}

        cash_change = 0.0

        for trade_id, info in all_trades.items():

            record = TradeRecord(info)
            action = action_map.get(record.sellrrbuy)

            if action is None:
                continue

            filled = int(record.filled)
            if filled <= 0:
                continue

            order_id = record.order_id

            deal_value = record.deal_price * filled

            if order_id not in trade_group_by_order_id:

                trade_group_by_order_id[order_id] = {
                    'sid': record.sid,
                    'action': action,
                    'deal_values': 0.0,
                    'filled': 0,
                }

            trade_group_by_order_id[order_id]['deal_values'] += deal_value
            trade_group_by_order_id[order_id]['filled'] += filled



        for order_id, trade_info in trade_group_by_order_id.items():

            sid = trade_info['sid']
            action = trade_info['action']
            deal_values = trade_info['deal_values']

            pos = pf.positions.get(sid)
            if pos is None:
                log.warning(f"Position not found: sid={sid}, order_id={order_id}")
                continue

            commission = max(deal_values * self.context.config.commission_ratio, 5.0)

            tax = deal_values * self.context.config.tax_ratio if action == 'SELL' else 0.0

            transfer_fee = 0.0

            pos.update_field('commission_paid',increased_value=commission,increment=True)
            pos.update_field('tax_paid',increased_value=tax, increment=True)
            pos.update_field('transfer_fee_paid',increased_value=transfer_fee,increment=True)

            trade_fee = commission + tax + transfer_fee

            if action == 'BUY':
                cash_change -= deal_values + trade_fee
            else:
                cash_change += deal_values - trade_fee

            log.info(
                f"TRADE FEE: order_id={order_id}, sid={sid}, action={action}, "
                f"deal_values={deal_values:.2f}, commission={commission:.2f}, "
                f"tax={tax:.2f}, transfer_fee={transfer_fee:.2f}, trade_fee={trade_fee:.2f}"
            )

        pf_start_cash = pf.start_cash
        pf_cash = pf.cash
        expected_cash = pf_start_cash + cash_change
        difference = pf_cash - expected_cash

        log.info('')
        log.info('========== Trade / Cash Reconcile ==========')

        log.info(
            f'CASH RECONCILE: pf_start_cash={pf_start_cash:.2f}, pf_cash={pf_cash:.2f}, '
            f'cash_change={cash_change:.2f}, expected_cash={expected_cash:.2f}, difference={difference:.2f}'
        )


        log.info('=============================================')

        # office_portfolio_cash = self.context.portfolio.cash
        # if abs(difference) > 1e-6:
        #     log.info(f'Cash diffenence . please balancd it manually !')
