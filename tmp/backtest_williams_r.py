#!/usr/bin/env python3
import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, yfinance as yf
from scipy.stats import binomtest

def williams_r(high, low, close, period=14):
    hh = high.rolling(period).max()
    ll = low.rolling(period).min()
    return -100 * (hh - close) / (hh - ll)

def calc_atr(high, low, close, period=10):
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    return pd.concat([tr1, tr2, tr3], axis=1).max(axis=1).rolling(period).mean()

def run_backtest(df, wr_period=14, atr_period=10, sl_mult=1.5, tp_mult=2.0):
    df = df.copy().dropna(subset=['Open','High','Low','Close','Volume'])
    if len(df) < max(wr_period, atr_period) + 5:
        return None
    df['WR'] = williams_r(df['High'], df['Low'], df['Close'], wr_period)
    df['ATR'] = calc_atr(df['High'], df['Low'], df['Close'], atr_period)
    df.dropna(inplace=True)
    if len(df) < 10:
        return None
    trades, in_trade, ep, slp, tpp = [], False, 0.0, 0.0, 0.0
    wr_v = df['WR'].values
    cl = df['Close'].values
    hi = df['High'].values
    lo = df['Low'].values
    at = df['ATR'].values
    eq = [1.0]
    for i in range(1, len(df)):
        if not in_trade:
            if wr_v[i-1] <= -80 and wr_v[i] > -80:
                ep, ca = cl[i], at[i]
                if ca > 0 and ep > 0:
                    slp, tpp, in_trade = ep - sl_mult*ca, ep + tp_mult*ca, True
            eq.append(eq[-1])
        else:
            if lo[i] <= slp:
                pnl = (slp - ep) / ep
                trades.append(dict(pnl=pnl, r='SL'))
                in_trade = False
                eq.append(eq[-1]*(1+pnl))
            elif hi[i] >= tpp:
                pnl = (tpp - ep) / ep
                trades.append(dict(pnl=pnl, r='TP'))
                in_trade = False
                eq.append(eq[-1]*(1+pnl))
            elif wr_v[i-1] >= -20 and wr_v[i] < -20:
                pnl = (cl[i] - ep) / ep
                trades.append(dict(pnl=pnl, r='SIGNAL'))
                in_trade = False
                eq.append(eq[-1]*(1+pnl))
            else:
                eq.append(eq[-1])
    if not trades:
        return dict(total_trades=0)
    pnls = np.array([t['pnl'] for t in trades])
    w, l = pnls[pnls>0], pnls[pnls<=0]
    n, wc = len(pnls), len(w)
    gp = np.sum(w) if len(w)>0 else 0
    gl = abs(np.sum(l)) if len(l)>0 else 0
    eqa = np.array(eq)
    pk = np.maximum.accumulate(eqa)
    return dict(
        total_trades=n, wins=wc, losses=n-wc,
        win_rate=round(wc/n*100,1),
        total_return=round((np.prod(1+pnls)-1)*100,2),
        avg_trade=round(np.mean(pnls)*100,3),
        profit_factor=round(gp/gl if gl>0 else float('inf'),3),
        max_drawdown=round(np.min((eqa-pk)/pk)*100,2),
        sharpe=round(np.mean(pnls)/np.std(pnls)*np.sqrt(n) if n>1 and np.std(pnls)>0 else 0.0, 3),
        p_value=round(binomtest(wc,n,0.5,alternative='greater').pvalue,6),
        exits_tp=sum(1 for t in trades if t['r']=='TP'),
        exits_sl=sum(1 for t in trades if t['r']=='SL'),
        exits_signal=sum(1 for t in trades if t['r']=='SIGNAL'),
        avg_win=round(np.mean(w)*100,3) if len(w)>0 else 0,
        avg_loss=round(np.mean(l)*100,3) if len(l)>0 else 0)

def fetch_data(ticker, period, interval):
    msg = '  Fetching {} | period={} interval={} ...'.format(ticker, period, interval)
    print(msg, end=' ', flush=True)
    try:
        data = yf.download(ticker, period=period, interval=interval, progress=False)
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)
        print('{} bars'.format(len(data)))
        return data
    except Exception as e:
        print('ERROR: {}'.format(e))
        return pd.DataFrame()

