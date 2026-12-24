from ml_suite.operations import operations,Problem
def get(path):
 if path=='/items/CBT1/marketplace_items':return dict(item_id='CBT1',marketplace_items=[dict(item_id='MLM1'),dict(item_id='MLA1')])
 if path=='/marketplace/users/11':return dict(user_id=11,marketplaces=[dict(user_id=22,site_id='MLM'),dict(user_id=33,site_id='MLA')])
 key=path.split('/')[-1]
 return dict(id=key,seller_id={'CBT1':11,'MLM1':22,'MLA1':33,'MLM2':11}[key],price=20 if key=='MLM1' else 11,currency_id='USD' if key.startswith('CBT') else 'MXN',available_quantity=0)
def read(site,key,mode,local=''):
 return operations(get,'11',site,dict(action='listing_state',input=key,mode=mode,local=local))
assert read('MLM','MLM2','stock')['available_quantity']==0
assert read('CBT','CBT1','price')['choices']==['MLM1','MLA1']
assert read('CBT','CBT1','price','MLM1')['local_price']==20
assert read('CBT','CBT1','global_discount','MLA1')['local_price']==11
for args in [('CBT','CBT1','price','MLM2'),('MLM','MLM1','price')]:
 try:read(*args)
 except Problem as e:assert e.status==403
 else:raise AssertionError
print('listing current data and ownership OK')

