import sys
import os
import pandas as pd

from config import Config
from application_context import ApplicationContext

pd.set_option('display.max_columns', None)  # 显示所有列
# pd.set_option('display.max_columns', 16)  # 显示16列其他折叠
pd.set_option('display.expand_frame_repr', False)  # 禁止自动换行
pd.set_option('display.width', None)  # 自动根据终端宽度调整





def main():



    config = Config()

    app = ApplicationContext(config)
    app.appli_bootstrap()

    '''

    try:

        app = ApplicationContext(config)
        app.appli_bootstrap()


    except Exception as e:

        print(f"[Crashed: {e}")
        sys.exit(1)

    finally:
        print(f"Momentum Process Stopped")
        
    '''



if __name__ == '__main__':

    main()
    print('--- zl Momentum Model end ---')