def pr(label, m):
    if m is None:
        print('  {}: Insufficient data'.format(label)); print(); return
    if m.get('total_trades',0)==0:
        print('  {}: No trades generated'.format(label)); print(); return
    sig = '***' if m['p_value']<0.01 else '**' if m['p_value']<0.05 else '*' if m['p_value']<0.10 else ''
    verd = 'STATISTICALLY SIGNIFICANT' if m['p_value']<0.05 else 'NOT significant (p >= 0.05)'
    print('  {}'.format(label))
    print('  ' + '='*56)
    print('  Total Trades     : {:>8}'.format(m['total_trades']))
    print('  Wins / Losses    : {:>4} / {}'.format(m['wins'], m['losses']))
    print('  Win Rate         : {:>7}%  {}'.format(m['win_rate'], sig))
    print('  Total Return     : {:>+8.2f}%'.format(m['total_return']))
    print('  Avg Trade        : {:>+8.3f}%'.format(m['avg_trade']))
    print('  Avg Win          : {:>+8.3f}%'.format(m['avg_win']))
    print('  Avg Loss         : {:>+8.3f}%'.format(m['avg_loss']))
    print('  Profit Factor    : {:>8.3f}'.format(m['profit_factor']))
    print('  Max Drawdown     : {:>8.2f}%'.format(m['max_drawdown']))
    print('  Sharpe Ratio     : {:>8.3f}'.format(m['sharpe']))
    print('  p-value (>50%)   : {:>10.6f}  [{}]'.format(m['p_value'], verd))
    print('  Exits -- TP: {}  SL: {}  Signal: {}'.format(m['exits_tp'], m['exits_sl'], m['exits_signal']))
    print()

def main():
    print('='*64)
    print('  Williams %R Scalp Strategy -- Backtest Suite')
    print('  BTC-USD & ETH-USD | WR(14) + WR(7) | ATR SL/TP')
    print('='*64)
    print()
    tickers = ['BTC-USD', 'ETH-USD']
    configs = [
        dict(period='1y', interval='1d', label='Daily (1Y)'),
        dict(period='3mo', interval='1h', label='Hourly (3M)'),
    ]
    wr_periods = [14, 7]
    all_r = []
    for ticker in tickers:
        print()
        print('='*64)
        print('  {}'.format(ticker))
        print('='*64)
        for cfg in configs:
            df = fetch_data(ticker, cfg['period'], cfg['interval'])
            if df.empty or len(df) < 30:
                print('  {}: Not enough data'.format(cfg['label']))
                print()
                continue
            for wrp in wr_periods:
                label = '{} | WR({})'.format(cfg['label'], wrp)
                metrics = run_backtest(df, wr_period=wrp)
                pr(label, metrics)
                all_r.append(dict(ticker=ticker, timeframe=cfg['label'], wr_period=wrp, metrics=metrics))
    print()
    print('='*80)
    print('  SUMMARY TABLE')
    print('='*80)
    hdr = '{:<10} {:<16} {:>3} {:>6} {:>6} {:>9} {:>7} {:>7} {:>8} {:>8}'.format(
        'Ticker', 'Timeframe', 'WR', 'Trades', 'WR%', 'Return', 'PF', 'Sharpe', 'MaxDD', 'p-val')
    print(hdr)
    print('-'*80)
    for r in all_r:
        m = r['metrics']
        if m is None or m.get('total_trades',0)==0:
            print('{:<10} {:<16} {:>3}   -- no trades --'.format(r['ticker'], r['timeframe'], r['wr_period']))
            continue
        sm = ' *' if m['p_value']<0.05 else ''
        print('{:<10} {:<16} {:>3} {:>6} {:>5.1f}% {:>+8.2f}% {:>7.3f} {:>7.3f} {:>7.2f}% {:>8.4f}{}'.format(
            r['ticker'], r['timeframe'], r['wr_period'],
            m['total_trades'], m['win_rate'], m['total_return'],
            m['profit_factor'], m['sharpe'], m['max_drawdown'], m['p_value'], sm))
    print()
    print('='*64)
    print('  VERDICT')
    print('='*64)
    sig_r = [r for r in all_r if r['metrics'] and r['metrics'].get('p_value',1)<0.05 and r['metrics'].get('total_trades',0)>=5]
    prof = [r for r in all_r if r['metrics'] and r['metrics'].get('total_return',0)>0 and r['metrics'].get('total_trades',0)>=5]
    if sig_r:
        print('  {} configuration(s) show statistically significant edge (p < 0.05):'.format(len(sig_r)))
        for r in sig_r:
            m = r['metrics']
            print('    -> {} {} WR({}): {}% WR, {:+.2f}% return, PF {:.2f}'.format(
                r['ticker'], r['timeframe'], r['wr_period'], m['win_rate'], m['total_return'], m['profit_factor']))
    else:
        print('  No configurations achieved statistical significance (p < 0.05).')
    if prof:
        print('  {} configuration(s) were profitable:'.format(len(prof)))
        for r in prof:
            m = r['metrics']
            print('    -> {} {} WR({}): {:+.2f}% return'.format(
                r['ticker'], r['timeframe'], r['wr_period'], m['total_return']))
    else:
        print('  No configurations were net profitable.')
    print()
    print('  Note: p-value tests H0: win_rate = 50% (binomial, one-sided).')
    print('  * = significant at 5% level.')
    print()

if __name__ == '__main__':
    main()
