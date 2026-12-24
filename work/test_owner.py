import sqlite3
from ml_suite import owner_actions as live
from ml_suite.communication import inbox,Problem
from ml_suite.operations import handle

db=sqlite3.connect(':memory:')
store=dict(user_id=11,site_id='CBT',access_token='fixture')
fixtures={
 '/marketplace/questions/23':dict(id=23,seller_id=11,status='UNANSWERED',text='Hola'),
 '/marketplace/users/11':dict(user_id=11,marketplaces=[dict(user_id=22,site_id='MLM',logistic_type='remote')]),
 '/items/CBT12':dict(id='CBT12',seller_id=11,status='active',available_quantity=5),
 '/marketplace/orders/33':dict(id=33,seller=dict(id=22),shipping=dict(id=44)),
 '/marketplace/shipments/44':dict(id=44,status='ready_to_ship',mode='custom'),
 '/marketplace/messages/packs/36':dict(messages=[{'id':'55','from':{'user_id':23},'to':{'user_id':11},'text':'test'}],conversation_status=dict(status='active')),
 '/items/CBT12/marketplace_items':dict(item_id='CBT12',marketplace_items=[dict(item_id='MLM45')]),
 '/items/MLM45':dict(id='MLM45',seller_id=22,price=20,currency_id='MXN'),
 '/advertising/advertisers':dict(advertisers=[dict(site_id='MLM',advertiser_id=55)]),
 '/marketplace/advertising/MLM/advertisers/55/product_ads/campaigns/search':dict(results=[dict(id=66,name='demo',status='active',budget=10)])
}
def get(path,*args):return fixtures[path]
def denied(fn):
    try:fn()
    except Problem:return
    raise AssertionError('Expected rejection')
for payload in [dict(total=0,questions=None),dict(total=0,paging=None),[],dict(questions=[],paging=None)]:
    assert inbox(lambda *a:payload,'11','CBT',dict(action='questions'))['rows']==[]
for key in ('questions','results'):
    result=inbox(lambda *a:{key:[dict(id=23,seller_id=11,status='ANSWERED',text_translated='ok',answer='yes')], 'paging':None},'11','CBT',dict(action='questions'))
    assert result['rows'][0]['answer']=='yes' and result['rows'][0]['text']=='ok'
denied(lambda:inbox(lambda *a:dict(questions=[dict(id=23,seller_id=33,status='ANSWERED')]),'11','CBT',dict(action='questions')))
denied(lambda:handle(lambda:db,lambda db:dict(owner=False),lambda db:[store],dict(uid='11',action='commit_live')))
sent=[]
def submit(token,action):
    sent.append(action)
    return 'accepted','ok'
def run(p,user='1',fn=submit):
    return live.process(lambda:db,user,store,p,get,fn)
def review(kind,target,**fields):
    p=dict(action='review_live',kind=kind,id=target,**fields)
    seen=len(sent)
    plan=run(p)
    assert len(sent)==seen
    return dict(p,action='commit_live',ticket=plan['ticket'],confirm='确认提交 '+target)
