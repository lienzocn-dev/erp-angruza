import re
import datetime as dt
from .context import clean,context,alerts,coverage,continuity
from .communication import Problem, require, number, page, inbox, preview, reader

def grid(head,rows,more=False,notice=''):
    return dict(head=head.split(),rows=rows,more=bool(more),notice=notice)

def operations(get,uid,site,p):
    uid=number(uid)
    op=p.get('action')
    if op=='context':return dict(context=clean(context(get,uid,site,p)))
    if op=='alerts':return alerts(get,uid,site)
    if op in ('questions','question','unread','thread'):
        return inbox(get,uid,site,p)
    if op=='preview':
        path,body=preview(get,uid,site,p)
        return dict(text=body['text'],target=p['id'],sent=False)
    if op=='coverage':return coverage(get,uid,site,p)
    if op=='continuity':return continuity(get,uid,site,p)
    if op=='account':
        if site=='CBT':
            data=get('/marketplace/users/'+uid)
            require(str(data['user_id'])==uid,'账号不匹配',403)
            return grid('主账号 站点 子账号 物流模式',[[uid,m['site_id'],str(m['user_id']),m.get('logistic_type')] for m in data['marketplaces']])
        data=get('/users/me')
        require(str(data['id'])==uid and data['site_id']==site,'账号不匹配',403)
        return grid('卖家编号 店铺 站点 信誉 成交数',[[uid,data['nickname'],site,(data.get('seller_reputation') or {}).get('level_id'),((data.get('seller_reputation') or {}).get('transactions') or {}).get('completed')]])
    offset=int(p.get('offset',0))
    require(0<=offset<=10000)
    params=dict(offset=offset,limit=20)
    if op=='promos':
        d=get('/marketplace/seller-promotions/users/'+uid,params,{'version':'v2'}) if site=='CBT' else get('/seller-promotions/users/'+uid,dict(params,app_version='v2'))
        return grid('活动号 类型 名称 状态 开始 结束',[[str(v.get('id','')),v.get('type'),v.get('name'),v.get('status'),v.get('start_date'),v.get('finish_date')] for v in d['results']],offset+20<d.get('paging',{}).get('total',0),notice='优惠券仅展示平台返回的活动')
    require(site in ('MLM','MLA'),'此查询仅接入本土店，跨境账号仍可使用原订单面板。',409)
    if op=='items':
        data=get('/users/'+uid+'/items/search',params)
        ids=data['results']
        require(len(ids)<=20 and all(re.fullmatch(site+r'[0-9]+',i) for i in ids))
        warning=""
        try:bulk=get('/items/bulk',dict(ids=','.join(ids),attributes='body.id,body.seller_id,body.title,body.status,body.available_quantity,body.price,body.currency_id')) if ids else []
        except Problem as exc:
            if exc.status!=424:raise
            warning=str(exc)
            bulk=[]
        if isinstance(bulk,dict):bulk=bulk['results']
        byid={}
        for entry in bulk:
            if entry.get('status_code',entry.get('code'))!=200:continue
            item=entry['body']
            require(str(item['seller_id'])==uid and item['id'] in ids,'商品归属异常',403)
            byid[item['id']]=[item.get(k) for k in ('title','status','available_quantity','price','currency_id')]
        result=grid('刊登号 商品 状态 库存 单价 币种',[[i]+byid.get(i,['详情不可用']+[None]*4) for i in ids],ids and offset+len(ids)<data['paging']['total'])
        if len(byid)<len(ids):
            result.update(partial=True,notice=f'{len(ids)-len(byid)} 条商品详情不可用 · '+(warning or '平台未返回完整详情'))
        return result
    if op=='metrics':
        data=get('/users/'+uid+'/items_visits/time_window',dict(last=7,unit='day'))
        return grid('日期 浏览量',[[r['date'][:10],r.get('total',r.get('total_visits'))] for r in data['results']],notice='近 7 天浏览量合计 · '+str(data['total_visits']))
    if op in ('shipping','discounts'):
        oid=number(p.get('input'))
        order=get('/orders/'+oid)
        require(str(order['id'])==oid and str(order['seller']['id'])==uid,'订单归属异常',403)
        if op=='shipping':
            sid=(order.get('shipping') or {}).get('id')
            if not sid:return grid('订单 状态',[[oid,'暂无运单']])
            s=get('/shipments/'+number(sid),{}, {'x-format-new':'true'})
            require(str(s['id'])==str(sid) and str((s.get('sender') or {}).get('id',s.get('sender_id',uid)))==uid,'运单归属异常',403)
            return grid('订单 运单 状态 子状态 追踪号 更新时间',[[oid,str(sid),s['status'],s.get('substatus'),s.get('tracking_number'),s.get('last_updated')]])
        d=get('/orders/'+oid+'/discounts')
        return grid('类型 商品 数量 优惠总额 卖家承担 订单币种',[[v.get('type'),i.get('id'),i.get('quantity'),i.get('amounts',{}).get('total'),i.get('amounts',{}).get('seller'),order.get('currency_id')] for v in d['details'] for i in v.get('items',[])])
    if op=='ads':
        accounts=get('/advertising/advertisers',dict(product_id='PADS'))['advertisers']
        eligible={number(a['advertiser_id']):a.get('advertiser_name') for a in accounts if a['site_id']==site}
        aid=p.get('input','')
        if not aid:return grid('广告主编号 名称',list(map(list,eligible.items())),notice='输入上表广告主编号，查询近 7 天广告活动。')
        require(aid in eligible,'未关联此广告主',403)
        today=dt.datetime.now(dt.timezone(dt.timedelta(hours=-6 if site=='MLM' else -3))).date()
        data=get('/advertising/'+site+'/advertisers/'+aid+'/product_ads/campaigns/search',dict(params,date_from=str(today-dt.timedelta(days=6)),date_to=str(today),metrics='clicks,prints,cost,acos'),{'api-version':'2'})
        return grid('活动编号 名称 状态 预算 展示 点击 花费 ACOS',[[str(c['id']),c['name'],c['status'],c.get('budget')]+[(c.get('metrics') or {}).get(k) for k in ('prints','clicks','cost','acos')] for c in data['results']],offset+20<data.get('paging',{}).get('total',0),notice='近 7 天 · 金额按广告账户原币展示')
    if op=='billing':
        try:key=dt.date.fromisoformat(p.get('input','')+'-01').isoformat()
        except ValueError:raise Problem('请指定账期，格式 YYYY-MM')
        data=get('/billing/integration/periods/key/'+key+'/summary/details',dict(group='ML'))
        v=data['bill_includes']
        rows=[['合计',key,v['total_amount']]]
        for field,title in [('charges','收费'),('bonuses','返还')]:
            rows.extend([title,i.get('label'),i.get('amount')] for i in v.get(field,[]))
        return grid('账单 项目 金额',rows,notice='平台账期汇总 · 原币，非订单销售额或税务发票')
    raise Problem('不支持的操作')

