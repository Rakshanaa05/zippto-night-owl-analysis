"""Zippto Night Owl v1.1 | Reproduce the decision report.
Run with Python 3.12, pandas 2.2, numpy and scipy:
    python Zippto_Analysis.py <path-to-the-original-dataset.zip>
Only summary statistics are printed. No individual rows are exported.
"""
from zipfile import ZipFile
from pathlib import Path
import sys
import json
import numpy as np
import pandas as pd
from scipy import stats

pd.set_option('display.width', 250)
pd.set_option('display.max_columns', 30)
source = Path(sys.argv[1]) if len(sys.argv)>1 else next(Path.cwd().glob('*zippto_night_owl_v1.1.zip'))
with ZipFile(source) as z:
    def csv(file):
        return pd.read_csv(z.open(file+'.csv'))
    raw, stores, customers, assign, rider = map(csv, ['orders','stores','customers','experiment_assignment','cost_rider_by_hour'])
    costs = json.load(z.open('cost_sheet.json'))

start = pd.Timestamp('2026-09-28')
end = start + pd.Timedelta(weeks=8)
assert assign.customer_id.is_unique and set(assign.customer_id)==set(customers.customer_id)
assert pd.to_datetime(assign.assigned_at).eq(start).all()
assert stores.store_id.is_unique
utc = raw.source_system.eq('legacy_pos')
assert utc.equals(raw.created_at.str.endswith('Z'))
assert raw.order_id.notna().all()
unique = raw.drop_duplicates('order_id',keep='first').copy()
t = pd.to_datetime(unique.created_at.str[:19].str.replace('T',' ',regex=False))
unique['ist'] = t + pd.to_timedelta(330*unique.source_system.eq('legacy_pos'),unit='m')
unique['city'] = unique.store_id.map(stores.set_index('store_id').city)
assert not unique[['ist','city']].isna().any().any()
clean = unique.loc[~unique.is_test].copy()
orders = clean[clean.status.eq('DELIVERED')].copy()
refund = clean[clean.status.eq('REFUNDED')].copy()
assert refund.order_id.str.endswith('-R').all() and refund.gmv.le(0).all()
credits = refund.groupby(refund.order_id.str.removesuffix('-R')).gmv.sum()
orders['refund'] = -orders.order_id.map(credits).fillna(0)
orders['net'] = orders.gmv-orders.refund
print('AUDIT',len(raw),'exact repeats',raw.duplicated().sum(),'unique',len(unique),'test',unique.is_test.sum(),
      'test deliveries',sum(unique.is_test & unique.status.eq('DELIVERED')),'city variants',raw.city.nunique(),
      'UTC rows',utc.sum(),'unmatched refunds',sum(~credits.index.isin(orders.order_id)))
