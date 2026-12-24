from ml_suite.operations import operations,Problem
for site in ('MLM','MLA','CBT'):
    seller='22' if site=='CBT' else '11'
    def get(path,p=None,h=None):
        if path=='/marketplace/users/11':
            return dict(user_id=11,marketplaces=[dict(user_id=22,site_id='MLM')])
        if path.endswith('/orders/search'):
            assert p.get('seller.id',p.get('seller'))==seller and p['offset']==20
            order=dict(id=9007199254740999,seller=dict(id=seller),order_items=[dict(item=dict(title='mock'),sale_fee=0,quantity=1,discounts=[dict(amounts=dict(full=5))])])
            return dict(results=[dict(orders=[order]) if site=='CBT' else order],paging=dict(total=50))
        if path.startswith('/billing/'):
            assert p['order_ids']=='9007199254740999'
            return dict(results=[dict(order_id=p['order_ids'],details=[dict(charge_info=dict(legal_document_number='ABC'))])])
        if 'seller-promotions' in path:
            assert path.endswith('/'+seller)
            if site=='CBT':assert h=={'version':'v2'}
            return dict(results=[])
        if path.endswith('time_window'):return dict(total_visits=0)
        if path.endswith('/items/search'):return dict(results=[site+'1'],paging=dict(total=1))
        if path=='/items/bulk':return [dict(body=dict(id=site+'1',seller_id=11,thumbnail='https://a.mlstatic.com/p.jpg',available_quantity=0,status='active',title='mock',price=1,currency_id='USD',token='secret'))]
        if path=='/items/'+site+'1':return dict(id=site+'1',seller_id=11)
        if path.endswith('marketplace_items'):return dict(item_id='CBT1',marketplace_items=[dict(item_id='MLM1',site_id='MLM')])
        raise AssertionError(path)
    def run(op,**kw):return operations(get,'11',site,dict(action=op,offset='20',**kw))
    for op in ('shipping','billing','discounts'):
        data=run(op)
        assert data['more'] and data['rows'][0][0]=='9007199254740999'
        if op=='billing':assert data['rows'][0][-1]=='ABC'
        if op=='discounts':assert data['rows'][0][-1]=='5'
    run('promos')
    if site=='CBT':
        try:run('promos',market='99')
        except Problem as e:assert e.status==403
        else:raise AssertionError
    assert run('item_visits',input=site+'1')['rows'][0][-1]==0
    item=run('items')['fields'][site+'1']
    assert item['thumbnail'].endswith('p.jpg') and item['token']!='secret'
print('orders images visits billing discounts promotions OK')
