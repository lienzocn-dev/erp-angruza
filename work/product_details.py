"""Resolve seller-scoped listing details without relying on batch order."""
import re
import time
from .communication import Problem, require

FIELDS = ('title', 'status', 'available_quantity', 'price', 'currency_id')
LABELS = ('标题', '状态', '库存', '价格', '币种')


def products(get, uid, site, params, grid):
    global_shop = site == 'CBT'
    prefix = '/marketplace' if global_shop else ''
    listing = get(prefix + '/users/' + uid + '/items/search', params)
    require(str(listing.get('seller_id', uid)) == uid, '商品列表归属异常', 403)
    ids = listing['results']
    require(len(ids) <= 20 and all(re.fullmatch(site+r'[0-9]+', key) for key in ids))
    details = {}
    errors = {}
    deadline = time.monotonic() + 30
    blocked = False
    attributes = ('id', 'seller_id') + FIELDS

    def save(item, expected=None):
        if not isinstance(item, dict):
            return
        key = item.get('id')
        if key not in ids or (expected and expected != key):
            return
        if str(item.get('seller_id')) != uid:
            errors[key] = '无法核对卖家归属'
            return
        row = details.setdefault(key, {})
        row.update({k:item[k] for k in FIELDS if item.get(k) not in (None, '')})
        errors.pop(key, None)

    if ids:
        try:
            batch = get('/items/bulk', dict(ids=','.join(ids),
                        attributes=','.join('body.'+key for key in attributes)))
            if isinstance(batch,dict):
                batch = batch.get('results',batch.get('responses',[]))
            for entry in batch if isinstance(batch,list) else []:
                if not isinstance(entry,dict):
                    continue
                item = entry.get('body',entry)
                status = entry.get('status_code',entry.get('code'))
                if status is None or str(status)=='200':
                    save(item)
                elif isinstance(item,dict) and item.get('id') in ids:
                    errors[item['id']] = 'HTTP '+str(status) if str(status).isdigit() else '详情请求失败'
        except Problem as exc:
            blocked = getattr(exc,'upstream',None) in (401,403,429) or exc.status!=424 or '秒后可重试' in str(exc)
            errors = dict.fromkeys(ids,str(exc))

    for key in ids:
        if len(details.get(key,{})) == len(FIELDS):
            continue
        if blocked or errors.get(key) in ('HTTP 403','HTTP 401','HTTP 429','无法核对卖家归属'):
            continue
        if time.monotonic() >= deadline:
            errors[key]='补查超时，请刷新'
            continue
        try:
            save(get('/items/'+key,dict(attributes=','.join(attributes))),key)
        except Problem as exc:
            errors[key]=str(exc)
            if getattr(exc,'upstream',None) in (401,403,429) or exc.status!=424:
                blocked=True
                for missing in ids:
                    if missing not in details:
                        errors.setdefault(missing,'暂停补查 · '+str(exc))

    rows=[]
    missing=0
    for key in ids:
        item=details.get(key,{})
        absent=[label for field,label in zip(FIELDS,LABELS) if field not in item]
        note=''
        if absent:
            missing+=1
            note=errors.get(key) or '未返回'+'、'.join(absent)
        rows.append([key]+[item.get(field) for field in FIELDS]+[note or '已读取'])
    head='全球刊登 商品 状态 参考库存 价格 币种 详情读取' if global_shop else '刊登号 商品 状态 库存 单价 币种 详情读取'
    more=bool(ids) and params['offset']+len(ids)<listing['paging']['total']
    result=grid(head,rows,more)
    if missing:
        result.update(partial=True,notice=f'{missing} 条商品详情不完整，原因见详情读取列')
    return result