print(clean.status.value_counts())
d = orders[(orders.ist>=start)&(orders.ist<end)].copy()
d['h'] = d.ist.dt.hour
d['date'] = d.ist.dt.normalize()
d['week'] = (d.ist-start).dt.days//7+1
d['period'] = np.where(d.h<4,'Night','Day')
d['arm'] = d.customer_id.map(assign.set_index('customer_id').experiment_group)
assert d[['delivered_minutes','promised_minutes','arm']].notna().all().all()
d['ontime'] = d.delivered_minutes.le(d.promised_minutes)
d['rider'] = d.h.map(rider.set_index('hour').rider_cost_per_order)
assert d.rider.notna().all()
d['goods'] = costs['gross_margin_on_goods']*(d.gmv-d.discount)
d['pre'] = d.goods+d.delivery_fee-d.rider-costs['packaging_cost_per_order']
enabled = stores[stores.night_enabled]
fixed = costs['night_store_cost_per_store_per_night_inr']
schedule = pd.MultiIndex.from_product([enabled.store_id,pd.date_range(start,periods=56)],names=['store_id','date'])
n = d[d.h<4].copy()
cnt = n.groupby(['store_id','date']).order_id.transform('size')
loads = n.groupby(['store_id','date']).size()
assert loads.index.isin(schedule).all()
zero = schedule.difference(loads.index)
print('Scheduled, empty, smallest open-night load:',len(schedule),len(zero),loads.min())
d['cm'] = d.pre.copy()
d.loc[n.index,'cm'] -= fixed/cnt
# Account for empty nights in totals independently of row-level allocation.
store_cost = enabled.groupby('city').size()*56*fixed
n = d[d.h<4].copy()
by_city = n.groupby('city').agg(volume=('order_id','size'),pre=('pre','sum'))
by_city['cm'] = by_city.pre-store_cost
city_margin = by_city.cm/by_city.volume
pre_per_order = by_city.pre/by_city.volume
by_city['break_even_per_store_night'] = fixed/pre_per_order
by_city['per_store_night'] = by_city.volume/(store_cost/fixed)
by_city['delta_to_break_even'] = store_cost/by_city.pre-1
assert abs(n.cm.sum()-len(zero)*fixed-by_city.cm.sum())<.01
period_cm = d.groupby('period').pre.sum()
period_cm.loc['Night'] -= len(schedule)*fixed
rates = d.groupby('period').agg(orders=('order_id','size'),gmv=('gmv','sum'),refund=('refund','sum'),
                                ontime=('ontime','mean'),net=('net','sum'))
rates['cm'] = period_cm
rates['cm_order'] = period_cm/rates.orders
freq = n.groupby('customer_id').size()
u = assign.set_index('customer_id')[['experiment_group']].rename(columns={'experiment_group':'arm'})
def user_totals(frame,field):
    return frame.groupby('customer_id')[field].sum().reindex(u.index,fill_value=0)
u['orders'] = freq.reindex(u.index,fill_value=0)
u['buyer'] = u.orders.gt(0).astype(int)
for field in ['gmv','pre','cm','delivery_fee']:
    u[field] = user_totals(n,field)
u['day'] = d[d.h>=4].groupby('customer_id').size().reindex(u.index,fill_value=0)
u['both'] = u.orders+u.day
u['combined_pre'] = user_totals(d,'pre')
u['day_pre'] = u.combined_pre-u.pre
u['baseline'] = orders[orders.ist<start].groupby('customer_id').size().reindex(u.index,fill_value=0)
a = u.groupby('arm').orders.mean()
aov = d.groupby('period').gmv.mean()
refund_rate = rates.refund/rates.gmv
net = d.groupby('city').net.sum().sort_values(ascending=False)
print('Q1',len(orders))
print('Q2',net)
print('Q3',len(n)/len(d))
print('Q4',aov)
print('Q5',rates.ontime)
print('Q6',period_cm/rates.orders)
print('Q7',city_margin.idxmin(),city_margin.min())
print('Q8',freq.ge(2).mean(),freq.ge(2).sum(),len(freq))
print('Q9',refund_rate)
print('Q10',raw.order_id.duplicated().sum())
print('Q11',raw.source_system.eq('legacy_pos').sum())
print('Q12',a,a.free_delivery/a.control-1)
print('Operations',rates,by_city,city_margin,sep='\n')
print(d.groupby('period')[['goods','discount','delivery_fee','rider','pre','cm']].mean())
print(n.groupby(['city','h']).cm.agg(['size','sum','mean']).unstack().round(3))
print(n.groupby('h')[['pre','cm']].agg(['size','sum','mean']))
print(n.groupby('store_id').cm.agg(['size','sum','mean']).round(2))
print(n.groupby('arm')[['delivery_fee','gmv','pre','cm']].mean())
print('Group sizes',u.groupby('arm').size())
print('Group totals',u.groupby('arm').sum())
print('Fee check',n.groupby(['arm','delivery_fee']).size().head(12))
F,C = 'free_delivery','control'
def compare(y,x=None,frame=u):
    # Unit of inference = assigned customer. For ratios, linearize at each arm's means.
    avg, se2, count = [],[],[]
    for arm in [F,C]:
        v = frame[frame.arm.eq(arm)]
        num = v[y].astype(float)
        den = np.ones(len(v)) if x is None else v[x].astype(float)
        theta = num.sum()/den.sum()
        influence = (num-theta*den)/den.mean()
        avg.append(theta)
        se2.append(influence.var(ddof=1)/len(v))
        count.append(len(v))
    gap = avg[0]-avg[1]
    se = np.sqrt(sum(se2))
    df = se**4/sum(s*s/(k-1) for s,k in zip(se2,count))
    critical = stats.t.ppf(.975,df)
    p = 2*stats.t.sf(abs(gap/se),df)
    return [*avg,gap,gap-critical*se,gap+critical*se,p]
