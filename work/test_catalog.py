import sqlite3,json
from ml_suite import owner_actions as live
from ml_suite.catalog_edit import edit
from ml_suite.operations import operations,Problem
db=sqlite3.connect(':memory:')
def deny(fn):
    try:fn()
    except Problem:return
    raise AssertionError('expected rejection')
for site in ('MLA','MLM','CBT'):
    key=site+'123'
    store=dict(user_id=11,site_id=site,access_token='mock')
    item=dict(id=key,seller_id=11,status='active',title='demo',sold_quantity=0,price=10,currency_id='USD' if site=='CBT' else 'MXN',category_id=site+'100',available_quantity=0,pictures=[dict(id='pic11'),dict(id='pic22')],shipping=dict(mode='me2',free_shipping=False),listing_type_id='gold_pro',attributes=[dict(id='BRAND',value_name='test')])
    def get(path,*args):
        if path=='/items/'+key:return item
        if path=='/items/MLM999':return dict(item,id='MLM999',seller_id=22,permalink='https://articulo.mercadolibre.com.mx/MLM-999')
        if path.endswith('/attributes'):return [dict(id=k,tags={}) for k in ['BRAND','SELLER_SKU','COLOR']]+[dict(id='LOCK',tags=dict(read_only=True))]
        if path.endswith('/sale_terms'):return [dict(id='MANUFACTURING_TIME',default_unit='días')]
        if path.endswith('/description'):return dict(plain_text='old')
        if path.endswith('/available_listing_types'):return [dict(id='gold_special')]
        if path.endswith('/marketplace_items'):return dict(item_id=key,marketplace_items=[dict(item_id='MLM999',site_id='MLM')])
        if path=='/marketplace/users/11':return dict(user_id=11,marketplaces=[dict(user_id=22,site_id='MLM',logistic_type='remote')])
        if path.endswith('/time_window'):return dict(total_visits=0)
        if path=='/items/bulk':return [dict(body=dict(id='MLM999',permalink='https://articulo.mercadolibre.com.mx/MLM-999'))]
        raise AssertionError(path)
    def data(group,field,value,local=''):
        return dict(id=key,kind='catalog_edit',action='review_live',section=group,code=field,value=value,local=local)
    def test(*args):return live.plan(get,'11',site,data(*args))['body']
    for section in ('base','attributes','pictures','variants','terms','shipping','types','description'):
        assert operations(get,'11',site,dict(id=key,action='catalog_fields',section=section))['rows']
    assert test('base','title','new')=={'title':'new'}
    assert test('base','price','3')=={'price':3}
    assert test('base','quantity','7')=={'available_quantity':7}
    assert test('attributes','SELLER_SKU','SKU01')['attributes'][0]['value_name']=='SKU01'
    assert test('attributes','clear-BRAND','clear')['attributes'][0]['value_name']==None
    deny(lambda:test('attributes','LOCK','x'))
    assert test('terms','MANUFACTURING_TIME','2')['sale_terms'][0]['value_name']=='2 días'
    assert test('types','listing','gold_special')=={'id':'gold_special'}
    assert test('pictures','pictures','pic22\npic11\nhttps://example.com/a.jpg')['pictures'][0]['id']=='pic22'
    if site=='CBT':
        assert test('base','status','paused','MLM999')==dict(status='paused',site_id='MLM',logistic_type='remote')
        deny(lambda:test('base','status','paused','MLM888'))
        assert test('description','desc','text','MLM999')['description']['plain_text']=='text'
        assert operations(get,'11',site,dict(action='storefront',id=key))['links']['MLM999'].endswith('MLM-999')
        assert operations(get,'11',site,dict(action='item_visits',input=key))['links']['MLM999'].endswith('MLM-999')
    else:
        assert test('description','desc','text')==dict(plain_text='text')
        assert test('shipping','free_shipping','yes')==dict(shipping=dict(free_shipping=True))
    item['sold_quantity']=2
    deny(lambda:test('base','title','other'))
    item['variations']=[dict(id=i,price=10,available_quantity=0,picture_ids=['pic11'],attribute_combinations=[dict(id='COLOR',value_name='color'+str(i))]) for i in [12,34]]
    assert test('variants','12-qty','9')['variations']==[dict(id=12,available_quantity=9),dict(id=34)]
    assert test('variants','12-remove','remove')['variations']==[dict(id=34)]
    assert len(test('variants','add_variant',json.dumps(dict(a_COLOR='blue',qty='2',price='3',images='pic11')))['variations'])==3
    deny(lambda:test('pictures','pictures','pic22'))
    sent=[]
    def run(p):return live.process(lambda:db,'1',store,p,get,lambda t,a:(sent.append(a) or ('accepted','ok')))
    p=data('variants','12-qty','5')
    plan=run(p)
    assert not sent
    p.update(action='commit_live',ticket=plan['ticket'])
    deny(lambda:run(p))
    p['confirm']='submit'
    item['variations'][0]['available_quantity']=2
    deny(lambda:run(p))
    item['variations'][0]['available_quantity']=0
    run(p)
    deny(lambda:run(p))
    assert len(sent)==1
    item['seller_id']=33
    deny(lambda:test('base','status','paused'))
print('All shops: edit fields, ownership, photos, links, variants, changes and replay OK')

