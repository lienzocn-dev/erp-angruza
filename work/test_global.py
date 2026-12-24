from ml_suite.operations import operations, Problem
records={
 '/marketplace/users/11':dict(user_id=11,marketplaces=[dict(user_id=22,site_id='MLM')]),
 '/marketplace/orders/33':dict(id=33,seller=dict(id=22),shipping=dict(id=44),order_items=[dict(item=dict(id='MLM123'),quantity=2,unit_price=440,gross_price=1562)]),
 '/marketplace/shipments/44':dict(id=44,status='ready_to_ship'),
 '/billing/integration/group/ML/order/details':dict(results=[dict(order_id=33,details=[dict(charge_info=dict(detail_amount=12))])]),
 '/advertising/advertisers':dict(advertisers=[dict(site_id='MLM',advertiser_id=55)]),
 '/marketplace/advertising/MLM/advertisers/55/product_ads/campaigns/search':dict(results=[dict(id=66,name='sample',status='active')]),
 '/marketplace/users/11/items/search':dict(seller_id=11,results=['CBT123'],paging=dict(total=25)),
 '/items':[dict(code=200,body=dict(id='CBT123',seller_id=11,title='fixture'))],
 '/items/CBT123':dict(id='CBT123',seller_id=11),
 '/items/CBT123/marketplace_items':dict(item_id='CBT123',marketplace_items=[dict(item_id='MLM123',site_id='MLM')]),
 '/items/MLM123/visits/time_window':dict(total_visits=34)
}
def get(path,*args):
    if path.startswith('/billing/'):assert args[0]['seller_id']=='22'
    return records[path]
def run(action,value=''):
    return operations(get,'11','CBT',dict(action=action,input=value))
assert run('items')['more']
assert run('ads')['rows'][0][0]=='MLM-55'
assert run('ads','MLM-55')['rows'][0][0]=='66'
assert run('metrics','CBT123')['rows'][0][2]==34
assert run('shipping','33')['rows'][0][3]=='ready_to_ship'
assert run('billing','33')['rows'][0][4]==12
assert run('discounts','33')['rows'][0][4]=='682'
records['/marketplace/orders/33']['seller']['id']=99
for action,value in [('shipping','33'),('billing','33'),('discounts','33'),('ads','MLM-999')]:
    try:run(action,value)
    except Problem as error:assert error.status==403
    else:raise AssertionError(action)
records['/items']=[]
assert run('items')['partial']
print('12 offline assertions passed')
