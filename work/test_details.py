from ml_suite.operations import operations
from ml_suite.communication import Problem
for site in ('MLA','MLM','CBT'):
    keys=[site+'1',site+'2']
    def item(key):
        return dict(id=key,seller_id=11,title='demo',status='active',available_quantity=0,price=20,currency_id='USD')
    def fetch(path,params):
        if path.endswith('/items/search'):
            return dict(results=keys,seller_id=11,paging=dict(total=24))
        if path=='/items/bulk':
            assert 'body.available_quantity' in params['attributes']
            if mode=='denied':
                error=Problem('HTTP 403',424)
                error.upstream=403
                raise error
            if mode=='other':
                return [dict(body=dict(item(k),seller_id=22)) for k in keys]
            if mode=='partial':
                return [dict(status_code='200',body=item(keys[1]))]
            return dict(results=[dict(body=item(k)) for k in reversed(keys)])
        assert mode=='partial' and path=='/items/'+keys[0]
        return item(keys[0])
    for mode in ('partial','denied','other','complete'):
        result=operations(fetch,'11',site,dict(action='items'))
        assert result['more'] and [r[0] for r in result['rows']]==keys
        if mode in ('denied','other'):
            assert result['partial'] and all(r[1] is None for r in result['rows'])
        else:
            assert all(r[1:5]==['demo','active',0,20] for r in result['rows'])
print('PASS all three sites, reordered, missing status code, partial, denied, ownership, zero stock')
