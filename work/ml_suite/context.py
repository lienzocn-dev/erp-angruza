import datetime as dt
import re
from .communication import require,number,Problem
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError

def clean(x):
    if isinstance(x,list):return [clean(y) for y in x]
    if isinstance(x,dict):
        return {k:('[已保护]' if re.search(r'token|secret|password|authorization|cookie|signature|api_key|credential|private_key|access_key|card_number|security_code',k,re.I) else clean(v)) for k,v in x.items()}
    if isinstance(x,int) and abs(x)>9007199254740991:return str(x)
    if isinstance(x,str) and re.match('https?://',x) and '?' in x:return x.split('?')[0]+'?[已保护]'
    return x

def context(get,uid,site,p):
    k=number(p['id'])
    cbt=site=='CBT'
    prefix='/marketplace' if cbt else ''
    if p.get('kind')=='question':
        q=get(prefix+'/questions/'+k,{} if cbt else {'api_version':4})
        require(str(q['seller_id'])==uid and str(q['id'])==k,'问题归属不符',403)
        item=q.get('item_id','')
        result={'问题':q}
        if not cbt and re.fullmatch(site+'[0-9]+',item):
            try:
                product=get('/items/'+item)
                if str(product['seller_id'])==uid and product['id']==item:result['商品']=product
            except (Problem,KeyError):result['提示']='未取得商品详情'
        return result
    require(p.get('kind')=='thread')
    sellers={uid}
    if cbt:
        account=get('/marketplace/users/'+uid)
        require(str(account['user_id'])==uid,'账号不匹配',403)
        sellers.update(str(m['user_id']) for m in account['marketplaces'])
    try:
        pack=get(('/marketplace/orders/pack/' if cbt else '/packs/')+k)
        require(str(pack.get('id',pack.get('pack_id')))==k,'包裹不匹配',403)
        ids=[number(o['id']) for o in pack['orders']]
        require(ids,'没有关联订单',404)
    except Problem as e:
        if not str(e).endswith('HTTP 404'):raise
        ids=[k];pack={}
    orders=[];shipments={};notes=[]
    for oid in dict.fromkeys(ids):
        try:o=get(prefix+'/orders/'+oid)
        except Problem:
            notes.append('部分订单无法读取');continue
        require(str(o['id'])==oid and str(o['seller']['id']) in sellers and str(o.get('pack_id') or oid)==k,'订单归属不符',403)
        orders.append(o)
        sid=(o.get('shipping') or {}).get('id') or (pack.get('shipment') or {}).get('id')
        if not sid or str(sid) in shipments:continue
        sid=number(sid)
        path=prefix+'/shipments/'+sid
        try:
            ship=get(path,{},{} if cbt else {'x-format-new':'true'})
            require(str(ship['id'])==sid,'运单不一致',403)
            shipments[sid]={'运单':ship}
        except Problem:
            notes.append('运单 '+sid+' 暂不可用');continue
        try:shipments[sid]['轨迹']=get(path+'/history')
        except Problem:notes.append('运单 '+sid+' 没有可读取的历史轨迹')
    require(orders,'暂无可核实订单',404)
    return {'包裹':pack if len(orders)==len(set(ids)) else {},'订单':orders,'物流':shipments,'提示':notes}