pairs = [('orders',None),('buyer',None),('orders','buyer'),('gmv','orders'),('cm','orders'),
         ('cm',None),('pre',None),('delivery_fee',None),('day',None),('both',None),
         ('day_pre',None),('combined_pre',None),('baseline',None)]
tests = pd.DataFrame([compare(*pair) for pair in pairs],index=[y+'/'+(x or 'user') for y,x in pairs],
                      columns=['free','control','difference','low','high','p'])
print(tests)
se_log = np.sqrt(sum((g.orders.sem()/g.orders.mean())**2 for _,g in u.groupby('arm')))
print('Lift CI',a[F]/a[C]*np.exp(np.array([-1,1])*stats.norm.ppf(.975)*se_log)-1)
print('Assignment balance p, if target 50:50',stats.chisquare(u.groupby('arm').size()).pvalue)
print('Estimated incremental orders, variable contribution in treatment',len(u[u.arm==F])*tests.loc[['orders/user','pre/user'],'difference'])
for i in range(1,9):
    u['w'+str(i)] = n[n.week==i].groupby('customer_id').size().reindex(u.index,fill_value=0)
    m = compare('w'+str(i))
    print('Week',i,'lift',round(m[0]/m[1]-1,6),np.round(m,6))
u['early'] = u.w1+u.w2
u['late'] = u.w7+u.w8
u['change'] = u.late-u.early
for name in ['early','late','change']:
    print(name,compare(name))
print('Prelaunch daily orders',u.baseline.sum()/56,'after',u.day.sum()/56)
print('Group projections, fixed footprint',u.groupby('arm').pre.mean()*len(u)-len(schedule)*fixed)
print('Hourly pre-store contribution by city',n.groupby(['city','h']).pre.sum().unstack())
print('Unit economics by city for each arm',n.groupby(['city','arm']).pre.mean())
# Forecast weekly orders. Compare candidate baselines on weeks 5–8 using prior data only.
wk = n.groupby('week').size()
print('Weekly orders',wk.to_list())
for window in [1,2,4]:
    pred = wk.shift(1).rolling(window).mean()
    print('window',window,'MAE',abs(pred-wk).tail(4).mean(),'4wk projection',wk.tail(window).mean()*4)
recent = n[n.week>=5]
print('Weeks 5-8 by city',recent.groupby('city').cm.agg(['size','sum','mean']))
print('Recent store results',recent.groupby('store_id').cm.agg(['size','sum','mean']))
print('4wk scenarios at recent rates',len(recent),recent.pre.sum(),recent.cm.sum(),
      '10% volume dip',.9*recent.pre.sum()-448*fixed,'10% increase',1.1*recent.pre.sum()-448*fixed)