p=review('question','23',text='hola',last='23')
denied(lambda:run(p,'2'))
denied(lambda:run(dict(p,text='changed')))
denied(lambda:run(dict(p,confirm='')))
assert not sent
run(p)
denied(lambda:run(p))
denied(lambda:run(review('question','23',text='hola',last='23')))
assert len(sent)==1 and sent[0]['path']=='/marketplace/answers'
p=review('stock','CBT12',value='6')
fixtures['/items/CBT12']['available_quantity']=8
denied(lambda:run(p))
run(review('stock','CBT12',value='6'))
run(review('thread','36',last='55',text='hello'))
run(review('tracking','33',carrier='demo',value='XX123',url='https://example.org/test'))
run(review('global_discount','CBT12',local='MLM45',value='17',start='2027-01-01',end='2027-01-05'))
run(review('publish','CBT',market='MLM',quantity='5',title='test',category='CBT22',listing='gold_special',pictures='abc123',attributes='{"SELLER_SKU":"test"}',value='8'))
p=review('budget','66',account='MLM-55',offset='0',value='25')
assert run(p,fn=lambda *a:('unknown','timeout'))['state']=='unknown'
denied(lambda:run(review('budget','66',account='MLM-55',offset='0',value='25')))
assert len(sent)==6
print('PASS cross-border parsing, owner checks, review binding, stale data, simulation, replay, uncertain submission')
fixtures['/items/CBT12']['currency_id']='USD'
run(review('price','CBT12',local='MLM45',value='14.20'))
assert sent[-1]['body']=={'site_id':'MLM','logistic_type':'remote','price':14.2}
run(review('status','CBT12',value='paused'))
assert sent[-1]['path']=='/global/items/CBT12'
assert len(live.history(db,'11')['entries'])==9
assert live.history(db,'12')['entries']==[]
store['site_id']='MLM'
fixtures['/seller-promotions/users/11']=dict(results=[dict(id='C-MLM88',type='SELLER_COUPON_CAMPAIGN',budget=350)])
denied(lambda:review('coupon_budget','C-MLM88',offset='0',value='250'))
run(review('coupon_budget','C-MLM88',offset='0',value='400'))
fixtures['/items/MLM12']=dict(id='MLM12',seller_id=11,status='active',price=300,currency_id='MXN')
run(review('price','MLM12',value='200'))
run(review('discount','MLM12',value='180',start='2027-01-01',end='2027-01-05'))
fixtures['/orders/66']=dict(id=66,seller=dict(id=11))
fixtures['/orders/77']=dict(id=77,seller=dict(id=11))
run(review('note','77',value='test'))
print('PASS remote price and status, history isolation, local coupon budget, price, discount and order notes')
import base64
fixtures['/users/me']=dict(id=11,site_id='MLM',tags=['user_product_seller'])
run(review('publish','MLM',category='MLM12',title='demo',listing='gold_special',quantity='1',pictures='ABC123',attributes='{"GTIN":"123"}',value='20'))
assert sent[-1]['body']['family_name']=='demo' and sent[-1]['path']=='/items'
for subtype in ('amount','percent'):
    run(review('coupon','MLM',type=subtype,name='test',minimum='500',value='10',cap='50',budget='1000',start='2027-05-02',end='2027-05-10'))
    assert sent[-1]['body']['promotion_type']=='SELLER_COUPON_CAMPAIGN'
fixtures['/orders/88']=dict(id=88,seller=dict(id=11),pack_id=89)
pdf=base64.b64encode(b'%PDF-1.4\nfixture\n%%EOF').decode()
denied(lambda:review('invoice','88',pack='90',pdf=pdf,filename='sample.pdf'))
p=review('invoice','88',pack='89',pdf=pdf,filename='sample.pdf')
denied(lambda:run(dict(p,pdf=base64.b64encode(b'%PDF-1.4\nchanged\n%%EOF').decode())))
run(p)
assert sent[-1]['pdf']==base64.b64decode(pdf)
class Fake:
    def open(self,request,timeout):
        assert b'fiscal_document' in request.data and b'%PDF-' in request.data
        assert request.full_url.endswith('/packs/89/fiscal_documents')
        raise TimeoutError()
live.urllib.request.build_opener=lambda *args:Fake()
assert live.send('fixture',sent[-1])[0]=='unknown'
print('PASS local listings, coupons, invoice binding and mocked multipart transport')
store['site_id']='CBT'
run(review('campaign','MLM-55',name='demo',value='30',roas='4'))
assert sent[-1]['body']['roas_target']==4
denied(lambda:review('campaign','MLM-54',name='demo',value='30',roas='4'))
fixtures['/marketplace/advertising/MLM/advertisers/55/product_ads/campaigns/search']['results'][0]['id']=99
run(review('campaign_status','99',account='MLM-55',offset='0',value='paused'))
assert sent[-1]['body']=={'status':'paused'}
print('PASS campaign creation, advertiser mismatch and campaign pause')
