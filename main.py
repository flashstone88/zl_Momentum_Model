import zipline
from zipline.api import order_target_percent, symbol, set_commission, set_slippage, schedule_function, date_rules, time_rules
from zipline.finance.commission import PerDollar
from zipline.finance.slippage import VolumeShareSlippage, FixedSlippage
from scipy import stats
import matplotlib.pyplot as plt
import pyfolio as pf
import pandas as pd
import numpy as np


"""
Model Settings
"""
intial_portfolio = 10000000
momentum_window = 125
minimum_momentum = 40
portfolio_size = 30
vola_window = 20

"""
Commission and Slippage Settings
"""
enable_commission = True
commission_pct = 0.001
enable_slippage = True
slippage_volume_limit = 0.25
slippage_impact = 0.1


"""
Helper functions
"""
def momentum_score(ts):
    """
    Input: Price time series.
    Output: Annualized exponential regression slope,
            multiplied by the R2.
    """
    x = np.arange(len(ts))
    log_ts = np.log(ts)
    slope, intercept, r_value, p_value, std_err = stats.linregress(x, log_ts)
    annualized_slope = (np.power(np.exp(slope), 252) - 1) * 100
    score = annualized_slope * (r_value ** 2)
    return score


def volatility(ts):
    return ts.pct_change().rolling(vola_window).std().iloc[-1]


def output_progress(context):
    """
    Output some performance numbers during backtest run.
    """
    today = zipline.api.get_datetime().date()
    perf_pct = (context.portfolio.portfolio_value / context.last_month) - 1
    print("{} - Last Month Result: {:.2%}".format(today, perf_pct))
    context.last_month = context.portfolio.portfolio_value


"""
Initialization and trading logic
"""
def initialize(context):

    # Set commission and slippage.
    if enable_commission:
        comm_model = PerDollar(cost=commission_pct)
    else:
        comm_model = PerDollar(cost=0.0)
    set_commission(comm_model)

    if enable_slippage:
        slippage_model = VolumeShareSlippage(
            volume_limit=slippage_volume_limit,
            price_impact=slippage_impact
        )
    else:
        slippage_model = FixedSlippage(spread=0.0)
    set_slippage(slippage_model)

    # Used only for progress output.
    context.last_month = intial_portfolio

    # Fetch and store index membership.

    context.index_members = pd.read_csv(
        r'C:\Users\djvlo\quants\sp500.csv',
        index_col=0,
        parse_dates=[0]
    )


    # Schedule rebalance monthly.
    schedule_function(
        func=rebalance,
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
    ranking_table = hist.apply(momentum_score).sort_values(ascending=False)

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
    vola_table = hist[new_portfolio.index].apply(volatility)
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


"""
Main program
"""
if __name__ == '__main__':


    start = pd.Timestamp('2003-01-01')
    end = pd.Timestamp('2017-12-31')

    perf = zipline.run_algorithm(
        start=start,
        end=end,
        initialize=initialize,
        analyze=analyze,
        capital_base=intial_portfolio,
        data_frequency='daily',
        bundle='quandl'
    )

    # Save portfolio value.
    data = perf['portfolio_value'].copy()
    data.index = data.index.date
    data.to_csv('systematic_momentum.csv')

    # PyFolio analysis.
    returns, positions, transactions = pf.utils.extract_rets_pos_txn_from_zipline(perf)
    pf.create_returns_tear_sheet(returns, benchmark_rets=None)

    plt.show()

