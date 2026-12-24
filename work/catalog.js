function editorImage(x){
 const img=el('img','')
 img.alt=x.id;img.loading='lazy';img.referrerPolicy='no-referrer'
 if(/^https?:\/\/[a-z0-9.-]+\.mlstatic\.com\//i.test(x.src||''))img.src=x.src.replace(/^http:/i,'https:')
 return img
}
function photoEditor(box,r){
 const list=el('div',''),source=el('input',''),ids=r.value.split('\n').filter(Boolean)
 const add=el('button','添加图片'),bar=el('div','','bar')
 const byId=new Map(r.images.map(x=>[x.id,x]))
 source.placeholder='粘贴美客多图片编号或公开 HTTPS 图片直链'
 function include(id){if(id&&!ids.includes(id)){ids.push(id);source.value='';draw()}}
 add.onclick=()=>include(source.value.trim())
 if(!r.existingOnly)bar.append(source,add)
 box.append(list,bar)
 function draw(){
  list.replaceChildren()
  ids.forEach((id,i)=>{
   const card=el('div','','photo'),ops=el('div','','bar')
   card.append(editorImage(byId.get(id)||{id}),el('b',i?'第 '+(i+1)+' 张':'主图'),el('span',id))
   for(const [label,to] of [['置顶',0],['前移',i-1],['后移',i+1],['移除',-1]]){
    if(label!=='移除'&&(to<0||to>=ids.length||to===i))continue
    const b=el('button',label)
    b.onclick=()=>{ids.splice(i,1);if(label!=='移除')ids.splice(to,0,id);draw()}
    ops.append(b)
   }
   card.append(ops);list.append(card)
  })
  if(r.existingOnly)for(const x of r.images.filter(x=>!ids.includes(x.id))){
   const b=el('button','关联 '+x.id,'photo')
   b.append(editorImage(x));b.onclick=()=>include(x.id);list.append(b)
  }
 }
 draw()
 return ()=>ids.join('\n')
}
function catalogInput(box,r){
 if(r.kind==='pictures')return photoEditor(box,r)
 if(r.kind==='variant'){
  const fields={}
  for(const [k,label] of [...r.keys.map(k=>['a_'+k,k]),['qty','库存'],['price','价格'],['sku','商家 SKU（可选）']]){
   const input=el('input','');input.placeholder=label
   fields[k]=input;box.append(el('small',label),input)
  }
  const pics=photoEditor(box,{...r,existingOnly:true})
  return ()=>JSON.stringify({...Object.fromEntries(Object.entries(fields).map(([k,n])=>[k,n.value.trim()])),images:pics()})
 }
 const input=el(r.options.length?'select':r.kind==='textarea'?'textarea':'input','')
 if(r.options.length){
  input.add(new Option('请选择',''))
  for(const [id,label] of r.options)input.add(new Option(label,id))
 }
 input.value=r.value;input.setAttribute('aria-label',r.label)
 box.append(input)
 return ()=>input.value
}
function catalogButton(id,globalShop){
 const button=el('button','编辑商品')
 const uid=$('shop').value
 button.onclick=()=>{
  if(uid!==$('shop').value)return
  const dialog=el('dialog','','catalogEditor'),close=el('button','关闭'),bar=el('div','','bar'),tabs=el('div','','bar')
  const heading=el('h2','编辑商品 · '+id),content=el('div',''),info=el('p',''),site=el('select','')
  const shop=$('shop').selectedOptions[0].textContent
  let section='base',serial=0,dirty=false
  site.add(new Option(globalShop?'全球刊登 · 可能影响多个站点':'本土刊登',''))
  site.hidden=!globalShop
  close.onclick=()=>dialog.close()
  dialog.onclose=()=>{serial++;dialog.remove();if(dirty&&op==='items'&&uid===$('shop').value)load()}
  bar.append(close,el('strong',shop),site)
  dialog.append(bar,heading,tabs,info,content)
  document.body.append(dialog);dialog.showModal()
  const groups={base:'基本信息',description:'商品描述',pictures:'图片与主图',attributes:'属性与 SKU',variants:'多规格',terms:'备货与销售条款',shipping:'配送',types:'刊登类型'}
  for(const [key,label] of Object.entries(groups)){
   const b=el('button',label);b.dataset.key=key
   b.onclick=()=>{section=key;read()};tabs.append(b)
  }
  site.onchange=read
  if(globalShop)api('catalog_fields',{uid,id,section:'sites'}).then(d=>{
   for(const local of d.sites)site.add(new Option(local.slice(0,3)+' · '+local,local))
   if(!d.sites.length)bar.append(el('small','平台未返回站点刊登'))
  }).catch(e=>bar.append(el('small','站点读取失败 · '+e.message)))
  async function read(){
   const token=++serial,local=site.value
   for(const b of tabs.children)b.className=b.dataset.key===section?'picked':''
   content.replaceChildren();info.textContent='正在读取平台最新资料…'
   try{
    const d=await api('catalog_fields',{uid,id,section,local})
    if(token!==serial||!dialog.open)return
    heading.textContent=d.title||id
    info.textContent=d.target+' · '+productStatusLabel(d.status)+' ｜ 每次只提交核对的这一项，切换栏目会清空未提交内容。'
    if(globalShop&&section==='base'){
     content.append(ownerButton('远程站点调价','price',id,[['value','新价格（USD）']]))
    }
    if(d.rows.length>8){
     const search=el('input','')
     search.placeholder='搜索属性名、SKU、规格或编号'
     search.oninput=()=>{for(const f of content.querySelectorAll('.field'))f.style.display=f.dataset.key.includes(search.value.toLowerCase())?'':'none'}
     content.append(search)
    }
    for(const r of d.rows){
     const line=el('div','','field'),box=el('div',''),label=el('strong',r.label)
     line.dataset.key=(r.label+' '+r.value+' '+r.hint).toLowerCase()
     const current=new Map(r.options).get(r.value)??r.value
     if(r.reason){
      box.append(el('small',current||'未返回'),el('small','只读 · '+r.reason,'locked'))
      if(r.images)for(const x of r.images){const card=el('div','','photo');card.append(editorImage(x));box.append(card)}
      line.append(label,box)
     }else{
      const go=el('button','核对修改'),err=el('small','','locked')
      if(r.kind!=='pictures'&&r.kind!=='variant')box.append(el('small','当前值 · '+(current||'未设置')))
      const value=catalogInput(box,r)
      if(r.hint)box.append(el('small',r.hint))
      box.append(err)
      go.onclick=async()=>{
       if(go.disabled||uid!==$('shop').value)return
       const data={uid,id,local,kind:'catalog_edit',code:r.code,section,value:value()}
       go.disabled=true;err.textContent='核对中…'
       try{
        const plan=await api('review_live',data)
        if(token!==serial||!dialog.open)return
        err.textContent=''
        check(data,plan)
       }catch(e){err.textContent=e.message}
       finally{go.disabled=false}
      }
      line.append(label,box,go)
     }
     content.append(line)
    }
   }catch(e){if(token===serial)info.textContent='暂时无法编辑 · '+e.message}
  }
  function check(data,plan){
   const view=el('dialog','','catalogEditor'),b=plan.before,summary=el('div','','review')
   const cancel=el('button','返回修改'),submit=el('button','确认提交至美客多','picked'),note=el('p','核对有效期 3 分钟，请确认店铺与刊登范围。')
   summary.textContent=[shop,b.target,b.title,b.label,b.hint,'修改前：\n'+(b.old||'未设置'),'修改后：\n'+b.new].filter(Boolean).join('\n\n')
   const buttons=el('div','','bar')
   buttons.append(cancel,submit);view.append(el('h2','核对商品变更'),summary,note,buttons)
   document.body.append(view);view.showModal()
   let done=false
   view.onclose=()=>{view.remove();if(done&&dialog.open)read()}
   cancel.onclick=()=>view.close()
   submit.onclick=async()=>{
    if(submit.disabled||uid!==$('shop').value||!dialog.open)return
    if(!confirm('再次确认真实修改？\n'+shop+'\n'+b.target+' · '+b.label+'\n'+(b.hint||'')+'\n确认后将提交至美客多。'))return
    submit.disabled=cancel.disabled=true;view.oncancel=e=>e.preventDefault();note.textContent='正在提交，请勿重复操作…'
    try{
     const result=await api('commit_live',{...data,ticket:plan.ticket,confirm:'submit'})
     note.textContent=result.note
    }catch(e){note.textContent=e.message+'。若结果不明，请先到平台核对。'}
    finally{
     dirty=done=true;pageCache.clear();view.oncancel=null;cancel.disabled=false;cancel.textContent='关闭并刷新';submit.remove()
    }
   }
  }
  read()
 }
 return button
}
function storefront(box,links){
 const seen=new Set()
 for(const [key,href] of Object.entries(links||{})){
  if(!href)continue
  try{
   const u=new URL(href)
   if(!/^https?:$/.test(u.protocol)||u.username||u.password||u.port||!/(^|\.)mercado(libre\.(com\.(ar|mx|co|uy|pe|ve|ec|bo|py|do|gt|pa|cr|hn|sv|ni)|cl)|livre\.com\.br)$/.test(u.hostname))continue
   u.protocol='https:';u.search='';u.hash=''
   if(seen.has(u.href))continue
   seen.add(u.href)
   const a=el('a',(key?key.slice(0,3)+' ':'')+'查看前台 ↗')
   a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';a.title=key||'打开商品前台'
   a.style.cssText='display:block;color:#055fa6;font-size:13px;text-decoration:underline;padding:5px 0'
   box.append(a)
  }catch{}
 }
 return seen.size
}
