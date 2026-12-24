from pathlib import Path
p=Path('operations.py')
s=p.read_text()
a=s.index("    if op=='item_visits':")
s=s[:a]+"""    if op=='listing_state':
        key=p['input']
        require(re.fullmatch(re.escape(site)+r'[0-9]+',key))
        item=get('/items/'+key)
        require(item['id']==key and str(item['seller_id'])==uid,'商品归属异常',403)
        result={k:item.get(k) for k in ('title','status','price','currency_id','available_quantity')}
        mode=p.get('mode')
        if mode=='stock':
            require(item.get('available_quantity') is not None,'未返回当前库存')
        if mode in ('price','discount'):
            require(item.get('price') is not None and item.get('currency_id'),'未返回当前价格或币种')
        if site=='CBT' and mode in ('price','global_discount'):
            mapping=get('/items/'+key+'/marketplace_items')
            require(mapping['item_id']==key,'刊登映射异常',403)
            choices=[m['item_id'] for m in mapping['marketplace_items'] if re.fullmatch('[A-Z]{3}[0-9]+',m['item_id']) and not m['item_id'].startswith('CBT')]
            require(choices,'未返回当地刊登')
            result['choices']=choices
            if not p.get('local') and len(choices)>1:return result
            local=p.get('local') or choices[0]
            require(local in choices,'站点刊登不匹配',403)
            listing=get('/items/'+local)
            require(listing['id']==local and any(m['id']==str(listing['seller_id']) and m['site']==local[:3] for m in markets(get,uid)),'当地商品归属异常',403)
            require(listing.get('price') is not None and listing.get('currency_id'),'未返回当地价格或币种')
            result.update(local=local,local_price=listing['price'],local_currency=listing['currency_id'])
        return result
"""+s[a:]
s=s.replace("'items','markets')","'items','markets','listing_state','item_visits')")
p.write_text(s)
p=Path('workspace.html')
s=p.read_text()
def rep(a,b):
 global s
 assert a in s,a
 s=s.replace(a,b,1)
js=Path('listing.js').read_text(encoding='utf-8-sig').replace('dialog.append(input.parentElement)','if(input.parentElement)dialog.append(input.parentElement)')
rep('function ownerButton(',js+'\nfunction ownerButton(')
rep(" const button=el('button','核对'+label)"," const listing=['edit','discount','global_discount','status'].includes(kind)\n const button=el('button',listing?label:'核对'+label)")
rep("  review.onclick=async()=>{\n   for(const [key,input]", """  const lock=listing?setupListing(dialog,controls,data,review,close,panel):()=>{}
  review.onclick=async()=>{
   if(review.disabled)return
   for(const [key,input]""")
rep("   panel.textContent='正在核对…'","   lock(true)\n   if(listing)for(const [,input] of controls)input.disabled=true\n   panel.textContent='正在核对…'")
rep("const preview=el('p',JSON.stringify(plan.before","const preview=el('p',listing?changeText(data.kind,plan.before,plan.after):JSON.stringify(plan.before")
rep("     submit.disabled=close.disabled=true",r"""     if(listing&&!confirm('再次确认提交至美客多？\n'+shopName+' · '+target+'\n'+preview.textContent+'\n确认后将真实修改商品。'))return
     submit.disabled=close.disabled=true""")
rep("   }catch(error){panel.textContent=error.message;review.disabled=false}","   }catch(error){lock(false);for(const [,i] of controls)i.disabled=false;panel.textContent=error.message;review.disabled=false}")
a=s.index("  buttons.push(ownerButton('库存'")
b=s.index(" if(op==='ads'",a)
s=s[:a]+"""  buttons.push(ownerButton('编辑商品','edit',row[0]))
  buttons.push(ownerButton('设置折扣',globalShop?'global_discount':'discount',row[0],[['value',globalShop?'当地折扣价':'折扣价'],['start','开始日期','date'],['end','结束日期','date']]))
  if(['active','paused'].includes(row[2])){
   const pause=row[2]==='active'
   buttons.push(ownerButton((pause?'暂停':'恢复')+(globalShop?'全球刊登':'刊登'),'status',row[0],[],{value:pause?'paused':'active'}))
  }
 }
"""+s[b:]
a=s.index(" if(op==='items'&&row[2])",s.index('function actionsFor('))
b=s.index(" if(op==='account')",a)
s=s[:a]+s[b:]
rep('function renderBusiness(d){','function renderBusiness(d){\n const jobs=[]')
rep("   btn.onclick=()=>detailPopup(product?'item_visits':op,id,label)","   if(product){btn.disabled=true;btn.textContent='近7天访问量 · 读取中…';jobs.push([id,btn])}\n   else btn.onclick=()=>detailPopup(op,id,label)")
a=s.index('  if(product){\n   actionsFor')
b=s.index('  Array.from(tr.cells)',a)
s=s[:a]+"  addOwnerActions(row,d,tr)\n"+s[b:]
rep(" $('grid').replaceChildren(t)\n}"," $('grid').replaceChildren(t)\n if(product)preloadVisits(jobs)\n}")
rep("  if(kind==='stock')dialog.append","  if(kind==='edit')dialog.append")
p.write_text(s)
s=p.read_text()
rep('function listingStatus(',Path('warm.js').read_text(encoding='utf-8-sig')+'\nfunction listingStatus(')
rep("const result=await api('item_visits',{uid,input:id})","const result=await visitRead(uid,id)")
rep(" load(selectedId)\n}"," load(selectedId)\n warmShop()\n}")
rep("  let d=await api(op,", """  let d
  if(op==='items'){
   const uid=$('shop').value,prior=pageCache.get(uid+':'+offset)
   if(prior?.data&&Date.now()-prior.time>=30000){
    table(prior.data)
    state('上次读取 '+new Date(prior.time).toLocaleTimeString()+' · 正在更新')
   }
   try{d=await pageRead(uid,offset)}catch(e){
    if(ticket===seq&&prior?.data){
     $('prev').disabled=!offset;$('next').disabled=!prior.data.more
     state('显示上次读取的数据 · 更新失败：'+e.message,true);return
    }
    throw e
   }
  }else d=await api(op,""")
rep("  if(!chat)return table(d);","  if(op==='items')$('note').textContent+=(d.notice?' · ':'')+'商品读取时间 '+new Date(pageCache.get($('shop').value+':'+offset)?.time||Date.now()).toLocaleTimeString()\n  if(!chat)return table(d);")
rep("$('reload').onclick=()=>{if(guard()){offset=0;load()}}","$('reload').onclick=()=>{if(guard()){if(op==='items'){pageCache.delete($('shop').value+':'+offset);visitCache.clear()}else offset=0;load()}}")
rep("      panel.replaceChildren(el('p',result.note))","      if(listing){pageCache.clear();dialog.addEventListener('close',()=>{if(op==='items'&&uid===$('shop').value)load()},{once:true})}\n      panel.replaceChildren(el('p',result.note))")
rep("const t=++ticket\n  const needsLocal","const t=++ticket\n  const needsLocal")
rep("  field.replaceChildren(el('span',data.kind", "  field.replaceChildren(el('span',data.kind")
rep("   if(data.kind==='status'&&x.status", "   if(data.kind==='status'&&x.status")
rep(" if(mode", " if(mode") if False else None
p.write_text(s)

