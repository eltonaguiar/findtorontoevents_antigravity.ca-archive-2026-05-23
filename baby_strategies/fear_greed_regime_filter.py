"""
FearGreedRegimeFilterStrategy - Baby Strat
===========================================
Created by: MIMO Strategy Engine | Date: 2026-04-13

Regime-switching strategy based on Fear & Greed proxy.
- Extreme Fear (0-20): Aggressive long mean reversion (buy the dip)
- Fear (20-40): Conservative long mean reversion
- Neutral (40-60): No trades (avoid chop)
- Greed (60-80): Short bias
- Extreme Greed (80-100): Aggressive shorts

Edge: st_fear_greed_contrarian = 87.7% WR during extreme fear
"""
import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass

SYMBOLS = ["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","XRPUSDT","DOGEUSDT","ADAUSDT","AVAXUSDT","DOTUSDT","LINKUSDT"]

@dataclass
class Signal:
    symbol: str; direction: str; confidence: float; entry_price: float
    take_profit: float; stop_loss: float; reason: str

class FearGreedRegimeFilterStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.rsi_period = self.params.get('rsi_period', 14)
        self.bb_period = self.params.get('bb_period', 20)
        self.bb_std = self.params.get('bb_std', 2.0)
        self.atr_period = self.params.get('atr_period', 14)
        self.atr_stop_mult = self.params.get('atr_stop_mult', 2.0)
        self.atr_tp_mult = self.params.get('atr_tp_mult', 2.5)
        self.min_confidence = self.params.get('min_confidence', 0.5)

    def _rsi(self, closes, period):
        deltas = np.diff(closes)
        gains = np.where(deltas > 0, deltas, 0); losses = np.where(deltas < 0, -deltas, 0)
        ag = np.zeros(len(closes)); al = np.zeros(len(closes))
        ag[period] = np.mean(gains[:period]); al[period] = np.mean(losses[:period])
        for i in range(period+1, len(closes)):
            ag[i] = (ag[i-1]*(period-1)+gains[i-1])/period; al[i] = (al[i-1]*(period-1)+losses[i-1])/period
        return 100 - 100/(1 + ag/np.maximum(al, 1e-10))

    def _bollinger(self, closes, period, std_m):
        sma=np.zeros(len(closes)); upper=np.zeros(len(closes)); lower=np.zeros(len(closes))
        for i in range(period-1, len(closes)):
            w=closes[i-period+1:i+1]; sma[i]=np.mean(w); s=np.std(w)
            upper[i]=sma[i]+std_m*s; lower[i]=sma[i]-std_m*s
        return sma, upper, lower

    def _atr(self, highs, lows, closes, period):
        tr = np.zeros(len(closes)); tr[0] = highs[0]-lows[0]
        for i in range(1, len(closes)):
            tr[i] = max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1]))
        atr = np.zeros(len(closes)); atr[period] = np.mean(tr[1:period+1])
        for i in range(period+1, len(closes)):
            atr[i] = (atr[i-1]*(period-1)+tr[i])/period
        return atr

    def _estimate_fgi(self, closes, volumes, i):
        if i < 30: return 50.0
        ret7 = (closes[i]/max(closes[max(0,i-7)],1e-10)-1)*100
        ret30 = (closes[i]/max(closes[max(0,i-30)],1e-10)-1)*100
        momentum = np.clip((ret7+ret30)/2*2+50, 0, 100)
        rsi = self._rsi(closes[:i+1], self.rsi_period)
        rsi_s = rsi[i]*0.3
        if i >= 10:
            vs = np.mean(volumes[max(0,i-10):i+1]); vr = volumes[i]/max(vs,1e-10); vs2 = np.clip(vr*15,0,30)
        else: vs2 = 15
        return np.clip(momentum*0.4 + rsi_s + vs2*0.3, 0, 100)

    def generate_signals(self, ohlcv: pd.DataFrame) -> List[Signal]:
        if len(ohlcv) < 50: return []
        closes=ohlcv['close'].values.astype(float); highs=ohlcv['high'].values.astype(float)
        lows=ohlcv['low'].values.astype(float); volumes=ohlcv['volume'].values.astype(float)
        rsi=self._rsi(closes,self.rsi_period); _,bb_u,bb_l=self._bollinger(closes,self.bb_period,self.bb_std)
        atr=self._atr(highs,lows,closes,self.atr_period); signals=[]
        for i in range(50, len(closes)):
            fgi=self._estimate_fgi(closes,volumes,i); av=max(atr[i],closes[i]*0.005)
            if fgi<=20:
                if rsi[i]<30 and closes[i]<=bb_l[i]:
                    c=0.7+(20-fgi)/20*0.15
                    signals.append(Signal(str(ohlcv.get('symbol','U')),"LONG",round(min(c,0.88),3),float(closes[i]),float(closes[i]+av*self.atr_tp_mult),float(closes[i]-av*self.atr_stop_mult),f"FGI_XFEAR({fgi:.0f}) RSI={rsi[i]:.1f}"))
            elif fgi<=40:
                if rsi[i]<35 and closes[i]<=bb_l[i]*1.01:
                    c=0.55+(40-fgi)/40*0.1
                    signals.append(Signal(str(ohlcv.get('symbol','U')),"LONG",round(min(c,0.75),3),float(closes[i]),float(closes[i]+av*self.atr_tp_mult),float(closes[i]-av*self.atr_stop_mult),f"FGI_FEAR({fgi:.0f}) RSI={rsi[i]:.1f}"))
            elif fgi>=80:
                if rsi[i]>70 and closes[i]>=bb_u[i]:
                    c=0.65+(fgi-80)/20*0.2
                    signals.append(Signal(str(ohlcv.get('symbol','U')),"SHORT",round(min(c,0.88),3),float(closes[i]),float(closes[i]-av*self.atr_tp_mult),float(closes[i]+av*self.atr_stop_mult),f"FGI_XGREED({fgi:.0f}) RSI={rsi[i]:.1f}"))
            elif fgi>=60:
                if rsi[i]>65 and closes[i]>=bb_u[i]*0.99:
                    c=0.55+(fgi-60)/20*0.1
                    signals.append(Signal(str(ohlcv.get('symbol','U')),"SHORT",round(min(c,0.75),3),float(closes[i]),float(closes[i]-av*self.atr_tp_mult),float(closes[i]+av*self.atr_stop_mult),f"FGI_GREED({fgi:.0f}) RSI={rsi[i]:.1f}"))
        return [s for s in signals if s.confidence>=self.min_confidence]

    def get_params(self):
        return {"strategy":"FearGreedRegimeFilter","version":"1.0","direction":"BOTH","edge_source":"TESTING_PROTOCOL.L5_FGI_87.7pct",**self.params}
