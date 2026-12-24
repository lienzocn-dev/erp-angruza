"""Server-side plans. No path, verb or raw payload is accepted from the browser."""
import base64
import hashlib
import json
import re
import secrets
import time
import urllib.error
import urllib.request
from datetime import date
from decimal import Decimal
from .communication import Problem, require, preview, number, NoRedirect
from .safety import reads, digest

SCHEMA = """CREATE TABLE IF NOT EXISTS ml_owner_actions(
 ticket TEXT PRIMARY KEY, actor TEXT NOT NULL, shop TEXT NOT NULL,
 kind TEXT NOT NULL, target TEXT NOT NULL, fingerprint TEXT NOT NULL,
 issued BIGINT NOT NULL, state TEXT NOT NULL, note TEXT NOT NULL)"""


def money(value):
    require(re.fullmatch(r'[0-9]{1,9}(?:\.[0-9]{1,2})?',value) and Decimal(value)>0,'金额须为正数，最多两位小数')
    return float(value)


def plan(get, uid, site, p):
    kind, target = p['kind'],p['id']
    global_shop = site == 'CBT'
    prefix = '/marketplace' if global_shop else ''
    headers = {}
    method = 'POST'
    before = {}
    if kind=='invoice':
        require(not global_shop,'仅接入本土销售发票')
        number(target)
        order=get('/orders/'+target)
        require(str(order['id'])==target and str(order['seller']['id'])==uid,'订单归属异常',403)
        pack=number(order.get('pack_id'))
        require(pack==number(p['pack']),'包裹号与订单不符',409)
        pdf=base64.b64decode(p['pdf'],validate=True)
        require(len(pdf)<=1000000 and pdf.startswith(b'%PDF-') and b'%%EOF' in pdf[-1024:],'请使用 1 MB 以内的 PDF 发票')
        path='/packs/'+pack+'/fiscal_documents'
        before=dict(order=target,pack=pack)
        body=dict(filename=p['filename'],size=len(pdf),sha256=hashlib.sha256(pdf).hexdigest())
    elif kind=='coupon':
        require(not global_shop and target==site and 0<len(p['name'].strip())<=60)
        start,end=date.fromisoformat(p['start']),date.fromisoformat(p['end'])
        require(start<=end,'日期范围无效')
        body=dict(promotion_type='SELLER_COUPON_CAMPAIGN',name=p['name'].strip(),
                  min_purchase_amount=money(p['minimum']),budget=money(p['budget']),
                  start_date=start.isoformat()+'T00:00:00',finish_date=end.isoformat()+'T23:59:59')
        if p['type']=='amount':
            body.update(sub_type='FIXED_AMOUNT',fixed_amount=money(p['value']))
            require(body['fixed_amount']<body['min_purchase_amount'],'减免金额须低于门槛')
        else:
            require(p['type']=='percent' and p['value'].isdigit() and 0<int(p['value'])<100,'请填写有效折扣百分比')
            body.update(sub_type='FIXED_PERCENTAGE',fixed_percentage=int(p['value']),max_purchase_amount=money(p['cap']))
        path='/seller-promotions/promotions?app_version=v2'
    elif kind=='publish':
        require(target==site and site in ('CBT','MLA','MLM'))
        if global_shop:
            account=get('/marketplace/users/'+uid)
            require(str(account['user_id'])==uid and any(
                m['site_id']==p['market'] and m['logistic_type']=='remote'
                for m in account['marketplaces']),'请核对远程销售站点',403)
        require(re.fullmatch(site+'[0-9]+',p['category']) and 1<=len(p['title'].strip())<=120,'请核对类目、标题')
        require(re.fullmatch('[1-9][0-9]{0,5}',p['quantity']),'库存须为正整数')
        pictures=p['pictures'].split(',')
        require(1<=len(pictures)<=12 and all(re.fullmatch('[a-zA-Z0-9_-]{5,100}',v) for v in pictures),'请填写美客多图片编号')
        attributes=json.loads(p['attributes'])
        require(isinstance(attributes,dict) and attributes and all(
            re.fullmatch('[A-Z0-9_]+',k) and isinstance(v,str) and 0<len(v)<=200
            for k,v in attributes.items()),'请使用属性编号和字符串值')
        require(p['listing'] in ('gold_special','gold_pro'),'请核对刊登类型')
        path='/global/items'
        body=dict(sites_to_sell=[dict(site_id=p.get('market'),logistic_type='remote')],
                  title=p['title'].strip(),category_id=p['category'],price=money(p['value']),
                  currency_id='USD',condition='new',listing_type_id=p['listing'],
                  available_quantity=int(p['quantity']),pictures=[dict(id=v) for v in pictures],
                  attributes=[dict(id=k,value_name=v) for k,v in attributes.items()])
        if not global_shop:
            path='/items'
            body.pop('sites_to_sell')
            body['currency_id']={'MLM':'MXN','MLA':'ARS'}[site]
            body['buying_mode']='buy_it_now'
            profile=get('/users/me')
            require(str(profile['id'])==uid and profile['site_id']==site,'站点不匹配',403)
            if 'user_product_seller' in (profile.get('tags') or []):
                body['family_name']=body.pop('title')
    elif kind=='global_discount':
        from .crossborder import stores
        require(global_shop and re.fullmatch('CBT[0-9]+',target))
        local=p['local']
        require(re.fullmatch('[A-Z]{3}[0-9]+',local))
        mapping=get('/items/'+target+'/marketplace_items')
        require(mapping['item_id']==target and any(r['item_id']==local for r in mapping['marketplace_items']),'当地刊登与全球刊登不匹配',403)
        item=get('/items/'+local)
        seller=number(item['seller_id'])
        require(item['id']==local and stores(get,uid).get(seller)==local[:3],'当地刊登不属于本店',403)
        price=money(p['value'])
        require(item.get('currency_id') and price<float(item['price']),'请核对币种和折扣价')
        start,end=date.fromisoformat(p['start']),date.fromisoformat(p['end'])
        require(start<=end,'日期范围无效')
        before=dict(item=local,seller=seller,price=item['price'],currency=item['currency_id'])
        path='/marketplace/seller-promotions/items/'+local+'?user_id='+seller
        headers={'version':'v2'}
        body=dict(deal_price=price,start_date=start.isoformat()+'T00:00:00',
                  finish_date=end.isoformat()+'T23:59:59',promotion_type='PRICE_DISCOUNT')
    elif kind in ('thread','question'):
        path, body = preview(get,uid,site,p)
        before = {'最后消息':p['last']}
    elif kind in ('stock','price','status','discount'):
        require(re.fullmatch(site+r'[0-9]+',target),'请核对刊登站点')
        item = get('/items/'+target)
        require(item['id']==target and str(item['seller_id'])==uid,'商品不属于本店',403)
        require(item.get('status') in ('active','paused'),'商品状态不允许变更')
        before = {key:item.get(key) for key in ('title','status','price','currency_id','available_quantity','last_updated')}
        path = ('/global/items/' if global_shop else '/items/')+target
        method = 'PUT'
        if kind=='stock':
            require(not item.get('variations') and (item.get('shipping') or {}).get('logistic_type')!='fulfillment','变体和 Full 仓库存请在平台核对')
            require(re.fullmatch('[0-9]{1,7}',p['value']),'库存必须是非负整数')
            body = {'available_quantity':int(p['value'])}
        elif kind=='status':
            require(p['value'] in ('active','paused'),'请选择暂停或恢复')
            body = {'status':p['value']}
        elif kind=='price' and global_shop:
            from .crossborder import stores
            local=p['local']
            require(re.fullmatch('[A-Z]{3}[0-9]+',local))
            mapping=get('/items/'+target+'/marketplace_items')
            require(mapping['item_id']==target and any(m['item_id']==local for m in mapping['marketplace_items']),'当地刊登映射不匹配',403)
            listing=get('/items/'+local)
            seller=number(listing['seller_id'])
            account=get('/marketplace/users/'+uid)
            require(listing['id']==local and str(account['user_id'])==uid and any(
                str(m['user_id'])==seller and m['site_id']==local[:3] and m['logistic_type']=='remote'
                for m in account['marketplaces']),'仅支持本店远程物流刊登',403)
            require(item.get('currency_id')=='USD' and not item.get('variations') and not listing.get('price_automation'),'请核对美元价格、变体及自动调价状态')
            before.update(local=local,local_price=listing['price'],local_currency=listing['currency_id'])
            body=dict(site_id=local[:3],logistic_type='remote',price=money(p['value']))
        elif kind=='price':
            require(not global_shop and not item.get('variations') and item.get('currency_id') in ('MXN','ARS'),'请在平台核对价格及币种')
            body = {'price':money(p['value'])}
        else:
            require(not global_shop and item.get('price') and item.get('currency_id') in ('MXN','ARS'),'请核对本土价格')
            price = money(p['value'])
            require(price<float(item['price']),'折扣价须低于当前价')
            start,end = date.fromisoformat(p['start']),date.fromisoformat(p['end'])
            require(start<=end,'日期范围无效')
            method='POST'
            path='/seller-promotions/items/'+target+'?app_version=v2'
            body=dict(deal_price=price,start_date=start.isoformat()+'T00:00:00',
                      finish_date=end.isoformat()+'T23:59:59',promotion_type='PRICE_DISCOUNT')
        require(not all(item.get(k)==v for k,v in body.items()),'与现有数据一致')
    elif kind in ('tracking','note'):
        number(target)
        order=get(prefix+'/orders/'+target)
        require(str(order['id'])==target,'订单编号不匹配',403)
        seller=number(order['seller']['id'])
        if global_shop:
            from .crossborder import stores
            require(seller in stores(get,uid),'订单归属不匹配',403)
        else:
            require(seller==uid,'订单归属不匹配',403)
        if kind=='note':
            require(not global_shop and 0<len(p['value'].strip())<=300,'请输入本土订单备注')
            path='/orders/'+target+'/notes'
            body={'note':p['value'].strip()}
        else:
            require(global_shop,'仅支持跨境自配送')
            sid=number(order['shipping']['id'])
            shipment=get('/marketplace/shipments/'+sid)
            require(str(shipment['id'])==sid and (shipment.get('mode') or (shipment.get('logistic') or {}).get('mode'))=='custom','仅可登记自配送运单')
            require(not shipment.get('tracking_number') and not shipment.get('tracking_id') and shipment.get('status')=='ready_to_ship','运单已有追踪号或尚不可发货')
            require(re.fullmatch('[A-Za-z0-9_-]{3,80}',p['value']) and re.fullmatch(r'https://[A-Za-z0-9./_?=&%-]{4,300}',p['url']) and 0<len(p['carrier'].strip())<=80,'请核对承运商、单号和 HTTPS 链接')
            before={'shipment':sid,'status':shipment['status']}
            path='/marketplace/shipments/'+sid+'/tracking'
            body=dict(tracking_id=p['value'],tracking_url=p['url'],carrier=p['carrier'].strip())
    elif kind=='coupon_budget':
        require(not global_shop and re.fullmatch('C-'+site+'[0-9]+',target),'优惠券与站点不匹配')
        offset=int(p['offset'])
        require(0<=offset<=10000)
        data=get('/seller-promotions/users/'+uid,dict(offset=offset,limit=20,app_version='v2'))
        coupon=next((r for r in data['results'] if r.get('id')==target and r.get('type')=='SELLER_COUPON_CAMPAIGN'),None)
        require(coupon and coupon.get('budget') is not None,'当前优惠券预算不可核实',409)
        before=dict(name=coupon.get('name'),budget=coupon['budget'],site=site)
        body=dict(promotion_type='SELLER_COUPON_CAMPAIGN',budget=money(p['value']))
        require(body['budget']>float(before['budget']),'仅支持增加券预算')
        method='PUT'
        path='/seller-promotions/promotions/'+target+'?app_version=v2'
    elif kind=='campaign':
        require(global_shop,'仅支持跨境广告主')
        from .crossborder import campaigns
        from .operations import grid
        accounts=campaigns(get,'',{},grid)
        account=next((r for r in accounts['rows'] if r[0]==target),None)
        require(account is not None,'广告主归属不符',403)
        require(0<len(p['name'].strip())<=60,'请核对广告活动名称')
        before=dict(site=account[1],advertiser=account[2],name=account[3])
        path=f'/marketplace/advertising/{account[1]}/advertisers/{account[2]}/product_ads/campaigns'
        headers={'api-version':'2'}
        body=dict(name=p['name'].strip(),budget=money(p['value']),strategy='profitability',
                  channel='marketplace',roas_target=money(p['roas']),status='active')
    elif kind in ('budget','campaign_status'):
        require(global_shop,'仅接入跨境广告预算')
        number(target)
        from .crossborder import campaigns
        from .operations import grid
        offset=int(p['offset'])
        require(0<=offset<=10000)
        results=campaigns(get,p['account'],dict(offset=offset,limit=20),grid)
        row=next((r for r in results['rows'] if r[0]==target),None)
        require(row and row[3] is not None,'广告活动已变化，请刷新',409)
        market=p['account'].split('-')[0]
        before=dict(account=p['account'],name=row[1],status=row[2],budget=row[3])
        method='PUT'
        path=f'/marketplace/advertising/{market}/product_ads/campaigns/{target}'
        headers={'api-version':'2'}
        if kind=='budget':
            body={'budget':money(p['value'])}
            require(body['budget']!=row[3],'预算无变化')
        else:
            require(row[2] in ('active','paused') and p['value'] in ('active','paused') and row[2]!=p['value'],'投放状态已变化')
            body={'status':p['value']}
    else:
        raise Problem('未接入该操作')
    return dict(method=method,path=path,body=body,headers=headers,before=before)


