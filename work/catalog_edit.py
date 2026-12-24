"""Build seller-scoped edit forms and re-build their allowed values before each write."""
import json,re
from .communication import require,Problem,number
from .order_pages import markets
from .safety import digest

def lookup(rows):
    return {str(x['id']):x for x in rows or [] if isinstance(x,dict) and x.get('id') is not None}

def text(v):
    return '' if v is None else str(v)

def name(a):
    return text(a.get('value_name') or a.get('value_id'))

def parse_list(value):
    out=[x.strip() for x in value.splitlines() if x.strip()]
    require(out and len(out)==len(set(out)),'请保留至少一张图片且不能重复')
    return out

def edit(get,uid,site,p,write=False):
    parent=p['id']
    require(re.fullmatch(re.escape(site)+r'\d+',parent),'刊登编号无效')
    global_shop=site=='CBT'
    local=p.get('local','')
    group=p.get('section','base')
    require(group in ('base','pictures','description','attributes','variants','terms','shipping','types','sites'))
    item=get('/items/'+parent,{'include_attributes':'all'})
    require(item['id']==parent and str(item['seller_id'])==uid,'商品不属于当前店铺',403)
    scope={}
    key=parent
    if group=='sites' or local:
        require(global_shop)
        links=get('/items/'+parent+'/marketplace_items')
        require(links['item_id']==parent,'站点映射不匹配',403)
        ids=[x['item_id'] for x in links['marketplace_items'] if re.fullmatch('[A-Z]{3}[0-9]+',x['item_id'])]
        if group=='sites':
            require(not write)
            return dict(sites=ids)
        require(local in ids,'站点与全球刊登不匹配',403)
        item=get('/items/'+local,{'include_attributes':'all'})
        account=next((m for m in markets(get,uid) if m['id']==text(item['seller_id']) and m['site']==local[:3]),None)
        require(item['id']==local and account and account['mode'] in ('remote','fulfillment'),'站点卖家或物流模式无法核对',403)
        scope=dict(site_id=local[:3],logistic_type=account['mode'])
        key=local
    path=('/global' if global_shop else '')+'/items/'+parent
    method='PUT'
    rows=[]
    builders={}
    status=item.get('status')
    cat=item.get('category_id','')
    shipping=item.get('shipping') or {}
    full=shipping.get('logistic_type')=='fulfillment' or scope.get('logistic_type')=='fulfillment'
    variants=item.get('variations') or []
    pictures=item.get('pictures') or []
    catalog=item.get('catalog_listing')
    sold=item.get('sold_quantity')
    lock='' if status=='active' else '当前刊登未激活，请先核对刊登状态'
    sales='' if sold==0 else ('平台未返回销量，无法确认修改资格' if sold is None else '已有销量，平台限制修改')
    managed='目录刊登由平台统一管理商品资料' if catalog else ''
    def add(code,label,old,build=None,reason='',kind='text',options=None,hint='',**extra):
        reason=reason or (lock if code!='status' else '')
        if not build and not reason:reason='平台未提供可用修改方式'
        row=dict(code=code,label=label,value=text(old),reason=reason,kind=kind,options=options or [],hint=hint,**extra)
        rows.append(row)
        if not reason:builders[code]=build
    def category(suffix):
        require(re.fullmatch('[A-Z]{3}[0-9]+',cat),'平台未返回有效类目')
        return get('/categories/'+cat+suffix)
    def qty(v):
        require(re.fullmatch('[0-9]{1,7}',v),'库存须为非负整数')
        return int(v)
    def price(v):
        from .owner_actions import money
        return money(v)
    def short(v,n=255):
        require(0<len(v)<=n and '\n' not in v,'请填写单行内容，最多 '+str(n)+' 个字符')
        return v
    if group=='base':
        add('title','商品标题',item.get('title'),lambda v:dict(title=short(v,255)),managed or sales or ('该商品使用产品系列名称，标题由平台生成' if item.get('family_name') else ''))
        add('status','刊登状态',status,lambda v:dict(status=v),'' if status in ('active','paused') else '仅销售中或暂停中的刊登可切换',options=[['active','激活'],['paused','暂停']])
        add('quantity','当前库存（件）',item.get('available_quantity'),lambda v:dict(available_quantity=qty(v)),
            '请在全球刊登调整共享库存' if local else 'Full 仓库存由平台管理' if full else '请在多规格中按规格调整' if variants else '平台未返回库存' if item.get('available_quantity') is None else '',hint='设为零可能暂停销售，跨境共享库存会影响多个站点')
        currency=item.get('currency_id')
        add('price','价格 · '+text(currency),item.get('price'),lambda v:dict(price=price(v)),
            '请用下方远程站点调价，先核对当地价与美元价' if local else '正在自动调价，请先在平台关闭' if item.get('price_automation') or 'price_automation' in (item.get('tags') or []) else '请在多规格中调整价格' if variants else '当前币种或价格缺失' if not currency or item.get('price') is None else '',hint='跨境全球价可能影响多个销售站点' if global_shop else '')
        add('category','商品类目',cat,reason='更换类目需要重新校验商品资料，当前编辑器不支持迁移类目')
        add('sold','已售数量',sold,reason='由平台根据真实交易统计')
    elif group=='description':
        if global_shop and not local:
            add('desc','商品描述','',reason='请在上方选择具体站点，再编辑该站点语言的描述')
        else:
            try:
                d=get(('/marketplace' if global_shop else '')+'/items/'+parent+'/description',scope)
                require(isinstance(d,dict) and isinstance(d.get('plain_text'),str),'平台未返回纯文本描述')
            except Problem as e:
                if getattr(e,'upstream',None)!=404:raise
                d={'plain_text':''}
                method='POST'
            if not global_shop:path+='/description?api_version=2'
            def desc(v):
                require(not re.search(r'</?[a-zA-Z][^>]*>',v),'描述仅支持纯文本')
                return dict(description=dict(plain_text=v)) if global_shop else dict(plain_text=v)
            add('desc','商品描述',d['plain_text'],desc,managed,'textarea',hint='请使用销售站点语言，支持换行')
    elif group=='pictures':
        imgs=[dict(id=x.get('id'),src=x.get('secure_url') or x.get('url')) for x in pictures]
        def pics(v):
            ids=parse_list(v)
            used={i for x in variants for i in x.get('picture_ids') or []}
            require(used.issubset(ids),'图片仍被规格引用，请先在多规格中更换关联图片')
            data=[]
            for i in ids:
                if re.fullmatch(r'[A-Za-z0-9_-]{4,120}',i):data.append(dict(id=i))
                else:
                    require(re.fullmatch(r'https://[a-zA-Z0-9.-]+\.[A-Za-z]{2,}/[^\s?#]+',i),'请输入图片编号或公开 HTTPS 图片直链，不包含签名和查询参数')
                    data.append(dict(source=i))
            return dict(pictures=data)
        add('pictures','图片顺序 · 第一张为主图','\n'.join(text(x['id']) for x in imgs),pics,managed or ('原图编号不完整，无法安全保留原图' if any(not x['id'] for x in imgs) else ''),'pictures',images=imgs)
    elif group=='shipping':
        if global_shop:
            add('mode','配送模式',scope.get('logistic_type') or shipping.get('logistic_type'),reason='请先选择站点' if not local else '站点参数用于定位已有物流刊登，无法据此确认可转仓或切换履约方式')
        else:
            why='Full 仓由平台管理配送' if full else ''
            mode=shipping.get('mode')
            add('mode','配送模式',mode,lambda v:dict(shipping=dict(mode=v)),why or ('平台未返回配送方式' if not mode else ''),options=[['me1','Mercado Envíos 1'],['me2','Mercado Envíos 2'],['not_specified','与卖家协商']],hint='需具备对应承运方式和类目资格，切换可能改变运费')
            for k,label in [('local_pick_up','支持自提'),('free_shipping','卖家包邮')]:
                add(k,label,'yes' if shipping.get(k) else 'no',lambda v,k=k:dict(shipping={k:v=='yes'}),why or ('未返回该配送配置' if k not in shipping else ''),options=[['yes','是'],['no','否']],hint='包邮可能产生卖家承担的运费')
    elif group=='types':
        types=get('/items/'+key+'/available_listing_types')
        options=[[k,x.get('name') or k] for k,x in lookup(types).items() if k!=item.get('listing_type_id')]
        if global_shop and local:path='/global/items/'+local
        path+='/listing_type'
        method='PUT' if global_shop else 'POST'
        add('listing','刊登类型',item.get('listing_type_id'),lambda v:dict(id=v),'平台没有返回其他可选类型' if not options else '',options=options,hint='可能改变销售费用，平台限制切换次数')
    elif group in ('terms','attributes','variants'):
        terms=group=='terms'
        field='sale_terms' if terms else 'attributes'
        current=lookup(item.get(field))
        try:
            schema=lookup(category('/'+field))
            failure=''
        except Problem as e:
            schema={}
            failure='类目规则读取失败 · '+str(e)
        def attribute(k,x,old,code,wrap,label=''):
            tags=x.get('tags') or {}
            val=old.get('value_id')
            choices=[[text(y['id']),y.get('name') or text(y['id'])] for y in x.get('values') or [] if y.get('id') is not None]
            select=x.get('value_type') in ('list','boolean') and bool(choices)
            reason=failure or ('该类目未返回此字段的编辑规则' if not x else '类目将该属性标为只读' if any(tags.get(t) for t in ('read_only','hidden','fixed','deprecated')) else '多值属性需要成组修改，本编辑器尚未支持' if len(old.get('values') or [])>1 else '')
            if k=='ITEM_CONDITION':reason=reason or sales
            if k=='MANUFACTURING_TIME' and (full or 'self_service_in' in (shipping.get('tags') or [])):reason='Full 仓或 Flex 配送不支持备货时间'
            def make(v):
                if k=='MANUFACTURING_TIME':
                    require(re.fullmatch('[1-9][0-9]*',v),'请填写正整数天数')
                    v+=' '+(x.get('default_unit') or 'días')
                return wrap(dict(id=k,**({'value_id':v} if select else {'value_name':short(v,500)})))
            title={'SELLER_SKU':'商家 SKU','BRAND':'品牌','MODEL':'型号','COLOR':'颜色','SIZE':'尺寸','MATERIAL':'材质','MANUFACTURING_TIME':'备货时间（天）','WARRANTY_TIME':'保修时长','WARRANTY_TYPE':'保修类型','GTIN':'商品条码','ITEM_CONDITION':'商品成色'}.get(k,x.get('name') or k)
            oldval=text(val) if select and val is not None else name(old)
            if k=='MANUFACTURING_TIME':oldval=oldval.split(' ')[0]
            add(code,label+title+' · '+k,oldval,make,reason or (managed if not terms and k!='SELLER_SKU' else ''),options=choices if select else [],hint='现值：'+name(old) if name(old) else '类目可选字段')
        if group!='variants':
            for k in dict.fromkeys([*current,*schema]):
                x=schema.get(k,{})
                if k not in current and (x.get('tags') or {}).get('hidden'):continue
                if variants and k=='SELLER_SKU':
                    add(k,'商家 SKU',name(current.get(k,{})),reason='请在多规格中逐个设置 SKU')
                    continue
                attribute(k,x,current.get(k,{}),k,lambda a:{field:[a]})
            if terms and 'MANUFACTURING_TIME' not in schema and 'MANUFACTURING_TIME' not in current:add('time','备货时间','',reason=failure or '当前类目未开放备货时间')
            if not rows:add('none','商品属性','',reason=failure or '平台未提供属性')
        else:
            indexed=lookup(variants)
            require(len(indexed)==len(variants),'规格编号不全，已停止修改以免丢失规格')
            def variation(vid,patch):
                return dict(variations=[dict(id=x['id'],**(patch if k==vid else {})) for k,x in indexed.items()])
            validpics={x['id'] for x in pictures}
            for vid,x in indexed.items():
                prefix=vid+' · '+' / '.join(name(y) for y in x.get('attribute_combinations') or [])+' · '
                add(vid+'-qty',prefix+'库存',x.get('available_quantity'),lambda v,i=vid:variation(i,dict(available_quantity=qty(v))),'Full 仓管理库存' if full else '请在全球刊登更新库存' if local else '未返回库存' if x.get('available_quantity') is None else '')
                add(vid+'-price',prefix+'价格 '+text(item.get('currency_id')),x.get('price'),lambda v,i=vid:variation(i,dict(price=price(v))),'当地售价与美元价不同，请核对站点价格' if local else '已启用自动调价' if item.get('price_automation') else '未返回规格价格' if x.get('price') is None else '',hint='平台可能要求同一刊登各规格价格一致')
                def vp(v,i=vid):
                    ids=parse_list(v)
                    require(set(ids)<=validpics,'请先在商品图片中添加对应图片')
                    return variation(i,dict(picture_ids=ids))
                add(vid+'-pics',prefix+'关联图片','\n'.join(x.get('picture_ids') or []),vp,managed,'pictures',images=[dict(id=r['id'],src=r.get('secure_url')) for r in pictures],existingOnly=True)
                attrs=lookup(x.get('attributes'))
                for k in dict.fromkeys([*attrs,'SELLER_SKU',*(j for j,a in schema.items() if (a.get('tags') or {}).get('variation_attribute'))]):
                    attribute(k,schema.get(k,{}),attrs.get(k,{}),vid+'-attr-'+k,lambda a,i=vid:variation(i,dict(attributes=[a])),prefix)
                combos=lookup(x.get('attribute_combinations'))
                for k,c in combos.items():
                    def combo(a,i=vid,others=combos):
                        return variation(i,dict(attribute_combinations=[a if j==a['id'] else dict(id=j,value_name=name(val)) for j,val in others.items()]))
                    attribute(k,schema.get(k,{}),c,vid+'-combo-'+k,combo,prefix)
            if not variants:add('empty','多规格','',reason='平台未返回已有规格')
    if not write:
        return dict(rows=rows,title=item.get('title'),target=key,status=status,scope=scope)
    code=p['code']
    require(code in builders,'当前字段不可修改，请刷新核对',409)
    row=next(r for r in rows if r['code']==code)
    v=p['value'].strip()
    require(v and v!=row['value'],'请填写与原值不同的新内容')
    options=dict(row['options'])
    require(not options or v in options,'该选项不适用于本商品')
    body=builders[code](v)
    if group!='types':body.update(scope)
    before=dict(label=row['label'],target=key,title=item.get('title'),old=options.get(row['value'],row['value']),new=options.get(v,v),updated=item.get('last_updated'),snapshot=digest([item.get('variations'),item.get('pictures'),row['value'],status,scope]))
    return dict(method=method,path=path,body=body,headers={},before=before)