print('Contribution before store per delivered night order',n.pre.mean(),'volume lift needed',len(schedule)*fixed/n.pre.sum()-1)
print('Refund timing check',refund[refund.ist>=start].gmv.sum(),-d.refund.sum())
assert len(orders)==316981 and len(n)==29343 and len(d)==173726 and len(zero)==0
assert round(a[F]/a[C]-1,4)==.1485 and round(period_cm.Night,2)==-631513.43
# Eight-week scenarios. Scale each arm to the same assigned population, retaining the store footprint.
by_arm = n.groupby(['city','arm']).agg(q=('order_id','size'),income=('pre','sum')).reset_index()
by_arm['implied_orders'] = by_arm.q*len(u)/by_arm.arm.map(u.arm.value_counts())
by_arm['implied_cm'] = by_arm.income*len(u)/by_arm.arm.map(u.arm.value_counts())-by_arm.city.map(store_cost)
print('Eight-week policy estimates',by_arm)
print('Two-city paid pilot scenario',by_arm.query('arm=="control" and city in ["Bengaluru","Mumbai"]').implied_cm.sum())
print('Fee-free order lift needed at observed mix',n.loc[n.arm==C,'pre'].mean()/n.loc[n.arm==F,'pre'].mean()-1)
print('Share of night loss',by_city.loc[['Gurugram','Hyderabad'],'cm'].sum()/by_city.cm.sum())
print('Per store-night fixed savings needed for 02:00 close',n[n.h>=2].pre.sum()/len(schedule))
print('Short hours fixed unchanged',n[n.h<2].pre.sum()-len(schedule)*fixed)
print('City close break-even savings',by_city.pre/store_cost)
print('City-hour pairs',n.groupby(['city','h']).cm.mean().round(2))
# Planning horizon 23 November–20 December. Use the best backtested naive order model.
q4 = 4*wk.iloc[-1]
print('4-week forecast, recent economics and 448 scheduled shifts')
for scale in [0.9,1,1.1]:
    print(scale,q4*scale,q4*scale*recent.pre.mean()-448*fixed)
print('Recent sensitivity reference',recent.pre.mean())
print('Baseline city counts',pd.crosstab(customers.city,customers.customer_id.map(u.arm)))
print('Count of pre-launch night orders',((orders.ist<start)&(orders.ist.dt.hour<4)).sum())
print('In-scope refund count',(d.refund>0).sum())
print('Early to late lift',u[u.arm==F].early.mean()/u[u.arm==C].early.mean()-1,u[u.arm==F].late.mean()/u[u.arm==C].late.mean()-1)
print('Weekly night CM',n.groupby('week').cm.sum())
print('Fixed cost day/night',len(schedule)*fixed/len(n),n[n.h<2].shape[0]/len(n))
print('Q12 user assignment',u.groupby('arm').orders.agg(['mean','sum','size']))
print('Test exclusions by status',unique.loc[unique.is_test,'status'].value_counts())
print('Group size split by city',pd.crosstab(customers.city,customers.customer_id.map(u.arm),normalize='columns'))
print('Totals',d[['net','refund','gmv','cm']].sum(),d.groupby('period').cm.sum().to_dict())
print('Night vs Day',d.groupby('period').ontime.sum())
print('Hour net totals',n.groupby('h').agg(orders=('order_id','size'),pre=('pre','sum'),margin=('cm','mean')))
print('Fee policy projections',u.groupby('arm').orders.mean()*len(u))
print('Rider fee need',n.rider.mean()+n.cm.mean())
print('N vs D order distribution',n.gmv.sum()/d.gmv.sum(),d[d.h>=4].shape[0])
print('Full paid break-even',fixed/n[n.arm==C].pre.mean())
print('Original order delivered since launch vs calendar refund delta',round(-refund[refund.ist>=start].gmv.sum()-d.refund.sum(),2))
print('W1 and W8',u.groupby('arm')[['w1','w8']].mean())
print('Active schedule thresholds',by_city.pre/224,by_city.cm/224)
print('GMV rate single',d.groupby('period').agg(total=('gmv','sum'),refund=('refund','sum')))
print('Scope check',len(orders[orders.ist<start]),len(d),len(raw)-len(unique))
