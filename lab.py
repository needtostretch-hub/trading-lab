"""Paper accounts only. No broker interface."""
from graph import plot
import csv,json,math,time,os,datetime as dt,urllib.request,threading,concurrent.futures as cf
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo
U=json.loads(Path('universe.json').read_text())
NAMES=['Naked Trader','Momentum','Benchmark']
fee=.002
date=dt.date.fromisoformat
def fetch(url,agent='Mozilla/5.0'):
 req=urllib.request.Request(url,headers={'User-Agent':agent})
 with urllib.request.urlopen(req,timeout=20) as response:return json.load(response)
def quote(s):
 url='https://query1.finance.yahoo.com/v8/finance/chart/'+s+'?interval=1d&range=2y'
 r=fetch(url)['chart']['result'][0]
 assert r['meta']['symbol']==s and r['meta']['currency']=='USD'
 zone=ZoneInfo('Europe/London' if s=='GBPUSD=X' else 'America/New_York')
 return {dt.datetime.fromtimestamp(t,zone).date().isoformat():p for t,p in zip(r['timestamp'],r['indicators']['adjclose'][0]['adjclose']) if p and math.isfinite(p) and p>0}
lock=threading.Lock()
def filing(s):
 agent='TradingLab personal research '+os.environ['SEC_CONTACT']
 with lock: time.sleep(.28)
 doc=fetch('https://data.sec.gov/api/xbrl/companyfacts/CIK%010d.json'%U[s],agent)
 assert int(doc['cik'])==U[s]
 a=doc['facts']['us-gaap']
 def series(tag):
  return a.get(tag,{}).get('units',{}).get('USD',[])
 profits={}
 for key in ['IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest','IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments','IncomeLossFromContinuingOperationsBeforeIncomeTaxes']:
  for r in series(key):
   if r['form']!='10-K' or 'start' not in r or not 340<=(date(r['end'])-date(r['start'])).days<=380:continue
   profits.setdefault((r['filed'],r['end']),r['val'])
 tags='LongTermDebt LongTermDebtNoncurrent LongTermDebtCurrent ShortTermBorrowings CashAndCashEquivalentsAtCarryingValue CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents'.split()
 inst={k:{(r['filed'],r['end']):r['val'] for r in series(k) if 'start' not in r} for k in tags}
 out=[]
 for f,e in sorted(profits):
  if f<'2014' or not 0<(date(f)-date(e)).days<180:continue
  pri=[v for (g,b),v in profits.items() if g==f and 340<=(date(e)-date(b)).days<=380]
  total,lt,cur,st,cash,_=[inst[k].get((f,e)) for k in tags]
  debt=total if total!=None else lt+(cur or 0) if lt!=None else None
  net=debt+(st or 0)-cash if debt!=None and cash!=None else None
  out.append((f,e,profits[f,e],pri[0] if pri else None,net))
 return out[-5:]
def parallel(fn,items,n):
 def safe(s):
  try:return s,fn(s)
  except Exception as e:
   print(s,type(e).__name__,flush=True);return s,None
 with cf.ThreadPoolExecutor(n) as pool:return {s:r for s,r in pool.map(safe,items) if r is not None}
def passes(rows,d):
 known=[r for r in rows if r[0]<d]
 if not known:return None
 f,_,v,b,n=known[-1]
 if None in (v,b,n) or (date(d)-date(f)).days>450:return None
 return v>0 and b>0 and v>=1.1*b and n<3*v
def new():
 return dict(days=[],on=False,trades=[],accounts=[dict(cash=100,pos={},orders=[],peak=100,dd=0,cost=0) for _ in NAMES])
def step(state,days,prices,facts):
 d=days[-1];vt=prices['VT']
 if state['days'] and d<=state['days'][-1][0]:return
 if not state['days']:
  for j in range(200,len(vt)):
   avg=mean(vt[j-200:j]);state['on']=bool(vt[j-1]>1.02*avg or state['on'] and vt[j-1]>=.98*avg)
  state['accounts'][2]['orders']=[['VT','Buy','Initial allocation']]
 avg=mean(vt[-200:]);state['on']=bool(vt[-1]>1.02*avg or state['on'] and vt[-1]>=.98*avg)
 ok={s:passes(facts.get(s,[]),d) for s in prices if s!='VT'}
 row=[d]
 for k,a in enumerate(state['accounts']):
  pos=a['pos'];sold=set()
  def value():return a['cash']+sum(h['value'] for h in pos.values())
  for s,h in pos.items():
   h['value']*=prices[s][-1]/prices[s][-2]
   h['high']=max(h['high'],h['value'])
  for s,side,reason in a['orders']:
   if s not in prices:raise ValueError('Missing order price '+s)
   if side=='Sell':
    x=pos.pop(s)['value'];sold.add(s);a['cash']+=x*(1-fee)
   else:
    assert s not in pos and len(pos)<3
    x=min(value()*(1 if k==2 else .33),a['cash']/(1+fee))
    if x<.01:continue
    pos[s]=dict(value=x,high=x,buy=x);a['cash']-=x*(1+fee)
   a['cost']+=x*fee
   state['trades'].append([d,NAMES[k],s,side,round(x,5),round(x*fee,5),reason])
  a['orders']=[]
  if k!=2:
   for s,h in pos.items():
    p=prices[s];why=None
    if k and not state['on']:why='Market closed to entries'
    elif h['value']<=h['buy']*(.95 if k else .92):why='Initial stop'
    elif h['value']<=h['high']*(.93 if k else .90):why='Trailing stop'
    elif k and p[-1]<=p[-21]:why='Momentum faded'
    elif not k and p[-1]<mean(p[-200:]):why='Below trend'
    if why:a['orders'].append([s,'Sell',why])
   slots=3-len(pos)+len(a['orders'])
   picks=[]
   for s,p in prices.items():
    if s=='VT' or s in pos:continue
    gain=p[-1]/p[-21 if k else -64]-1
    if gain<=.05:continue
    if k:
     if not state['on'] or p[-1]<=max(p[-21:-1]):continue
    elif not ok[s] or not p[-1]>mean(p[-200:])>mean(p[-220:-20]):continue
    picks.append((-gain,s))
   for neg,s in sorted(picks)[:slots]:
    a['orders'].append([s,'Buy',('20d breakout ' if k else 'Financial screen and 63d trend ')+format(-neg,'.1%')])
  v=value();assert a['cash']>=-1e-7 and len(pos)<=3 and math.isfinite(v)
  a['peak']=max(a['peak'],v);a['dd']=max(a['dd'],1-v/a['peak']);row.append(round(v,5))
 state['days'].append(row)
 state['coverage']=[len(ok),sum(v is not None for v in ok.values()),sum(bool(v) for v in ok.values())]
