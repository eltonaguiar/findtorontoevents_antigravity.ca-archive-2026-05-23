"""
BearRegimeContrarianStrategy - Baby Strat
Created by: MIMO Strategy Engine | Date: 2026-04-13

Regime-switching: different logic for bull/bear/sideways.
BULL: SMA50>SMA200 AND rising -> SHORT rips
BEAR: SMA50<SMA200 AND falling -> LONG dips
SIDEWAYS: Mean reversion both sides
"""
import numpy as np, pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass

SYMBOLS = ["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","XRPUSDT","DOGEUSDT","ADAUSDT","AVAXUSDT","DOTUSDT","LINKUSDT","LTCUSDT","NEARUSDT"]

@dataclass
class Signal:
    symbol:str; direction:str; confidence:float; entry_price:float; take_profit:float; stop_loss:float; reason:str

class BearRegimeContrarianStrategy:
    def __init__(self, params: Optional[Dict]=None):
        self.params=params or {}
        self.sma_f=self.params.get('sma_fast_period',50); self.sma_s=self.params.get('sma_slow_period',200)
        self.rsi_p=self.params.get('rsi_period',14); self.rsi_os=self.params.get('rsi_oversold',25)
        self.rsi_ob=self.params.get('rso_overbought',75); self.side_t=self.params.get('sideways_threshold_pct',0.03)
        self.atr_p=self.params.get('atr_period',14); self.atr_sm=self.params.get('atr_stop_mult',2.0)
        self.atr_tm=self.params.get('atr_tp_mult',3.0); self.min_c=self.params.get('min_confidence',0.5)

    def _sma(self, d, p):
        s=np.zeros(len(d))
        for i in range(p-1,len(d)): s[i]=np.mean(d[i-p+1:i+1])
        return s

    def _rsi(self, c, p):
        d=np.diff(c); g=np.where(d>0,d,0); l=np.where(d<0,-d,0)
        ag=np.zeros(len(c)); al=np.zeros(len(c)); ag[p]=np.mean(g[:p]); al[p]=np.mean(l[:p])
        for i in range(p+1,len(c)): ag[i]=(ag[i-1]*(p-1)+g[i-1])/p; al[i]=(al[i-1]*(p-1)+l[i-1])/p
        return 100-100/(1+ag/np.maximum(al,1e-10))

    def _atr(self, h,l,c,p):
        tr=np.zeros(len(c)); tr[0]=h[0]-l[0]
        for i in range(1,len(c)): tr[i]=max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1]))
        a=np.zeros(len(c)); a[p]=np.mean(tr[1:p+1])
        for i in range(p+1,len(c)): a[i]=(a[i-1]*(p-1)+tr[i])/p
        return a

    def _regime(self, sf, ss, i):
        if ss[i]==0: return "UNK"
        r=sf[i]/ss[i]
        if r>1+self.side_t: return "BULL" if (i>=5 and sf[i]>sf[i-5]) else "BULL_W"
        elif r<1-self.side_t: return "BEAR" if (i>=5 and sf[i]<sf[i-5]) else "BEAR_W"
        return "SIDEWAYS"

    def generate_signals(self, ohlcv):
        ml=self.sma_s+10
        if len(ohlcv)<ml: return []
        c=ohlcv['close'].values.astype(float); h=ohlcv['high'].values.astype(float)
        lo=ohlcv['low'].values.astype(float)
        sf=self._sma(c,self.sma_f); ss=self._sma(c,self.sma_s)
        rsi=self._rsi(c,self.rsi_p); atr=self._atr(h,lo,c,self.atr_p); sigs=[]
        for i in range(ml,len(c)):
            reg=self._regime(sf,ss,i); av=max(atr[i],c[i]*0.005)
            if reg in ("BULL","BULL_W"):
                if rsi[i]>=self.rsi_ob:
                    cf=0.55+(rsi[i]-self.rsi_ob)/25*0.15
                    if reg=="BULL": cf+=0.05
                    sigs.append(Signal(str(ohlcv.get('symbol','U')),"SHORT",round(min(cf,0.8),3),float(c[i]),float(c[i]-av*self.atr_tm),float(c[i]+av*self.atr_sm),f"BULL_SHORT RSI={rsi[i]:.1f} reg={reg}"))
            elif reg in ("BEAR","BEAR_W"):
                if rsi[i]<=self.rsi_os:
                    cf=0.55+(self.rsi_os-rsi[i])/25*0.15
                    if reg=="BEAR": cf+=0.05
                    sigs.append(Signal(str(ohlcv.get('symbol','U')),"LONG",round(min(cf,0.8),3),float(c[i]),float(c[i]+av*self.atr_tm),float(c[i]-av*self.atr_sm),f"BEAR_LONG RSI={rsi[i]:.1f} reg={reg}"))
            elif reg=="SIDEWAYS":
                if rsi[i]<=self.rsi_os:
                    cf=0.5+(self.rsi_os-rsi[i])/30*0.15
                    sigs.append(Signal(str(ohlcv.get('symbol','U')),"LONG",round(min(cf,0.7),3),float(c[i]),float(c[i]+av*self.atr_tm*0.7),float(c[i]-av*self.atr_sm),f"SW_LONG RSI={rsi[i]:.1f}"))
                elif rsi[i]>=self.rsi_ob:
                    cf=0.5+(rsi[i]-self.rsi_ob)/30*0.15
                    sigs.append(Signal(str(ohlcv.get('symbol','U')),"SHORT",round(min(cf,0.7),3),float(c[i]),float(c[i]-av*self.atr_tm*0.7),float(c[i]+av*self.atr_sm),f"SW_SHORT RSI={rsi[i]:.1f}"))
        return [s for s in sigs if s.confidence>=self.min_c]

    def get_params(self):
        return {"strategy":"BearRegimeContrarian","version":"1.0","direction":"BOTH","edge_source":"TESTING_PROTOCOL.L7_regime_rehab",**self.params}
