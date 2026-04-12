"""
ConfidenceToxicityArbStrategy - Baby Strat
Created by: MIMO Strategy Engine | Date: 2026-04-13

INVERTS toxic high-confidence LONG signals.
LONG+Conf>=0.90 = 19.5% WR -> go SHORT instead.
LONG+Conf 0.60-0.69 = 31.3% WR -> go SHORT instead.
SHORT+high confidence = legitimate (56.7% WR base).
"""
import numpy as np, pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass

SYMBOLS = ["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","XRPUSDT","DOGEUSDT","ADAUSDT","AVAXUSDT","DOTUSDT","LINKUSDT","LTCUSDT","NEARUSDT"]

@dataclass
class Signal:
    symbol:str; direction:str; confidence:float; entry_price:float; take_profit:float; stop_loss:float; reason:str

class ConfidenceToxicityArbStrategy:
    def __init__(self, params: Optional[Dict]=None):
        self.params=params or {}
        self.rsi_period=self.params.get('rsi_period',14); self.rsi_high=self.params.get('rsi_high',65)
        self.ema_fast=self.params.get('ema_fast',9); self.ema_slow=self.params.get('ema_slow',21)
        self.atr_period=self.params.get('atr_period',14); self.atr_stop_mult=self.params.get('atr_stop_mult',1.5)
        self.atr_tp_mult=self.params.get('atr_tp_mult',2.5); self.toxic_threshold=self.params.get('toxic_threshold',0.85)

    def _rsi(self, c, p):
        d=np.diff(c); g=np.where(d>0,d,0); l=np.where(d<0,-d,0)
        ag=np.zeros(len(c)); al=np.zeros(len(c)); ag[p]=np.mean(g[:p]); al[p]=np.mean(l[:p])
        for i in range(p+1,len(c)): ag[i]=(ag[i-1]*(p-1)+g[i-1])/p; al[i]=(al[i-1]*(p-1)+l[i-1])/p
        return 100-100/(1+ag/np.maximum(al,1e-10))

    def _ema(self, d, p):
        e=np.zeros(len(d)); e[p-1]=np.mean(d[:p]); m=2/(p+1)
        for i in range(p,len(d)): e[i]=d[i]*m+e[i-1]*(1-m)
        return e

    def _atr(self, h,l,c,p):
        tr=np.zeros(len(c)); tr[0]=h[0]-l[0]
        for i in range(1,len(c)): tr[i]=max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1]))
        a=np.zeros(len(c)); a[p]=np.mean(tr[1:p+1])
        for i in range(p+1,len(c)): a[i]=(a[i-1]*(p-1)+tr[i])/p
        return a

    def _naive_conf(self, rsi_val, ef, es, vr):
        c=0.5
        if rsi_val>self.rsi_high: c+=0.15
        if ef>es: c+=0.1
        if vr>1.2: c+=0.1
        if rsi_val>70: c+=0.1
        return min(c,0.95)

    def generate_signals(self, ohlcv):
        if len(ohlcv)<50: return []
        c=ohlcv['close'].values.astype(float); h=ohlcv['high'].values.astype(float)
        lo=ohlcv['low'].values.astype(float); v=ohlcv['volume'].values.astype(float)
        rsi=self._rsi(c,self.rsi_period); ef=self._ema(c,self.ema_fast); es=self._ema(c,self.ema_slow)
        atr=self._atr(h,lo,c,self.atr_period); sigs=[]
        lb=max(50,self.ema_slow,self.rsi_period)
        for i in range(lb,len(c)):
            vs=np.mean(v[max(0,i-20):i+1]); vr=v[i]/max(vs,1e-10)
            nc=self._naive_conf(rsi[i],ef[i],es[i],vr); av=max(atr[i],c[i]*0.005)
            if nc>=self.toxic_threshold:
                ic=min(0.75,0.55+(nc-self.toxic_threshold)*2)
                sigs.append(Signal(str(ohlcv.get('symbol','U')),"SHORT",round(ic,3),float(c[i]),float(c[i]-av*self.atr_tp_mult),float(c[i]+av*self.atr_stop_mult),f"TOXIC_ARB conf={nc:.2f}->SHORT RSI={rsi[i]:.1f}"))
            elif 0.58<=nc<=0.72:
                ic=min(0.68,0.5+(nc-0.58)*1.5)
                sigs.append(Signal(str(ohlcv.get('symbol','U')),"SHORT",round(ic,3),float(c[i]),float(c[i]-av*self.atr_tp_mult*0.8),float(c[i]+av*self.atr_stop_mult),f"DZ_ARB conf={nc:.2f}->SHORT RSI={rsi[i]:.1f}"))
        return sigs

    def get_params(self):
        return {"strategy":"ConfidenceToxicityArb","version":"1.0","direction":"SHORT","edge_source":"TESTING_PROTOCOL.L2.5_LONG_CONF_TOXICITY",**self.params}