def advance(state,q,facts,cutoff,minprices=360,minfacts=120):
 dates=sorted(d for d in q['VT'] if d<cutoff)
 if not dates or (date(cutoff)-date(dates[-1])).days>5:raise ValueError('Stale benchmark')
 previous=state['days'][-1][0] if state['days'] else None
 if previous and previous not in dates:raise ValueError('Previous session missing')
 for i in range(dates.index(previous)+1 if previous else len(dates)-1,len(dates)):
  ds=dates[max(0,i-399):i+1]
  if len(ds)<220:raise ValueError('Missing warm-up')
  fx=q['GBPUSD=X'];rates=[];last=None
  for d in ds:
   if d in fx:last=d
   if not last or (date(d)-date(last)).days>4:raise ValueError('Missing FX '+d)
   rates.append(fx[last])
  if ds[-1] not in fx:raise ValueError('Missing closing FX')
  prices={}
  for s in [*U,'VT']:
   if s not in q:continue
   try:prices[s]=[q[s][d]/v for d,v in zip(ds,rates)]
   except KeyError:continue
  if len(prices)-1<minprices:raise ValueError('Insufficient price coverage '+str(len(prices)-1))
  step(state,ds,prices,facts)
  if state['coverage'][1]<minfacts:raise ValueError('Insufficient filings')
def save(state,f):
 Path('accounts.json').write_text(json.dumps(state,indent=1))
 Path('reports.json').write_text(json.dumps(f,sort_keys=True))
 for name,header,rows in [('balances',['Date',*NAMES],state['days']),('trades',['Date','Account','Ticker','Side','Gross GBP','Cost GBP','Reason'],state['trades'])]:
  with open(name+'.csv','w',newline='') as out:csv.writer(out).writerows([header]+rows)
 lines=['# Trading Lab · paper trading','',f"Through **{state['days'][-1][0]}** · £100 each · Market filter "+('open' if state['on'] else 'closed'),'','| Account | Value | Cash | Worst fall | Costs |','|---|---:|---:|---:|---:|']
 for i,a in enumerate(state['accounts']):
  lines.append(f"| {NAMES[i]} | £{state['days'][-1][i+1]:.2f} | £{a['cash']:.2f} | {a['dd']:.1%} | £{a['cost']:.2f} |")
 for i,a in enumerate(state['accounts']):
  lines+=['','### '+NAMES[i],'',', '.join(f"{s} £{h['value']:.2f}" for s,h in a['pos'].items()) or 'Cash only','','Pending for the next close','','\n'.join('- '+ ' · '.join(o) for o in a['orders']) or 'None']
 lines+=['','## Recent fills','',*['- '+' · '.join(map(str,t[:4]))+f' · £{t[4]:.2f}' for t in state['trades'][-10:][::-1]],'','Shares priced / financial inputs available / passed screen — '+' / '.join(map(str,state['coverage'])),'','[Balances](balances.csv) · [Trades](trades.csv) · [Method](SETUP.md) · Check Actions for failed refreshes.']
 Path('chart.svg').write_text(plot(state['days']))
 lines.insert(3,'\n![Paper portfolio balances](chart.svg)\n')
 Path('README.md').write_text('\n'.join(lines)+'\n')
def main():
 if '@' not in os.getenv('SEC_CONTACT',''):raise SystemExit('Set the SEC_CONTACT repository secret first')
 today=dt.datetime.now(dt.timezone.utc).date()
 state=json.loads(Path('accounts.json').read_text()) if Path('accounts.json').exists() else new()
 cache=json.loads(Path('reports.json').read_text()) if Path('reports.json').exists() else {}
 q=parallel(quote,['VT','GBPUSD=X',*U],8)
 if state['days'] and max(d for d in q['VT'] if d<today.isoformat())==state['days'][-1][0]:
  if (today-date(state['days'][-1][0])).days>5:raise ValueError('Stale prices')
  print('No new session');return
 due=[s for s in U if s not in cache or (today-date(cache[s][0])).days>=7]
 fresh=parallel(filing,due,4)
 if due and len(fresh)<.85*len(due) and len(due)>15:raise ValueError('SEC feed unavailable')
 for s,rows in fresh.items():cache[s]=[today.isoformat(),rows]
 facts={s:r for s,(d,r) in cache.items() if (today-date(d)).days<=14}
 advance(state,q,facts,today.isoformat())
 save(state,cache)
if __name__=='__main__':main()
