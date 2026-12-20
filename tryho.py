

import inspect
from zipline.finance.slippage import VolumeShareSlippage

print(inspect.getfile(VolumeShareSlippage))


# import inspect
# from zipline.api import set_slippage
# from zipline import TradingAlgorithm
# from zipline.finance.blotter import Blotter
#
# print("\n========== API set_slippage ==========")
# print(inspect.getfile(set_slippage))
# print(inspect.getsource(set_slippage))
#
# print("\n========== TradingAlgorithm.set_slippage ==========")
# print(inspect.getfile(TradingAlgorithm))
# print(inspect.getsource(TradingAlgorithm.set_slippage))
#
# print("\n========== Blotter ==========")
# print(inspect.getfile(Blotter))
# print(inspect.getsource(Blotter))


'''

import zipline
from zipline.api import get_datetime
from zipline.utils.calendar_utils import get_calendar
import pandas as pd


def initialize(context):
    print("========== initialize ==========")


def before_trading_start(context, data):
    output_datetime("BEFORE", get_datetime())


def handle_data(context, data):
    output_datetime("BAR", get_datetime())



def after_trading_end(context, data):
    output_datetime("AFTER", get_datetime())


def output_datetime(event, dt):
    dt_utc = pd.Timestamp(dt)
    dt_sh = dt_utc.tz_convert("Asia/Shanghai")

    print(
        f"[{event}] "
        f"UTC={dt_utc.strftime('%Y-%m-%d %H:%M:%S %Z%z')} | "
        f"Shanghai={dt_sh.strftime('%Y-%m-%d %H:%M:%S %Z%z')}"
    )


calendar = get_calendar("XSHG")

perf = zipline.run_algorithm(
    start=pd.Timestamp("2025-03-03"),
    end=pd.Timestamp("2025-03-05"),
    initialize=initialize,
    before_trading_start=before_trading_start,
    after_trading_end=after_trading_end,
    handle_data=handle_data,
    capital_base=10000000,
    data_frequency="daily",
    bundle="stockdl",
    trading_calendar=calendar,
)
'''