from .communication import require, number, Problem
from .context import clean


def markets(get,uid):
    profile=get('/marketplace/users/'+uid)
    require(str(profile['user_id'])==uid,'主账号不匹配',403)
    options=[dict(id=number(m['user_id']),site=m['site_id'],mode=m.get('logistic_type',''))
             for m in profile['marketplaces']]
    return sorted(options,key=lambda m:m['site']!='MLM')


def select_market(get,uid,site,p):
    options=markets(get,uid) if site=='CBT' else [dict(id=uid,site=site,mode='')]
    require(options,'平台未返回站点子账号',424)
    selected=p.get('market') or options[0]['id']
    market=next((m for m in options if m['id']==selected),None)
    require(market,'站点账号不属于该店铺',403)
    return options,market


def orders(get,uid,site,p,grid):
    op=p['action']
    offset=int(p.get('offset',0))
    require(0<=offset<=100000000)
    options,market=select_market(get,uid,site,p)
    seller=market['id']
    prefix='/marketplace' if site=='CBT' else ''
    key=p.get('input','').strip()
    if key:
        order=get(prefix+'/orders/'+number(key))
        require(str(order['id'])==key,'订单号不匹配',403)
        groups=[order]
        more=False
    else:
        params=dict(limit=20,offset=offset)
        if prefix:
            params.update({'seller.id':seller,'site':market['site']})
        else:
            params.update(seller=uid,sort='date_desc')
        page=get(prefix+'/orders/search',params)
        groups=page['results']
        more=bool(groups) and offset+len(groups)<int(page['paging']['total'])
    records={}
    for group in groups:
        for order in group.get('orders',[group]):
            oid=number(order['id'])
            if not order.get('seller') or 'order_items' not in order:
                order=get(prefix+'/orders/'+oid)
            require(str(order['id'])==oid and str(order['seller']['id'])==seller,'订单与当前站点不匹配',403)
            records[oid]={'order':order}
    warning=''
    if op=='billing' and records:
        try:
            ids=list(records)
            for start in range(0,len(ids),10):
                part=ids[start:start+10]
                params=dict(order_ids=','.join(part))
                if prefix:
                    params['seller_id']=seller
                data=get('/billing/integration/group/ML/order/details',params)
                for entry in data['results']:
                    oid=str(entry['order_id'])
                    require(oid in part,'计费订单不匹配',403)
                    records[oid].setdefault('billing',[]).append(entry)
        except (Problem,KeyError,TypeError) as error:
            warning='订单已读取，部分费用未取得 · '+(str(error) if isinstance(error,Problem) else '计费响应缺少字段')
    rows=[]
    for oid,record in records.items():
        order=record['order']
        items=order.get('order_items') or []
        lines=[str((line.get('item') or {}).get('title') or (line.get('item') or {}).get('id') or '—')+' × '+str(line.get('quantity','—')) for line in items]
        row=[oid,order.get('date_created'),' / '.join(lines),order.get('status'),order.get('total_amount'),order.get('currency_id')]
        if op=='shipping':
            shipment=order.get('shipping') or {}
            row += [str(shipment['id']) if shipment.get('id') else None,shipment.get('status'),shipment.get('tracking_number')]
        elif op=='billing':
            charges=[v.get('charge_info') or {} for b in record.get('billing',[]) for v in b.get('details') or []]
            row += [', '.join(str(line['sale_fee']) for line in items if line.get('sale_fee') is not None) or None,
                    ' / '.join(str(c.get('transaction_detail') or c.get('detail_type') or '')+' '+str(c.get('detail_amount','—')) for c in charges) or None,
                    ', '.join(str(c['legal_document_number']) for c in charges if c.get('legal_document_number')) or None]
        else:
            row += [' / '.join(str(line.get(k) if line.get(k) is not None else '—') for line in items) for k in ('gross_price','unit_price')]
            row += [str((order.get('coupon') or {}).get('amount','—')),
                    ' / '.join(str((d.get('amounts') or {}).get('full','—')) for line in items for d in (line.get('discounts') or []) if isinstance(d,dict)) or None]
        rows.append(row)
    columns={'shipping':'运单号 物流状态 追踪号','billing':'商品销售费 账单费用 票据号','discounts':'商品原价合计 成交单价 订单券金额 商品折扣(每件)'}
    result=grid('订单号 下单时间 商品及数量 订单状态 订单金额 币种 '+columns[op],rows,more,warning)
    result.update(orderPage=True,fields=clean(records),markets=options,market=seller,partial=bool(warning))
    return result
