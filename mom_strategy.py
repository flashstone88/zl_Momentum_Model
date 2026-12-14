
import numpy as np
from scipy import stats


class MomentumStrategy:

    def __init__(self, appcxt):

        if appcxt is None:
            raise RuntimeError("appcxt missing")

        self._appcxt = appcxt


    @property
    def appcxt(self):
        return self._appcxt


    def momentum_score(self, ts):

        x = np.arange(len(ts))
        log_ts = np.log(ts)

        slope, intercept, r_value, p_value, std_err = stats.linregress(x, log_ts)

        annualized_slope = (np.exp(slope) ** 252 - 1) * 100
        score = annualized_slope * (r_value ** 2)

        return score

    def volatility(self, ts):
        return ts.pct_change(fill_method=None).rolling(self.appcxt.config.vola_window).std().iloc[-1]