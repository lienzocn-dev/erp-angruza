const marketSelect=el('select','')
marketSelect.setAttribute('aria-label','站点子账号')
marketSelect.hidden=true
$('query').before(marketSelect)
marketSelect.onchange=()=>{offset=0;$('query').value='';load()}
function fillMarkets(options,selected){
 marketSelect.replaceChildren()
 for(const m of options)marketSelect.add(new Option([m.site,m.mode,m.id].filter(Boolean).join(' · '),m.id))
 marketSelect.value=selected||options[0]?.id||''
 marketSelect.hidden=options.length<2
}
function showPanel(title){
 const dialog=el('dialog','')
 dialog.style.cssText='width:min(920px,94vw);max-height:85vh;overflow:auto;border:1px solid #d8e2eb;border-radius:14px;color:#183047'
 const close=el('button','关闭')
 close.style.float='right'
 close.onclick=()=>dialog.close()
 dialog.onclose=()=>dialog.remove()
 const content=el('div','')
 dialog.append(close,el('h2',title),content)
 document.body.append(dialog)
 dialog.showModal()
 return content
}
function rawTable(d){
 const table=el('table',''),head=el('tr','')
 for(const name of d.head)head.append(el('th',name))
 table.append(head)
 for(const values of d.rows){
  const row=el('tr','')
  for(const value of values)row.append(el('td',value))
  table.append(row)
 }
 return table
}
async function detailPopup(action,input,title){
 const body=showPanel(title+' · '+input)
 body.textContent='正在读取…'
 try{
  const data=await api(action,{input,detail:'1'})
  body.replaceChildren(rawTable(data),el('p',data.notice||(!data.rows.length?'平台未返回记录':'')))
  explorer(body,data.records)
 }catch(error){body.textContent=error.message}
}
function renderBusiness(d){
 const t=el('table',''),header=el('tr','')
 const product=op==='items'
 if(product)header.append(el('th','商品图片'))
 for(const name of d.head)header.append(el('th',name))
 header.append(el('th','详情'))
 t.append(header)
 for(const row of d.rows){
  const tr=el('tr',''),id=row[0]
  if(product){
   const cell=el('td','—'),info=d.fields?.[id]
   const source=info?.secure_thumbnail||info?.thumbnail||info?.pictures?.[0]?.secure_url||info?.pictures?.[0]?.url
   if(source&&/^https?:\/\/[a-z0-9.-]+\.mlstatic\.com\//i.test(source)){
    const image=document.createElement('img')
    image.src=source.replace(/^http:/,'https:')
    image.loading='lazy';image.referrerPolicy='no-referrer';image.width=64;image.height=64
    image.style.objectFit='contain';image.alt='商品图片'
    image.onerror=()=>cell.textContent='图片未加载'
    cell.replaceChildren(image)
   }
   tr.append(cell)
  }
  for(const value of row)tr.append(el('td',value))
  const actions=el('td','')
  if(d.fields?.[id])explorer(actions,d.fields[id],'平台字段')
  if(product||op==='shipping'||op==='discounts'){
   const label=product?'查看访问量':op==='shipping'?'查看物流':'查看折扣'
   const btn=el('button',label)
   btn.onclick=()=>detailPopup(product?'item_visits':op,id,label)
   actions.append(btn)
  }
  if(op==='billing'&&$('shop').selectedOptions[0].dataset.site!=='CBT'&&row[1]){
   const month=el('button','账期汇总')
   month.onclick=()=>detailPopup('billing',String(row[1]).slice(0,7),'账期汇总')
   actions.append(month)
  }
  tr.append(actions)
  addOwnerActions(row,d,tr)
  t.append(tr)
 }
 $('grid').replaceChildren(t)
}
