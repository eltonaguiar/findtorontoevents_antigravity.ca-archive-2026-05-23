/**
 * Live 1h signal evaluators aligned with tools/hyro_backtest.py + hyro_backtest_extended.py
 * (donchian, heikin_ashi). Loaded by audit/hyrotrader/index.html.
 */
(function (global) {
  "use strict";

  function calcSma(closes, period) {
    var n = closes.length;
    var out = new Array(n);
    for (var i = 0; i < n; i++) out[i] = null;
    for (var i = period - 1; i < n; i++) {
      var s = 0;
      for (var j = i - period + 1; j <= i; j++) s += closes[j];
      out[i] = s / period;
    }
    return out;
  }

  function calcStd(closes, period) {
    var n = closes.length;
    var out = new Array(n);
    for (var i = 0; i < n; i++) out[i] = null;
    for (var i = period - 1; i < n; i++) {
      var s = 0;
      for (var j = i - period + 1; j <= i; j++) s += closes[j];
      var mean = s / period;
      var v = 0;
      for (var k = i - period + 1; k <= i; k++) v += Math.pow(closes[k] - mean, 2);
      out[i] = Math.sqrt(v / period);
    }
    return out;
  }

  function calcEma(closes, period) {
    var n = closes.length;
    var out = new Array(n);
    for (var i = 0; i < n; i++) out[i] = null;
    if (n < period) return out;
    var k = 2 / (period + 1);
    var s = 0;
    for (var j = 0; j < period; j++) s += closes[j];
    out[period - 1] = s / period;
    for (var i = period; i < n; i++) {
      out[i] = closes[i] * k + out[i - 1] * (1 - k);
    }
    return out;
  }

  function calcRsi(closes, period) {
    var n = closes.length;
    var out = new Array(n);
    for (var i = 0; i < n; i++) out[i] = null;
    if (n < period + 1) return out;
    var gains = [];
    var losses = [];
    for (var i = 1; i < n; i++) {
      var ch = closes[i] - closes[i - 1];
      gains.push(Math.max(0, ch));
      losses.push(Math.max(0, -ch));
    }
    var ag = 0,
      al = 0;
    for (var g = 0; g < period; g++) {
      ag += gains[g];
      al += losses[g];
    }
    ag /= period;
    al /= period;
    var rsiAt = function (avgG, avgL) {
      if (avgL === 0) return 100;
      var rs = avgG / avgL;
      return 100 - 100 / (1 + rs);
    };
    out[period] = rsiAt(ag, al);
    for (var i = period; i < gains.length; i++) {
      ag = (ag * (period - 1) + gains[i]) / period;
      al = (al * (period - 1) + losses[i]) / period;
      out[i + 1] = rsiAt(ag, al);
    }
    return out;
  }

  function calcAtr(candles, period) {
    var n = candles.length;
    var out = new Array(n);
    for (var i = 0; i < n; i++) out[i] = null;
    if (n < period + 1) return out;
    var trs = [];
    for (var i = 1; i < n; i++) {
      var hi = candles[i].high,
        lo = candles[i].low,
        pc = candles[i - 1].close;
      trs.push(Math.max(hi - lo, Math.abs(hi - pc), Math.abs(lo - pc)));
    }
    var sum = 0;
    for (var t = 0; t < period; t++) sum += trs[t];
    out[period] = sum / period;
    for (var i = period; i < trs.length; i++) {
      out[i + 1] = (out[i] * (period - 1) + trs[i]) / period;
    }
    return out;
  }

  function lastSignalBollinger(candles, p) {
    p = p || {};
    var bb = p.bb_period || 20,
      mult = p.bb_std_mult || 2,
      rsiP = p.rsi_period || 14,
      rsiL = p.rsi_long || 35,
      rsiS = p.rsi_short || 65,
      atrP = p.atr_period || 14;
    var need = Math.max(bb, rsiP, atrP) + 2;
    if (candles.length < need) return null;
    var closes = candles.map(function (c) {
      return c.close;
    });
    var sma = calcSma(closes, bb);
    var std = calcStd(closes, bb);
    var rsi = calcRsi(closes, rsiP);
    var atr = calcAtr(candles, atrP);
    var i = candles.length - 1;
    if (sma[i] == null || std[i] == null || rsi[i] == null || atr[i] == null) return null;
    var upper = sma[i] + mult * std[i];
    var lower = sma[i] - mult * std[i];
    var mid = sma[i];
    var c = candles[i];
    if (c.low <= lower && rsi[i] < rsiL) {
      var entry = lower;
      var sl = lower - atr[i];
      var tp = mid;
      var rr = entry !== sl ? (tp - entry) / (entry - sl) : 0;
      if (rr >= 1)
        return {
          direction: "LONG",
          entry: Math.round(entry * 100) / 100,
          sl: Math.round(sl * 100) / 100,
          tp: Math.round(tp * 100) / 100,
          rr: Math.round(rr * 100) / 100,
        };
    }
    if (c.high >= upper && rsi[i] > rsiS) {
      entry = upper;
      sl = upper + atr[i];
      tp = mid;
      rr = sl !== entry ? (entry - tp) / (sl - entry) : 0;
      if (rr >= 1)
        return {
          direction: "SHORT",
          entry: Math.round(entry * 100) / 100,
          sl: Math.round(sl * 100) / 100,
          tp: Math.round(tp * 100) / 100,
          rr: Math.round(rr * 100) / 100,
        };
    }
    return null;
  }

  function lastSignalRsi2(candles, p) {
    p = p || {};
    var rsiP = p.rsi_period || 2,
      sf = p.sma_filter || 200,
      stp = p.sma_tp || 20,
      atrP = p.atr_period || 14,
      atrSl = p.atr_sl_mult != null ? p.atr_sl_mult : 2,
      rsiLong = p.rsi_long != null ? p.rsi_long : 5,
      rsiShort = p.rsi_short != null ? p.rsi_short : 95;
    var need = Math.max(sf, stp, atrP) + 2;
    if (candles.length < need) return null;
    var closes = candles.map(function (c) {
      return c.close;
    });
    var rsi = calcRsi(closes, rsiP);
    var smaF = calcSma(closes, sf);
    var smaT = calcSma(closes, stp);
    var atr = calcAtr(candles, atrP);
    var i = candles.length - 1;
    if (rsi[i] == null || smaF[i] == null || smaT[i] == null || atr[i] == null) return null;
    var c = candles[i];
    if (rsi[i] < rsiLong && c.close > smaF[i]) {
      var entry = c.close;
      var sl = entry - atrSl * atr[i];
      var tp = smaT[i];
      if (tp > entry) {
        var rr = entry !== sl ? (tp - entry) / (entry - sl) : 0;
        if (rr >= 1)
          return {
            direction: "LONG",
            entry: Math.round(entry * 100) / 100,
            sl: Math.round(sl * 100) / 100,
            tp: Math.round(tp * 100) / 100,
            rr: Math.round(rr * 100) / 100,
          };
      }
    }
    if (rsi[i] > rsiShort && c.close < smaF[i]) {
      entry = c.close;
      sl = entry + atrSl * atr[i];
      tp = smaT[i];
      if (tp < entry) {
        rr = sl !== entry ? (entry - tp) / (sl - entry) : 0;
        if (rr >= 1)
          return {
            direction: "SHORT",
            entry: Math.round(entry * 100) / 100,
            sl: Math.round(sl * 100) / 100,
            tp: Math.round(tp * 100) / 100,
            rr: Math.round(rr * 100) / 100,
          };
      }
    }
    return null;
  }

  function lastSignalVolume(candles, p) {
    p = p || {};
    var lb = p.lookback || 20,
      vm = p.vol_mult || 2,
      atrP = p.atr_period || 14,
      tpR = p.tp_r || 2,
      slM = p.sl_atr_mult || 1.5;
    var need = Math.max(lb, atrP) + 3;
    if (candles.length < need) return null;
    var atr = calcAtr(candles, atrP);
    var i = candles.length - 1;
    if (atr[i] == null) return null;
    var c = candles[i];
    var win = candles.slice(i - lb, i);
    var ph = -Infinity,
      pl = Infinity,
      vs = 0;
    for (var w = 0; w < win.length; w++) {
      ph = Math.max(ph, win[w].high);
      pl = Math.min(pl, win[w].low);
      vs += win[w].volume;
    }
    var avgV = vs / win.length;
    if (avgV === 0) return null;
    if (c.close > ph && c.volume > vm * avgV) {
      var entry = c.close;
      var sl = entry - slM * atr[i];
      var risk = entry - sl;
      var tp = entry + tpR * risk;
      return {
        direction: "LONG",
        entry: Math.round(entry * 100) / 100,
        sl: Math.round(sl * 100) / 100,
        tp: Math.round(tp * 100) / 100,
        rr: tpR,
      };
    }
    if (c.close < pl && c.volume > vm * avgV) {
      entry = c.close;
      sl = entry + slM * atr[i];
      risk = sl - entry;
      tp = entry - tpR * risk;
      return {
        direction: "SHORT",
        entry: Math.round(entry * 100) / 100,
        sl: Math.round(sl * 100) / 100,
        tp: Math.round(tp * 100) / 100,
        rr: tpR,
      };
    }
    return null;
  }

  function lastSignalSr(candles, p) {
    p = p || {};
    var piv = p.pivot_lookback || 5,
      srL = p.sr_lookback || 50,
      atrP = p.atr_period || 14,
      tol = p.touch_tolerance_atr || 0.5,
      tpR = p.tp_r || 2;
    var need = Math.max(srL, atrP, piv * 2) + 3;
    if (candles.length < need) return null;
    var atr = calcAtr(candles, atrP);
    var i = candles.length - 1;
    if (atr[i] == null) return null;
    var candle = candles[i];
    var window = candles.slice(i - srL, i);
    var supports = [];
    var resistances = [];
    for (var j = piv; j < window.length - piv; j++) {
      var isLow = true;
      for (var k = 1; k <= piv; k++) {
        if (window[j].low > window[j - k].low || window[j].low > window[j + k].low) isLow = false;
      }
      if (isLow) supports.push(window[j].low);
      var isHi = true;
      for (k = 1; k <= piv; k++) {
        if (window[j].high < window[j - k].high || window[j].high < window[j + k].high) isHi = false;
      }
      if (isHi) resistances.push(window[j].high);
    }
    if (!supports.length || !resistances.length) return null;
    var tolerance = tol * atr[i];
    for (var s = 0; s < supports.length; s++) {
      var sup = supports[s];
      if (Math.abs(candle.low - sup) < tolerance && candle.close > sup) {
        var entry = candle.close;
        var sl = sup - 1.5 * atr[i];
        var risk = entry - sl;
        var resAbove = resistances.filter(function (r) {
          return r > entry;
        });
        var tp;
        var rr;
        if (resAbove.length) {
          tp = Math.min.apply(null, resAbove);
          rr = risk > 0 ? (tp - entry) / risk : 0;
          if (rr >= 1)
            return {
              direction: "LONG",
              entry: Math.round(entry * 100) / 100,
              sl: Math.round(sl * 100) / 100,
              tp: Math.round(tp * 100) / 100,
              rr: Math.round(rr * 100) / 100,
            };
        } else {
          tp = entry + tpR * risk;
          return {
            direction: "LONG",
            entry: Math.round(entry * 100) / 100,
            sl: Math.round(sl * 100) / 100,
            tp: Math.round(tp * 100) / 100,
            rr: tpR,
          };
        }
      }
    }
    for (var r = 0; r < resistances.length; r++) {
      var res = resistances[r];
      if (Math.abs(candle.high - res) < tolerance && candle.close < res) {
        entry = candle.close;
        sl = res + 1.5 * atr[i];
        risk = sl - entry;
        var supBelow = supports.filter(function (x) {
          return x < entry;
        });
        if (supBelow.length) {
          tp = Math.max.apply(null, supBelow);
          rr = risk > 0 ? (entry - tp) / risk : 0;
          if (rr >= 1)
            return {
              direction: "SHORT",
              entry: Math.round(entry * 100) / 100,
              sl: Math.round(sl * 100) / 100,
              tp: Math.round(tp * 100) / 100,
              rr: Math.round(rr * 100) / 100,
            };
        } else {
          tp = entry - tpR * risk;
          return {
            direction: "SHORT",
            entry: Math.round(entry * 100) / 100,
            sl: Math.round(sl * 100) / 100,
            tp: Math.round(tp * 100) / 100,
            rr: tpR,
          };
        }
      }
    }
    return null;
  }

  function donchianBoundsAt(candles, endIdx, period) {
    var start = endIdx - period + 1;
    if (start < 0) return null;
    var hi = -Infinity,
      lo = Infinity;
    for (var j = start; j <= endIdx; j++) {
      hi = Math.max(hi, candles[j].high);
      lo = Math.min(lo, candles[j].low);
    }
    return { upper: hi, lower: lo };
  }

  function lastSignalDonchian(candles, p) {
    p = p || {};
    var period = p.period || 20;
    var tpR = p.tp_r != null ? p.tp_r : 2;
    var atrSl = p.atr_sl != null ? p.atr_sl : 1.5;
    var atrP = p.atr_period != null ? p.atr_period : 14;
    if (candles.length < period + 2) return null;
    var atr = calcAtr(candles, atrP);
    var i = candles.length - 1;
    var ip = i - 1;
    if (atr[i] == null) return null;
    var upPrev = donchianBoundsAt(candles, ip, period);
    var loPrev = upPrev;
    if (!upPrev) return null;
    var c = candles[i];
    var cp = candles[ip];
    if (c.close > upPrev.upper && cp.close <= upPrev.upper) {
      var entry = c.close;
      var sl = entry - atrSl * atr[i];
      var risk = entry - sl;
      var tp = entry + tpR * risk;
      return {
        direction: "LONG",
        entry: Math.round(entry * 100) / 100,
        sl: Math.round(sl * 100) / 100,
        tp: Math.round(tp * 100) / 100,
        rr: tpR,
      };
    }
    if (c.close < loPrev.lower && cp.close >= loPrev.lower) {
      entry = c.close;
      sl = entry + atrSl * atr[i];
      risk = sl - entry;
      tp = entry - tpR * risk;
      return {
        direction: "SHORT",
        entry: Math.round(entry * 100) / 100,
        sl: Math.round(sl * 100) / 100,
        tp: Math.round(tp * 100) / 100,
        rr: tpR,
      };
    }
    return null;
  }

  function lastSignalHeikinAshi(candles, p) {
    p = p || {};
    var emaLen = p.ema_period || 21;
    var atrP = p.atr_period || 14;
    var tpR = p.tp_r != null ? p.tp_r : 2;
    var atrMult = p.atr_sl_mult != null ? p.atr_sl_mult : 2;
    var n = candles.length;
    if (n < Math.max(emaLen, atrP) + 3) return null;
    var ha = [];
    var h0 = {
      close: (candles[0].open + candles[0].high + candles[0].low + candles[0].close) / 4,
      open: (candles[0].open + candles[0].close) / 2,
    };
    h0.high = Math.max(candles[0].high, h0.open, h0.close);
    h0.low = Math.min(candles[0].low, h0.open, h0.close);
    ha.push(h0);
    for (var i = 1; i < n; i++) {
      var cl = (candles[i].open + candles[i].high + candles[i].low + candles[i].close) / 4;
      var op = (ha[i - 1].open + ha[i - 1].close) / 2;
      var hi = Math.max(candles[i].high, op, cl);
      var lo = Math.min(candles[i].low, op, cl);
      ha.push({ open: op, close: cl, high: hi, low: lo });
    }
    var closes = candles.map(function (c) {
      return c.close;
    });
    var ema21 = calcEma(closes, emaLen);
    var atr = calcAtr(candles, atrP);
    var i = n - 1;
    if (ema21[i] == null || ema21[i - 1] == null || atr[i] == null) return null;
    var c = candles[i];
    function nearEq(a, b) {
      return Math.abs(a - b) < 1e-6;
    }
    if (
      ha[i].close > ha[i].open &&
      ha[i - 1].close > ha[i - 1].open &&
      ha[i - 2].close > ha[i - 2].open &&
      nearEq(ha[i].open, ha[i].low) &&
      nearEq(ha[i - 1].open, ha[i - 1].low) &&
      ema21[i] > ema21[i - 1]
    ) {
      var entryL = c.close;
      var slL = entryL - atrMult * atr[i];
      var riskL = entryL - slL;
      var tpL = entryL + tpR * riskL;
      return {
        direction: "LONG",
        entry: Math.round(entryL * 100) / 100,
        sl: Math.round(slL * 100) / 100,
        tp: Math.round(tpL * 100) / 100,
        rr: tpR,
      };
    }
    if (
      ha[i].close < ha[i].open &&
      ha[i - 1].close < ha[i - 1].open &&
      ha[i - 2].close < ha[i - 2].open &&
      nearEq(ha[i].open, ha[i].high) &&
      nearEq(ha[i - 1].open, ha[i - 1].high) &&
      ema21[i] < ema21[i - 1]
    ) {
      var entryS = c.close;
      var slS = entryS + atrMult * atr[i];
      var riskS = slS - entryS;
      var tpS = entryS - tpR * riskS;
      return {
        direction: "SHORT",
        entry: Math.round(entryS * 100) / 100,
        sl: Math.round(slS * 100) / 100,
        tp: Math.round(tpS * 100) / 100,
        rr: tpR,
      };
    }
    return null;
  }

  var DISPATCH = {
    bollinger: lastSignalBollinger,
    rsi2: lastSignalRsi2,
    volume: lastSignalVolume,
    sr: lastSignalSr,
    donchian: lastSignalDonchian,
    heikin_ashi: lastSignalHeikinAshi,
  };

  function evaluateLastBar(candles, strategyKey, params) {
    var fn = DISPATCH[strategyKey];
    if (!fn) return null;
    return fn(candles, params || {});
  }

  global.HyroLiveSignals = {
    calcSma: calcSma,
    calcEma: calcEma,
    calcRsi: calcRsi,
    calcAtr: calcAtr,
    evaluateLastBar: evaluateLastBar,
  };
})(typeof window !== "undefined" ? window : this);
