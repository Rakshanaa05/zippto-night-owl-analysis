"""Rebuild the dashboard from the original Zippto Night Owl v1.1 ZIP."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent
launch = pd.Timestamp('2026-09-28')
with ZipFile(sys.argv[1]) as z:
    def read(stem):
        return pd.read_csv(z.open(stem+'.csv'))
    raw = read('orders')
    stores = read('stores')
    assignments = read('experiment_assignment')
    cost = json.load(z.open('cost_sheet.json'))
    rider = read('cost_rider_by_hour').set_index('hour').rider_cost_per_order

clean = raw.drop_duplicates('order_id')
clean = clean.loc[~clean.is_test].copy()
utc = clean.source_system.eq('legacy_pos')
ts = pd.to_datetime(clean.created_at.str[:19].str.replace('T',' ',regex=False))
clean['ist'] = ts + pd.to_timedelta(330*utc,unit='m')
r = clean[clean.status.eq('REFUNDED')]
refund = r.groupby(r.order_id.str.removesuffix('-R')).gmv.sum()
delivered = clean[clean.status.eq('DELIVERED')]
d = delivered[delivered.ist.between(launch,launch+pd.Timedelta(days=56),inclusive='left')].copy()
d['city'] = d.store_id.map(stores.set_index('store_id').city)
d['group'] = d.customer_id.map(assignments.set_index('customer_id').experiment_group)
assert not d[['group','city']].isna().any().any()
d['hour'] = d.ist.dt.hour
d['week'] = (d.ist-launch).dt.days//7+1
d['day'] = d.ist.dt.normalize()
d['net'] = d.gmv+d.order_id.map(refund).fillna(0)
d['ontime'] = d.delivered_minutes.le(d.promised_minutes)
d['contrib'] = (cost['gross_margin_on_goods']*(d.gmv-d.discount)+d.delivery_fee
                - cost['packaging_cost_per_order']-d.hour.map(rider))
# Charge every enabled store for all 56 nights. Split each night's cost among its
# orders. For an empty store-night, keep a separate, order-free cost entry.
night = d.hour.lt(4)
n = d[night]
counts = n.groupby(['store_id','day']).size()
schedule = pd.MultiIndex.from_product([stores.loc[stores.night_enabled,'store_id'],
        pd.date_range(launch,periods=56)],names=['store_id','day'])
assert counts.index.isin(schedule).all()
fixed = cost['night_store_cost_per_store_per_night_inr']
d.loc[night,'contrib'] -= fixed/n.groupby(['store_id','day']).order_id.transform('size')
empty = schedule.difference(counts.index).to_frame(index=False)
sizes = assignments.groupby('experiment_group').size()
if len(empty):
    empty['city'] = empty.store_id.map(stores.set_index('store_id').city)
    empty['week'] = (empty.day-launch).dt.days//7+1
    empty['hour'] = 0
    extras = [empty.assign(group=g,contrib=-fixed*num/sizes.sum()) for g,num in sizes.items()]
    d = pd.concat([d,*extras],ignore_index=True)

# Roll up each filter combination independently to avoid averaging repeat rates.
cube = {}
def summarize(frame, place, by_week, by_group):
    keys = ['band'] + ([place] if place else []) + (['week'] if by_week else []) + (['group'] if by_group else [])
    groups = frame.groupby(keys,observed=True,sort=False)
    a = groups.agg(orders=('order_id','count'),gross=('gmv','sum'),net=('net','sum'),
                   cm=('contrib','sum'),on_time=('ontime','sum'))
    freq = frame.groupby(keys+['customer_id'],observed=True,sort=False).size()
    levels = list(range(len(keys)))
    a['buyers'] = freq.groupby(level=levels,observed=True).size()
    a['repeats'] = freq.ge(2).groupby(level=levels,observed=True).sum()
    for row in a.fillna(0).reset_index().to_dict('records'):
        tag = '|'.join(str(x) for x in [row.get(place,'All'),row['band'],row.get('week',0),row.get('group','all')])
        cube[tag] = [int(row['orders']),round(row['gross'],2),round(row['net'],2),
                     round(row['cm'],6),int(row['on_time']),int(row['buyers']),int(row['repeats'])]

for frame in [d.assign(band='all'),d.assign(band=np.where(d.hour<4,'night','day')),
              d[d.hour>=4].assign(band=pd.cut(d.loc[d.hour>=4,'hour'],[4,10,16,22,24],
              right=False,labels=['morning','midday','evening','late']))]:
    for place in [None,'city','store_id']:
        for w in [False,True]:
            for g in [False,True]:
                summarize(frame,place,w,g)

def lift(w):
    return (cube[f'All|night|{w}|free_delivery'][0]/sizes['free_delivery'])/(cube[f'All|night|{w}|control'][0]/sizes['control'])-1
v = cube['All|night|0|all']
assert (len(raw),len(delivered),v[0],v[5],v[6]) == (340249,316981,29343,8968,7687)
assert round(v[3]/v[0],2)==-21.52 and round(lift(0)*100,2)==14.85
assert round(cube['All|day|0|all'][3]/cube['All|day|0|all'][0],2)==97.17
assert all(abs(sum(cube[f'All|{band}|{i}|all'][3] for i in range(1,9))-cube[f'All|{band}|0|all'][3])<0.01 for band in ['night','day','all'])
data = dict(cube=cube,stores=stores.groupby('city').store_id.agg(list).to_dict(),
            enabled=stores.loc[stores.night_enabled,'store_id'].tolist(),sizes=sizes.to_dict())
# Keep pre-store contribution separate from allocated historical margin.
# A paid or free rollout represents all assigned users at the selected arm's rates.
night_rows = d.loc[d.hour.lt(4) & d.order_id.notna()]
assert night_rows.hour.map(rider).eq(58).all()
assert night_rows.delivery_fee.eq(night_rows.group.map({'control':25,'free_delivery':0})).all()
sim = dict(nights=56, shift=fixed, rider=58, store={})
for sid in data['enabled']:
    rows = night_rows[night_rows.store_id.eq(sid)]
    sim['store'][sid] = {}
    for arm in ['observed','control','free_delivery']:
        part = rows if arm == 'observed' else rows[rows.group == arm]
        scale = 1 if arm == 'observed' else len(assignments)/sizes[arm]
        # Base earnings are goods margin less packaging, before delivery fees and riders.
        base = cost['gross_margin_on_goods']*(part.gmv-part.discount).sum() - len(part)*cost['packaging_cost_per_order']
        sim['store'][sid][arm] = dict(orders=len(part)*scale,base=base*scale,
                                     fees=part.delivery_fee.sum()*scale)
def verify_policy(arm,locations):
    values = [sim['store'][sid][arm] for sid in locations]
    return sum(x['base']+x['fees']-sim['rider']*x['orders'] for x in values)-len(values)*fixed*56
assert abs(verify_policy('observed',data['enabled'])-v[3]) < .01
assert round(verify_policy('control',data['enabled'])) == -368266
assert round(verify_policy('free_delivery',data['enabled'])) == -892316
pilot = stores.loc[stores.night_enabled & stores.city.isin(['Bengaluru','Mumbai']),'store_id']
assert round(verify_policy('control',pilot)) == 63505
data['sim'] = sim

page = (ROOT/'template.html').read_text(encoding='utf-8').replace('__PAYLOAD__',json.dumps(data,separators=(',',':')))
(ROOT/'Dashboard.html').write_text(page,encoding='utf-8')
print(len(cube),'summary rows. Weekly night lift:',[round(100*lift(i),2) for i in range(1,9)])
