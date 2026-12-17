
'''
要自动获取 SimulationBlotter 生成的 Transaction，我建议先走 Zipline 已经提供的 Ledger 成交记录接口，
不要自己调用 SimulationBlotter.get_transactions()。

原因是：get_transactions() 不只是读取成交记录，它本身会执行撮合、更新订单状态。如果我们在策略回调中再次调用，
可能导致重复撮合或破坏 Zipline 的正常执行流程。

Zipline 提供了两个关键接口：
- SimulationBlotter.get_transactions(bar_data)：内部撮合入口，生成成交记录。
- Ledger.transactions(dt=None)：读取已经处理的成交记录。
其中第二个更适合我们现在的自动同步需求。
Zipline Reloaded 3.2.1+1


这里需要区分一个时间问题：Zipline 的标准执行顺序是先执行 handle_data()，然后才对订单进行撮合。
因此，当前 handle_data() 提交的订单，通常要到下一次 handle_data() 才能读取到本次撮合结果。

我建议采用一个可靠的方案：继承 SimulationBlotter，只拦截它已经生成的 Transaction，不改变 Zipline 原有撮合逻辑。
'''



from zipline.finance.blotter import SimulationBlotter


class CaptureSimulationBlotter(SimulationBlotter):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.new_transactions = []

    def get_transactions(self, bar_data):

        transactions, commissions, closed_orders = super().get_transactions(bar_data)

        self.new_transactions.extend(transactions)

        return transactions, commissions, closed_orders

    def pop_transactions(self):

        transactions = self.new_transactions
        self.new_transactions = []

        return transactions

    transactions = context.metrics_tracker._ledger.transactions()

    for transaction in transactions:
        print(
            f"sid: {transaction['sid']}, "
            f"amount: {transaction['amount']}, "
            f"price: {transaction['price']}, "
            f"dt: {transaction['dt']}, "
            f"order_id: {transaction['order_id']}"
        )