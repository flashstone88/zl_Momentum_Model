import zipline
import pandas as pd

from zipline.api import (
    order_target_percent,
    symbol,
    set_commission,
    set_slippage,
    schedule_function,
    date_rules,
    time_rules
)

from zipline.finance.commission import PerDollar
from zipline.finance.slippage import VolumeShareSlippage, FixedSlippage


class MomentumBacktester:

    def __init__(self, app):

        self.app = app
        self.config = app.config

        self.strategy = MomentumStrategy(self.config)
        
        self.index_members = None
        self.perf = None

    def run(self):

        self.perf = zipline.run_algorithm(
            start=pd.Timestamp(self.config.start_date),
            end=pd.Timestamp(self.config.end_date),
            initialize=self.initialize,
            analyze=self.analyze,
            capital_base=self.config.initial_capital,
            data_frequency='daily',
            bundle=self.config.bundle
        )

        return self.perf

    def initialize(self, context):

        config = self.config

        if config.enable_commission:
            comm_model = PerDollar(cost=config.commission_pct)
        else:
            comm_model = PerDollar(cost=0.0)

        set_commission(comm_model)

        if config.enable_slippage:
            slippage_model = VolumeShareSlippage(
                volume_limit=config.slippage_volume_limit,
                price_impact=config.slippage_impact
            )
        else:
            slippage_model = FixedSlippage(spread=0.0)

        set_slippage(slippage_model)

        context.last_month = config.initial_capital

        self.index_members = pd.read_csv(
            config.index_members_path,
            index_col=0,
            parse_dates=[0]
        )

        schedule_function(
            func=self.rebalance,
            date_rule=date_rules.month_start(),
            time_rule=time_rules.market_open()
        )


               
    def rebalance(context, data):

        # Write some progress output during the backtest.
        output_progress(context)

        # Get today's date.
        # today = zipline.api.get_datetime()
        today = zipline.api.get_datetime().tz_localize(None)

        # Get the latest index membership before today.
        all_prior = context.index_members.loc[context.index_members.index < today]

        latest_day = all_prior.iloc[-1, 0]
        list_of_tickers = latest_day.split(',')
        todays_universe = [symbol(ticker) for ticker in list_of_tickers]

        # Get historical data.
        hist = data.history(todays_universe, "close", momentum_window, "1d")

        # Make momentum ranking table.
        ranking_table = hist.apply(self.strategy.momentum_score).sort_values(ascending=False)
        #ranking_table = hist.apply(momentum_score).sort_values(ascending=False)

        """
        Sell Logic

        Sell if stock is no longer part of index.
        Sell if stock has too low momentum value.
        """
        kept_positions = list(context.portfolio.positions.keys())

        for security in context.portfolio.positions:
            if security not in todays_universe:
                order_target_percent(security, 0.0)
                kept_positions.remove(security)
            elif ranking_table[security] < minimum_momentum:
                order_target_percent(security, 0.0)
                kept_positions.remove(security)

        """
        Stock Selection Logic

        Fill from top of ranking list until reaching
        the desired total number of portfolio holdings.
        """
        replacement_stocks = portfolio_size - len(kept_positions)

        buy_list = ranking_table.loc[~ranking_table.index.isin(kept_positions)][:replacement_stocks]

        new_portfolio = pd.concat(
            (   buy_list,
                ranking_table.loc[ranking_table.index.isin(kept_positions)])
        )

        """
        Calculate inverse volatility for stocks
        and make target position weights.
        """
        
        vola_table = hist[new_portfolio.index].apply(self.strategy.volatility)
        #vola_table = hist[new_portfolio.index].apply(volatility)
        
        
        inv_vola_table = 1 / vola_table
        sum_inv_vola = np.sum(inv_vola_table)
        vola_target_weights = inv_vola_table / sum_inv_vola

        for security, rank in new_portfolio.items():
            weight = vola_target_weights[security]

            if security in kept_positions:
                order_target_percent(security, weight)
            else:
                if ranking_table[security] > minimum_momentum:
                    order_target_percent(security, weight)


    def analyze(context, perf):

        perf['max'] = perf.portfolio_value.cummax()
        perf['dd'] = (perf.portfolio_value / perf['max']) - 1
        maxdd = perf['dd'].min()

        ann_ret = (
            np.power(
                (perf.portfolio_value.iloc[-1] / perf.portfolio_value.iloc[0]),
                (252 / len(perf))
            ) - 1
        )

        print("Annualized Return: {:.2%} Max Drawdown: {:.2%}".format(ann_ret, maxdd))