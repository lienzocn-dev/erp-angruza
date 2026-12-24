"""Read-only Global Selling queries. Validate seller relationships before joining data."""
import datetime as dt
import re
from decimal import Decimal
from .communication import Problem, number, require


def stores(get, uid):
    profile = get('/marketplace/users/' + uid)
    require(str(profile['user_id']) == uid, '主账号不匹配', 403)
    return {number(m['user_id']): m['site_id'] for m in profile['marketplaces']}


def products(get, uid, params, grid):
    data = get('/marketplace/users/' + uid + '/items/search', params)
    require(str(data['seller_id']) == uid, '商品列表归属异常', 403)
    ids = data['results']
    require(len(ids) <= 20 and all(re.fullmatch('CBT[0-9]+', key) for key in ids))
    details = {}
    notice = ''
    if ids:
        try:
            batch = get('/items', {'ids': ','.join(ids), 'attributes': 'id,seller_id,title,status,available_quantity,price,currency_id'})
        except Problem as error:
            if error.status != 424:
                raise
            batch = []
            notice = str(error)
        for entry in batch:
            if entry.get('code') != 200:
                continue
            item = entry['body']
            require(item['id'] in ids and str(item['seller_id']) == uid, '商品归属异常', 403)
            details[item['id']] = [item.get(k) for k in ('title','status','available_quantity','price','currency_id')]
    rows = [[key] + details.get(key, ['详情不可用', None, None, None, None]) for key in ids]
    result = grid('全球刊登 商品 状态 参考库存 价格 币种', rows,
                  bool(ids) and params['offset'] + len(ids) < data['paging']['total'])
    if len(details) < len(ids):
        result.update(partial=True, notice=f'{len(ids)-len(details)} 条详情不可用 · ' + (notice or '平台未返回完整详情'))
    return result


def campaigns(get, value, params, grid):
    accounts = get('/advertising/advertisers', {'product_id':'PADS'}, {'Api-Version':'1'})['advertisers']
    options = {}
    for account in accounts:
        site = account['site_id']
        require(re.fullmatch('[A-Z]{3}', site))
        aid = number(account['advertiser_id'])
        options[site + '-' + aid] = [site, aid, account.get('advertiser_name')]
    if not value:
        return grid('查询编号 站点 广告主 名称', [[key]+row for key,row in options.items()],
                    notice='输入查询编号查看近 7 天广告活动，例如 MLM-12345。')
    require(value in options, '请使用本店列表中的查询编号', 403)
    site, aid, _ = options[value]
    today = dt.datetime.now(dt.timezone.utc).date()
    path = f'/marketplace/advertising/{site}/advertisers/{aid}/product_ads/campaigns/search'
    query = dict(params, date_from=str(today-dt.timedelta(days=6)), date_to=str(today), metrics='prints,clicks,cost,acos')
    data = get(path, query, {'api-version':'2'})
    rows = []
    for campaign in data['results']:
        metrics = campaign.get('metrics') or {}
        rows.append([str(campaign['id']),campaign['name'],campaign['status'],campaign.get('budget')] +
                    [metrics.get(key) for key in ('prints','clicks','cost','acos')])
    return grid('活动编号 名称 状态 预算 展示 点击 花费 ACOS',rows,
                params['offset']+20 < data.get('paging',{}).get('total',0),notice=site+' · 近 7 天（UTC 日期） · 账户原币')


def visits(get, uid, key, grid):
    require(re.fullmatch('CBT[0-9]+', key), '请输入 CBT 全球刊登号')
    item = get('/items/' + key)
    require(item['id']==key and str(item['seller_id'])==uid,'刊登归属异常',403)
    mapping = get('/items/'+key+'/marketplace_items')
    require(mapping['item_id']==key,'刊登映射异常',403)
    rows = []
    errors = []
    for local in mapping['marketplace_items']:
        lid = local['item_id']
        require(re.fullmatch('[A-Z]{3}[0-9]+',lid) and lid[:3]==local['site_id'] and lid[:3]!='CBT')
        try:
            data = get('/items/'+lid+'/visits/time_window',dict(last=7,unit='day'))
            rows.append([lid[:3],lid,data['total_visits']])
        except Problem as error:
            rows.append([lid[:3],lid,None])
            errors.append(lid+' · '+str(error))
    result = grid('站点 当地刊登 近7日访问量', rows, notice='；'.join(errors) or '访问数据可能延迟 48 小时')
    result['partial'] = bool(errors)
    return result


def query(get, uid, op, value, params, grid):
    if op=='items':
        return products(get,uid,params,grid)
    if op=='ads':
        return campaigns(get,value,params,grid)
    if op=='metrics':
        return visits(get,uid,value.upper(),grid)
    require(op in ('shipping','billing','discounts'),'跨境查询类型无效')
    oid = number(value)
    children = stores(get,uid)
    order = get('/marketplace/orders/'+oid)
    seller = number(order['seller']['id'])
    require(str(order['id'])==oid and seller in children,'订单与站点子账号不匹配',403)
    if op=='shipping':
        sid = (order.get('shipping') or {}).get('id')
        if not sid:
            return grid('订单 状态',[[oid,order.get('status')]],notice='暂无运单')
        sid = number(sid)
        shipment = get('/marketplace/shipments/'+sid)
        require(str(shipment['id'])==sid,'运单不匹配',403)
        return grid('订单 订单状态 运单 物流状态 子状态 追踪号 更新时间',
                    [[oid,order.get('status'),sid]+[shipment.get(k) for k in ('status','substatus','tracking_number','last_updated')]])
    rows = []
    if op=='billing':
        data = get('/billing/integration/group/ML/order/details',dict(order_ids=oid,seller_id=seller))
        for record in data['results']:
            require(str(record['order_id'])==oid,'账单订单不匹配',403)
            for detail in record.get('details') or []:
                charge = detail['charge_info']
                rows.append([oid,children[seller]]+[charge.get(k) for k in ('transaction_detail','detail_type','detail_amount','legal_document_number','legal_document_status')])
        return grid('订单 站点 费用 类型 金额 票据编号 单据状态',rows,notice='平台计费明细 · 金额按账单原币显示')
    for line in order['order_items']:
        qty = int(line['quantity'])
        gross = line.get('gross_price')
        discount = None
        if gross is not None:
            discount = str(Decimal(str(gross))-Decimal(str(line['unit_price']))*qty)
        elif isinstance(line.get('discounts'),list):
            discount = str(sum(Decimal(str(d['amounts']['full'])) for d in line['discounts'])*qty)
        rows.append([line['item']['id'],qty,gross,line['unit_price'],discount,line.get('currency_id',order.get('currency_id'))])
    return grid('商品 数量 原价合计 成交单价 优惠合计 币种',rows,notice='按订单商品计算，空值表示平台未提供折扣依据。')
