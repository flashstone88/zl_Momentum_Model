import sys
import pandas as pd

from config import Config
from strategy_backtester import StrategyBacktester


pd.set_option('display.max_columns', None)  # 显示所有列
# pd.set_option('display.max_columns', 16)  # 显示16列其他折叠
pd.set_option('display.expand_frame_repr', False)  # 禁止自动换行
pd.set_option('display.width', None)  # 自动根据终端宽度调整





def main():

    config = Config()

    strategy_backtester = StrategyBacktester(config)

    strategy_backtester.backtest_run()


    '''
    try:

        app = AppContext()

        app.mom_run()

    except Exception as e:

        print(f"[Crashed: {e}")
        sys.exit(1)

    finally:
        print(f"Momentum Process Stopped")
        
    '''



if __name__ == '__main__':

    main()
    print('--- zl Momentum Model end ---')