def send(token, action):
    content_type='application/json'
    payload=json.dumps(action['body']).encode()
    if 'pdf' in action:
        boundary=secrets.token_hex(24)
        content_type='multipart/form-data; boundary='+boundary
        payload=(f'--{boundary}\r\nContent-Disposition: form-data; name="fiscal_document"; filename="invoice.pdf"\r\nContent-Type: application/pdf\r\n\r\n'.encode()
                 +action['pdf']+f'\r\n--{boundary}--\r\n'.encode())
    request=urllib.request.Request('https://api.mercadolibre.com'+action['path'],
        data=payload,method=action['method'],
        headers={'Authorization':'Bearer '+token,'Content-Type':content_type,**action['headers']})
    try:
        with urllib.request.build_opener(NoRedirect()).open(request,timeout=15) as response:
            if response.status in (200,201,204):
                return 'accepted','平台已接收，请刷新核对'
    except urllib.error.HTTPError as error:
        if error.code in (400,401,403,404,405,409,422,429):
            return 'rejected','平台拒绝 · HTTP '+str(error.code)
    except OSError:
        pass
    return 'unknown','结果待核对，请到美客多核实，切勿重复提交'


def process(dbopen,actor,store,p,get,submit=send):
    uid=str(store['user_id'])
    kind,target=p['kind'],p['id']
    require(p['action'] in ('review_live','commit_live'))
    require(not reads.paused(uid),'任务已暂停',409)
    action=plan(get,uid,store['site_id'],p)
    signature=digest([uid,store.get('app_id'),kind,target,action])
    now=int(time.time())
    with dbopen() as db:
        db.execute('begin immediate')
        db.execute(SCHEMA)
        if p['action']=='review_live':
            ticket=secrets.token_urlsafe(24)
            db.execute('insert into ml_owner_actions values(?,?,?,?,?,?,?,?,?)',
                       (ticket,actor,uid,kind,target,signature,now,'preview',''))
            return dict(ticket=ticket,before=action['before'],after=action['body'])
        ticket=p['ticket']
        require(p.get('confirm')=='确认提交 '+target,'请输入确认文字')
        record=db.execute('select issued from ml_owner_actions where ticket=? and actor=? and shop=? and fingerprint=? and state=?',
                          (ticket,actor,uid,signature,'preview')).fetchone()
        require(record and 0<=now-record[0]<180,'确认已失效或数据已变化，请重新核对',409)
        prior=db.execute("""select ticket from ml_owner_actions where shop=? and target=? and
            (state in ('sending','unknown') or (state='accepted' and fingerprint=? and issued>=?))""",
            (uid,target,signature,now-86400)).fetchone()
        require(not prior,'已有相同提交或等待核对的任务，请到平台核实',409)
        db.execute("update ml_owner_actions set state='sending',note='提交中或待核对' where ticket=?",(ticket,))
    if kind=='invoice':
        action['pdf']=base64.b64decode(p['pdf'],validate=True)
    try:
        state,note=submit(store['access_token'],action)
    except Exception:
        state,note='unknown','提交结果待核对，请先在平台检查'

    with dbopen() as db:
        db.execute('update ml_owner_actions set state=?,note=? where ticket=?',(state,note,ticket))
    return dict(state=state,note=note)


def history(db,uid):
    db.execute(SCHEMA)
    records=db.execute('''select issued,kind,target,state,note from ml_owner_actions
        where shop=? and state<>'preview' order by issued desc limit 50''',(uid,))
    return dict(entries=[[r[i] for i in range(5)] for r in records])
