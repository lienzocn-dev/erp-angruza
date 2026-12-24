from pathlib import Path
def start(file):
 global p,s
 p=Path(file)
 s=p.read_text(encoding='utf-8-sig')
def rep(a,b):
 global s
 assert a in s,a
 s=s.replace(a,b,1)
def save():p.write_text(s)
start('operations.py')
rep("    if op=='coverage':","""    from .order_pages import orders,markets,select_market
    if op=='markets':
        require(site=='CBT')
        return dict(markets=markets(get,uid))
    if op in ('promos','coverage') and site=='CBT':
        uid=select_market(get,uid,site,p)[1]['id']
    if op in ('shipping','billing','discounts') and p.get('detail')!='1':
        return orders(get,uid,site,p,grid)
    if op=='item_visits':
        key=p['input']
        require(re.fullmatch(re.escape(site)+r'[0-9]+',key))
        if site=='CBT':
            from .crossborder import visits
            return visits(get,uid,key,grid)
        item=get('/items/'+key)
        require(item['id']==key and str(item['seller_id'])==uid,'商品归属异常',403)
        data=get('/items/'+key+'/visits/time_window',dict(last=7,unit='day'))
        return grid('日期 访问量', [['近7天',data.get('total_visits')]]+[[r.get('date'),r.get('total',r.get('visits'))] for r in data.get('results') or []])
    if op=='coverage':""")
rep("('preview','alerts','context','items'):","('preview','alerts','context','items','markets') and (p.get('action') not in ('shipping','billing','discounts') or p.get('detail')=='1'):")
save()
start('context.py')
a=s.index('        for v in pages((')
b=s.index('    except ',a)
s=s[:a]+"""        from .order_pages import markets
        for child in (markets(get,uid) if cbt else [dict(id=uid)]):
"""+''.join('    '+line for line in s[a:b].replace("+uid,","+child['id'],").splitlines(True))+s[b:]
rep('跨境广告未接入','跨境广告提醒暂不可用')
save()
start('crossborder.py')
s=s[:s.index('        discount = None')]+"""        discount = ' / '.join(str((d.get('amounts') or {}).get('full','—')) for d in line.get('discounts') or [] if isinstance(d,dict)) or None
"""+s[s.index("        rows.append([line['item']['id'],qty"):]
rep('优惠合计','每件优惠')
rep('按订单商品计算，空值表示平台未提供折扣依据。','按平台返回的商品折扣展示。')
save()
start('product_details.py')
rep("    attributes = ('id', 'seller_id') + FIELDS","    from .context import clean\n    fields={}")
rep('        row = details','        fields.setdefault(key,{}).update(clean(item))\n        row = details')
rep(",\n                        attributes=','.join('body.'+key for key in attributes)","")
rep("dict(attributes=','.join(attributes))","{}")
rep('    return result',"    result['fields']=fields\n    return result")
save()
start('server.py')
rep("img-src 'self' data: blob:; connect-src ", """img-src 'self' data: blob:" + (" https://*.mlstatic.com" if self.path.partition('?')[0]=='/ml/inbox' else "") + "; connect-src """)
save()
start('workspace.html')
js=Path('business.js').read_text(encoding='utf-8-sig')
js=js.replace('  addOwnerActions(row,d,tr)',"""  if(product){
   const temp=el('tr','')
   actionsFor(row,d,tr)
   if(tr.lastElementChild!==actions){
    const sim=tr.lastElementChild
    sim.remove()
    actions.append(sim)
    sim.style.display='block'
   }
  }
  addOwnerActions(row,d,tr)""").replace("   const temp=el('tr','')\n","")
rep('function table(d){',js+"\nfunction table(d){\n if(d.orderPage||op==='items')return renderBusiness(d)")
rep(" prompts=globalShop?", " marketSelect.replaceChildren();marketSelect.hidden=true\n prompts=globalShop?")
rep(" $('sectionTitle').textContent=$('shop')"," prompts={...prompts,shipping:'订单号（可选）',billing:'订单号（可选）',discounts:'订单号（可选）'}\n $('sectionTitle').textContent=$('shop')")
rep("op==='billing'&&!globalShop?'month':'text'","'text'")
rep(" if(['billing','shipping','discounts'].includes(op)&&!input)return state('请输入'+prompts[op])","")
rep("  let d=await api(op,{offset:", """  if($('shop').selectedOptions[0].dataset.site==='CBT'&&['billing','shipping','discounts','promos'].includes(op)&&!marketSelect.options.length){
   const choices=await api('markets')
   if(ticket!==seq)return
   fillMarkets(choices.markets)
  }
  let d=await api(op,{market:marketSelect.value,offset:""")
rep("api('coverage',{campaign:","api('coverage',{market:marketSelect.value,campaign:")
a=s.index("  const item=op==='items', account=")
b=s.index("  return\n }",a)
s=s[:a]+"""  if(op==='promos'||(op==='ads'&&d.head[0]==='查询编号')){
   const cell=el('td',''),button=el('button',op==='promos'?'活动商品':'查看活动')
   button.onclick=()=>{if(op==='promos')return coverage(row);offset=0;$('query').value=row[0];load()}
   cell.append(button);tr.append(cell)
  }
"""+s[b:]
rep("const update=(idx,v)=>{tr.cells","const update=(idx,v)=>{if(op==='items')idx++;tr.cells")
rep("const cell=el('td','')\n const add=(label","const cell=el(op==='items'?'div':'td','')\n const add=(label")
rep('</style>',"dialog pre,#grid pre{white-space:pre-wrap;overflow-wrap:anywhere;max-width:min(600px,75vw)}#grid td img{width:64px;height:64px}#grid td:has(details){min-width:180px}</style>")
save()
