from pathlib import Path
p=Path('catalog_edit.py')
s=p.read_text(encoding='utf-8-sig')
s=s.replace('    if not write:',Path('variants.part').read_text(encoding='utf-8-sig')+'\n    if not write:')
s=s.replace("        add('status',","""        if item.get('family_name'):
            add('family_name','产品系列名称',item['family_name'],lambda v:dict(family_name=short(v)),managed or sales,hint='将同步修改同一产品的关联刊登。任一关联刊登有销量时平台可能拒绝。')
        add('status',""")
s=s.replace("            if terms and 'MANUFACTURING_TIME'","""                tags=x.get('tags') or {}
                if not terms and k in current and k in schema and not rows[-1]['reason'] and not any(tags.get(t) for t in ('required','catalog_required','conditional_required')):
                    add('clear-'+k,'清空 '+rows[-1]['label'],name(current[k]),lambda v,k=k:dict(attributes=[dict(id=k,value_id=None,value_name=None)]),options=[['clear','清空此属性']])
            if terms and 'MANUFACTURING_TIME'""")
s=s.replace('    return dict(method=method',"""    if code=='add_variant':
        new=body['variations'][-1]
        before['new']=' / '.join(x['id']+' '+x['value_name'] for x in new['attribute_combinations'])+' · 库存 '+text(new['available_quantity'])+' · 价格 '+text(new['price'])+' '+text(item.get('currency_id'))+' · SKU '+name((new.get('attributes') or [{}])[0])+' · 图片 '+', '.join(new['picture_ids'])
    before['hint']=row['hint']
    return dict(method=method""")
p.write_text(s)
p=Path('operations.py')
s=p.read_text().replace("    if op=='listing_state':","""    if op=='catalog_fields':
        from .catalog_edit import edit
        return edit(get,uid,site,p)
    if op=='listing_state':""").replace("'listing_state','item_visits')","'listing_state','item_visits','catalog_fields','review_live','commit_live')")
s=s.replace("else 3000) for k,v","else 20000 if k=='value' and p.get('kind')=='catalog_edit' else 3000) for k,v")
p.write_text(s)
p=Path('owner_actions.py')
s=p.read_text().replace("    if kind=='invoice':","""    if kind=='catalog_edit':
        from .catalog_edit import edit
        return edit(get,uid,site,p,True)
    if kind=='invoice':""",1)
p.write_text(s)
p=Path('workspace.html')
s=p.read_text()
s=s.replace("  buttons.push(ownerButton('编辑商品','edit',row[0]))","  buttons.push(catalogButton(row[0],globalShop))")
s=s.replace(" const labels={campaign:"," const labels={catalog_edit:'商品编辑',campaign:")
s=s.replace('function addOwnerActions(',Path('catalog.js').read_text(encoding='utf-8-sig')+'\nfunction addOwnerActions(')
s=s.replace('</style>',Path('catalog.css').read_text(encoding='utf-8-sig')+'\n</style>')
p.write_text(s)
p=Path('operations.py')
s=p.read_text().replace("            return visits(get,uid,key,grid)","""            result=visits(get,uid,key,grid)
            ids=list(dict.fromkeys(row[1] for row in result['rows']))
            links={}
            try:
                for start in range(0,len(ids),20):
                    batch=get('/items/bulk',dict(ids=','.join(ids[start:start+20])))
                    if isinstance(batch,dict):batch=batch.get('results',batch.get('responses',[]))
                    for entry in batch or []:
                        item=entry.get('body',entry)
                        if isinstance(item,dict) and item.get('id') in ids and item.get('permalink'):
                            links[item['id']]=item['permalink'].partition('?')[0]
            except (Problem,TypeError,AttributeError,KeyError):
                pass
            result['links']=links
            return result""",1)
p.write_text(s)
p=Path('workspace.html')
s=p.read_text().replace("['edit','discount','global_discount','status'].includes(kind)","['edit','price','discount','global_discount','status'].includes(kind)")
s=s.replace("const [id,button]=jobs.shift()","const [id,button,links]=jobs.shift()").replace('const rows=result.rows','''if(links&&id.startsWith('CBT')){
     const store=el('div','')
     if(storefront(store,result.links))links.replaceChildren(store)
     else if(!links.childNodes.length)links.textContent='暂无前台链接'
    }
    const rows=result.rows''',1)
s=s.replace("    button.textContent='访问量读取失败","    if(links&&!links.childNodes.length)links.textContent='链接未取得'\n    button.textContent='访问量读取失败")
s=s.replace('preloadVisits([[id,button]])','preloadVisits([[id,button,links]])')
s=s.replace("const tr=el('tr',''),id=row[0]","const tr=el('tr',''),id=row[0],links=el('div','')")
s=s.replace("image.onerror=()=>cell.textContent='图片未加载'","image.onerror=()=>image.replaceWith(el('small','图片未加载'))")
s=s.replace('   tr.append(cell)\n  }\n  row.forEach','''   if(!storefront(links,{'':info?.permalink})&&!id.startsWith('CBT'))links.textContent='暂无前台链接'
   cell.append(links)
   tr.append(cell)
  }
  row.forEach''')
s=s.replace('jobs.push([id,btn])','jobs.push([id,btn,links])')
assert 'cell.append(links)' in s and 'const [id,button,links]' in s
p.write_text(s)
