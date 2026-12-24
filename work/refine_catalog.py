from pathlib import Path
p=Path('operations.py')
s=p.read_text()
a=s.index("    if op=='catalog_fields':")
s=s[:a]+"""    if op=='storefront':
        key=p['id']
        require(re.fullmatch(re.escape(site)+r'[0-9]+',key))
        item=get('/items/'+key)
        require(item['id']==key and str(item['seller_id'])==uid,'商品归属异常',403)
        links={}
        if site=='CBT':
            mapping=get('/items/'+key+'/marketplace_items')
            require(mapping['item_id']==key,'站点映射不匹配',403)
            accounts={m['id']:m['site'] for m in markets(get,uid)}
            for entry in mapping['marketplace_items']:
                lid=entry['item_id']
                require(re.fullmatch('[A-Z]{3}[0-9]+',lid))
                try:child=get('/items/'+lid)
                except Problem:continue
                if child.get('id')==lid and accounts.get(str(child.get('seller_id')))==lid[:3] and child.get('permalink'):
                    links[lid]=child['permalink'].partition('?')[0]
        if not links and item.get('permalink'):links[key]=item['permalink'].partition('?')[0]
        return dict(links=links)
"""+s[a:]
s=s.replace("'item_visits','catalog_fields'","'item_visits','storefront','catalog_fields'")
p.write_text(s)
p=Path('catalog_edit.py')
s=p.read_text()
s=s.replace("            select=x.get('value_type')","            multi=bool(tags.get('multivalued'))\n            select=not multi and x.get('value_type')")
s=s.replace("'多值属性需要成组修改，本编辑器尚未支持' if len(old.get('values') or [])>1","'类目未允许多个值，保留历史多值属性' if not multi and len(old.get('values') or [])>1")
s=s.replace("            if k=='MANUFACTURING_TIME':oldval", """            if multi and old.get('values'):oldval=', '.join(text(t.get('name') or t.get('id')) for t in old['values'])
            if k=='MANUFACTURING_TIME':oldval""")
s=s.replace("hint='现值：'+name(old) if name(old) else '类目可选字段'","hint='多个值用英文逗号分隔' if multi else '现值：'+name(old) if name(old) else '类目可选字段'")
s=s.replace("        if item.get('family_name'):","        if item.get('family_name') and not global_shop:")
s=s.replace("if code!='status' else ''","if code!='status' or group!='base' else ''")
s=s.replace("            oldval=text(val)","            oldval=text(val)")
p.write_text(s)
p=Path('workspace.html')
s=p.read_text()
s=s.replace("function storefront(box,links){","""function storeRetry(box,id){
 if(box.childNodes.length)return
 const uid=$('shop').value,b=el('button','查前台链接')
 box.replaceChildren(b)
 b.onclick=async()=>{
  if(b.disabled||uid!==$('shop').value)return
  b.disabled=true;b.textContent='读取中…'
  try{
   const result=await api('storefront',{uid,id})
   const list=el('div','')
   if(storefront(list,result.links))box.replaceChildren(list)
   else b.textContent='未返回链接 · 重查'
  }catch(e){b.textContent='重查前台链接';b.title=e.message}
  finally{b.disabled=false}
 }
}
function storefront(box,links){""")
s=s.replace("else if(!links.childNodes.length)links.textContent='暂无前台链接'","else storeRetry(links,id)")
s=s.replace("if(links&&!links.childNodes.length)links.textContent='链接未取得'","if(links)storeRetry(links,id)")
s=s.replace("&&!id.startsWith('CBT'))links.textContent='暂无前台链接'","&&!id.startsWith('CBT'))storeRetry(links,id)")
s=s.replace("if(op==='items'&&row[2]){","if(op==='items'){")
s=s.replace("if(globalShop&&section==='base')","if(globalShop&&section==='base'&&!local)")
s=s.replace("if(!r.existingOnly)bar.append(source,add)","if(!r.existingOnly)bar.append(source,add,el('small','点击添加图片后可排序。对照原图移除旧图即可替换。'))")
s=s.replace("if(!confirm('再次确认真实修改？","if(!confirm('再次确认真实修改？")
s=s.replace("const [id,button,links]=jobs.shift()","const [id,button,links]=jobs.shift()")
p.write_text(s)
