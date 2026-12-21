
import inspect
import exchange_calendars
import exchange_calendars.calendar_helpers as helpers
import exchange_calendars.calendar_utils as utils
from exchange_calendars import get_calendar

calendar = get_calendar("XSHG")

print(f"\nVersion: {exchange_calendars.__version__}")
print(f"Calendar class: {type(calendar)}")
print(f"Calendar module: {inspect.getfile(type(calendar))}")

print("\n========== get_calendar ==========")
print(inspect.getsource(utils.get_calendar))

print("\n========== parse_date ==========")
print(inspect.getsource(helpers.parse_date))

print("\n========== parse_session ==========")
print(inspect.getsource(helpers.parse_session))

print("\n========== XSHG Calendar ==========")
print(f"tz: {calendar.tz}")
print(f"first_session: {calendar.first_session!r}")
print(f"last_session: {calendar.last_session!r}")

print("\n========== Schedule ==========")
print(calendar.schedule.loc["2006-12-21":"2006-12-25"])

print("\n========== Session Range ==========")
print(calendar.sessions_in_range("2006-12-21", "2006-12-25"))












import pandas as pd
from exchange_calendars import get_calendar

calendar = get_calendar("XSHG")

print(f"first_session: {calendar.first_session}")
print(f"last_session: {calendar.last_session}")
print(f"current_date: {pd.Timestamp.now(tz='Asia/Shanghai').normalize()}")



import bcolz
import pandas as pd

path = r"C:\Users\guoji\.zipline\data\stockdl\2026-12-20T02;56;07.735806\daily_equities.bcolz"

table = bcolz.open(path, mode="r")
attrs = table.attrs

print(f"\ncalendar_name: {attrs['calendar_name']}")
print(f"start_session: {pd.Timestamp(attrs['start_session_ns'], tz='UTC')}")
print(f"end_session: {pd.Timestamp(attrs['end_session_ns'], tz='UTC')}")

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