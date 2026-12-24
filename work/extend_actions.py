from pathlib import Path
p=Path('work/owner_actions.py')
s=p.read_text().replace('import hashlib\n','')
s=s.replace("    if kind in ('thread','question'):", """    if kind=='publish':
        require(global_shop and target=='CBT','仅支持跨境远程自营刊登')
        account=get('/marketplace/users/'+uid)
        require(str(account['user_id'])==uid and any(
            m['site_id']==p['market'] and m['logistic_type']=='remote'
            for m in account['marketplaces']),'请核对远程销售站点',403)
        require(re.fullmatch('CBT[0-9]+',p['category']) and 1<=len(p['title'].strip())<=120,'请核对类目、标题')
        require(re.fullmatch('[1-9][0-9]{0,5}',p['quantity']),'库存须为正整数')
        pictures=p['pictures'].split(',')
        require(1<=len(pictures)<=12 and all(re.fullmatch('[a-zA-Z0-9_-]{5,100}',v) for v in pictures),'请填写美客多图片编号')
        attributes=json.loads(p['attributes'])
        require(isinstance(attributes,dict) and attributes and all(
            re.fullmatch('[A-Z0-9_]+',k) and isinstance(v,str) and 0<len(v)<=200
            for k,v in attributes.items()),'请使用属性编号和字符串值')
        require(p['listing'] in ('gold_special','gold_pro'),'请核对刊登类型')
        path='/global/items'
        body=dict(sites_to_sell=[dict(site_id=p['market'],logistic_type='remote')],
                  title=p['title'].strip(),category_id=p['category'],price=money(p['value']),
                  currency_id='USD',condition='new',listing_type_id=p['listing'],
                  available_quantity=int(p['quantity']),pictures=[dict(id=v) for v in pictures],
                  attributes=[dict(id=k,value_name=v) for k,v in attributes.items()])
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
    elif kind in ('thread','question'):""")
s=s.replace("    state,note=submit(store['access_token'],action)","""    try:
        state,note=submit(store['access_token'],action)
    except Exception:
        state,note='unknown','提交结果待核对，请先在平台检查'
""")
p.write_text(s)
p=Path('work/owner.js')
s=p.read_text().replace("  if(!globalShop){","""  if(globalShop){
   buttons.push(ownerButton('站点折扣','global_discount',row[0],[['local','当地刊登号'],['value','当地折扣价'],['start','开始日期','date'],['end','结束日期','date']]))
  }
  if(!globalShop){""")
p.write_text(s)
p=Path('work/build_owner.txt')
s=p.read_text().replace(" ('function actionsFor(row,d,tr){',",""" (" const all=$('shop').value==='*'","""+"'''"+""" $('newGlobal')?.remove()
 if(globalShop&&key==='items'){
  const create=ownerButton('新建跨境刊登','publish','CBT',[
   ['market','站点代码（例如 MLM）'],['category','CBT 类目编号'],['title','新品标题'],
   ['listing','刊登类型 gold_special 或 gold_pro'],['quantity','库存'],['value','价格 USD'],
   ['pictures','美客多图片编号（逗号分隔）'],['attributes','类目属性 JSON，例如 {"SELLER_SKU":"SKU01"}']])
  create.id='newGlobal'
  $('reload').after(create)
 }
 const all=$('shop').value==='*'"""+"'''"+"""),
 ('function actionsFor(row,d,tr){',""")
p.write_text(s)