def alerts(get,uid,site,now=None):
    now=now or dt.datetime.now(dt.timezone.utc)
    try:zone=ZoneInfo('America/Argentina/Buenos_Aires' if site=='MLA' else 'America/Mexico_City')
    except ZoneInfoNotFoundError:zone=dt.timezone(dt.timedelta(hours=-3 if site=='MLA' else -6))
    found=[];warnings=[];seen=set()
    def add(v,kind,title,key='finish_date'):
        value=v.get(key) or (v.get('end_date') if key=='finish_date' else None)
        if not value:
            if key=='finish_date':warnings.append(title+' 未提供结束时间')
            return
        try:
            when=dt.datetime.fromisoformat(str(value).replace('Z','+00:00'))
            if not when.tzinfo:when=when.replace(tzinfo=zone)
        except ValueError:warnings.append(title+' 日期格式未知');return
        seconds=(when-now).total_seconds()
        if -86400<=seconds<=7*86400:
            found.append(dict(kind=kind,title=title,id=str(v.get('id','')),when=when.astimezone(zone).isoformat(),hours=round(seconds/3600,2),precision='日期' if len(str(value))==10 else '时间'))
    def pages(path,params,headers):
        for offset in range(0,1000,50):
            d=get(path,dict(params,limit=50,offset=offset),headers)
            rows=d['results']
            if offset and rows and str(rows[0].get('id'))==first:
                warnings.append('接口分页重复，未取得全部活动');return
            if not offset and rows:first=str(rows[0].get('id'))
            yield from rows
            total=(d.get('paging') or {}).get('total')
            if not rows or (total is not None and offset+len(rows)>=total):return
            if len(rows)<50:
                if total is not None:warnings.append('分页未完整返回')
                return
        warnings.append('超过本次活动查询上限')
    cbt=site=='CBT'
    try:
        for v in pages(('/marketplace' if cbt else '')+'/seller-promotions/users/'+uid,{} if cbt else {'app_version':'v2'},{'version':'v2'} if cbt else {}):
            if v.get('status') in ('cancelled','canceled','deleted'):continue
            title=v.get('name') or str(v.get('id'))
            add(v,'优惠券' if 'COUPON' in str(v.get('type')) else '折扣活动',title)
            if v.get('deadline_date'):add(v,'报名截止',title,'deadline_date')
    except (Problem,KeyError,TypeError):warnings.append('促销活动读取不完整')
    if cbt:warnings.append('跨境广告未接入')
    else:
        try:
            for a in get('/advertising/advertisers',dict(product_id='PADS'))['advertisers']:
                if a['site_id']!=site:continue
                aid=number(a['advertiser_id'])
                for v in pages('/advertising/'+site+'/advertisers/'+aid+'/product_ads/campaigns/search',{}, {'api-version':'2'}):
                    if v.get('status') not in ('deleted','cancelled','paused'):add(v,'商品广告',v.get('name') or str(v.get('id')))
        except (Problem,KeyError,TypeError):warnings.append('广告读取不完整')
    return dict(alerts=sorted(found,key=lambda r:r['hours']),warnings=warnings)

def coverage(get,uid,site,p):
    cbt=site=='CBT'
    campaign=p.get('campaign','')
    require(re.fullmatch('[A-Za-z0-9_-]{1,120}',campaign))
    offset=int(p.get('offset',0))
    require(0<=offset<=10000)
    base=('/marketplace' if cbt else '')+'/seller-promotions'
    headers={'version':'v2'} if cbt else {}
    params={'user_id':uid} if cbt else {'app_version':'v2'}
    listed=get(base+'/users/'+uid,dict({} if cbt else params,limit=20,offset=offset),headers)
    selected=next((a for a in listed['results'] if str(a.get('id'))==campaign),None)
    require(selected,'请刷新店铺活动列表后再核对',409)
    q=dict(params,limit=50,promotion_type=selected['type'])
    if p.get('cursor'):q['search_after']=p['cursor']
    data=get(base+'/promotions/'+campaign+'/items',q,headers)
    paging=data.get('paging') or {}
    cursor=paging.get('search_after') or paging.get('searchAfter') or data.get('search_after') or ''
    rows=[]
    for i in data['results']:
        rows.append([str(i.get('id') or i.get('item_id')),i.get('status'),i.get('original_price'),i.get('price'),i.get('finish_date') or selected.get('finish_date')])
    return dict(head=['刊登号','参与状态','原价','促销价','结束时间（缺省取活动）'],rows=rows,cursor=cursor)

def continuity(get,uid,site,p):
    item=p.get('item','')
    require(re.fullmatch(('(?:ML[A-Z]|CBT)' if site=='CBT' else site)+'[0-9]+',item))
    active=p.get('campaign')
    require(active)
    if site=='CBT':
        data=get('/marketplace/seller-promotions/items/'+item,dict(user_id=uid),{'version':'v2'})
    else:
        info=get('/items/'+item)
        require(str(info['seller_id'])==uid and info['id']==item,'商品不属于此店铺',403)
        data=get('/seller-promotions/items/'+item,dict(app_version='v2'))
    rows=data if isinstance(data,list) else data['results']
    def stamp(s):
        if not s or len(s)<=10:return None
        t=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
        return t if t.tzinfo else t.replace(tzinfo=dt.timezone(dt.timedelta(hours=-6 if item.startswith('MLM') else -3))) if item.startswith(('MLA','MLM')) else None
    current=next((a for a in rows if str(a.get('id') or a.get('promotion_id'))==active),None)
    end=stamp((current or {}).get('finish_date'))
    if not end:return dict(verdict='待核实 · 未确认本商品当前活动结束时间')
    following=[]
    for r in rows:
        if str(r.get('id') or r.get('promotion_id'))==active:continue
        if r.get('status') not in ('started','active','programmed','scheduled') or 'COUPON' in str(r.get('type')):continue
        start=stamp(r.get('start_date'));finish=stamp(r.get('finish_date'))
        if start and finish and finish>end:following.append(start)
    if not following:return dict(verdict='待核实 · 未找到已确认的后续折扣，请检查续报')
    gap=(min(following)-end).total_seconds()
    return dict(verdict='预计衔接 · 请核实实际成交价' if gap<=1 else '可能恢复原价 · 间隔约 %.2f 小时'%(gap/3600))