def handle(dbopen,who,list_stores,p,make=reader):
    with dbopen() as db:
        user=who(db)
        require(user and user.get('owner') is True,'仅老板可访问',403)
        if p is None:return
        require(isinstance(p,dict) and all(isinstance(v,str) and len(v)<=3000 for v in p.values()))
        stores={str(a['user_id']):a for a in list_stores(db) if a.get('site_id') in ('MLM','MLA','CBT')}
        if p.get('action')=='shops':
            return dict(shops=[dict(id=k,site=a['site_id'],name=a.get('alias') or a.get('nickname') or k) for k,a in stores.items()])
        uid=number(p.get('uid'))
        require(uid in stores,'店铺不存在',404)
        a=stores[uid]
        require(a.get('access_token'),'缺少可用授权',409)
    try:
        read=make(a['access_token'])
        records=[]
        def collect(path,*args):
            from .safety import reads
            response=reads.read(uid,path,lambda:read(path,*args)) if make is reader else read(path,*args)
            if p.get('action') not in ('preview','alerts','context'):
                records.append(dict(path=path,data=clean(response)))
            return response
        if p.get('action')=='alerts' and make is reader:
            from .safety import reads
            return reads.shared((uid,a.get('updated_at')),lambda:operations(collect,uid,a['site_id'],p))
        result=operations(collect,uid,a['site_id'],p)
        if records:result['records']=records
        return result
    except Problem:raise
    except Exception:raise Problem('数据格式与预期不符，请核对接口版本',424) from None
