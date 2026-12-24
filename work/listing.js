function listingStatus(v){return ({active:'销售中',paused:'已暂停',closed:'已关闭',under_review:'审核中',inactive:'未启用'})[v]||'状态待核实'}
function currentText(x){
 return [x.title,'当前状态：'+listingStatus(x.status),'当前库存：'+(x.available_quantity??'未返回'),'当前刊登价：'+(x.price??'未返回')+' '+(x.currency_id||''),x.local?'当地刊登：'+x.local+' ｜ 当前当地价格：'+x.local_price+' '+x.local_currency:''].filter(Boolean).join('\n')
}
function changeText(kind,b,a){
 const currency=b.currency_id||b.currency||''
 const line=kind==='status'?'刊登状态：'+listingStatus(b.status)+' → '+listingStatus(a.status):
 kind==='stock'?'库存：'+b.available_quantity+' → '+a.available_quantity+' 件':
 kind==='price'?'刊登价：'+b.price+' → '+a.price+' '+currency:
 '当前价：'+b.price+' '+currency+' → 折扣价：'+a.deal_price+' '+currency+'\n优惠日期：'+a.start_date.slice(0,10)+' 至 '+a.finish_date.slice(0,10)
 return [b.title,b.item||b.local?'当地刊登：'+(b.item||b.local):'',b.local?'当前当地价格：'+b.local_price+' '+b.local_currency:'',line].filter(Boolean).join('\n')
}
function setupListing(dialog,controls,data,review,close,panel){
 const info=el('p','正在读取最新商品信息…')
 info.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;background:#eef6f8;padding:12px;border-radius:8px'
 const refresh=el('button','刷新当前数据')
 const edit=data.kind==='edit',global=data.id.startsWith('CBT')
 const type=el('select','')
 if(edit){
  type.add(new Option('修改库存','stock'));type.add(new Option(global?'远程站点调价（USD）':'修改价格','price'))
  data.kind='stock'
 }
 const local=el('select','')
 local.hidden=true
 const field=el('label','')
 const value=el('input','')
 value.required=true
 if(edit)controls.push(['value',value])
 review.before(info,refresh)
 if(edit)review.before(type)
 review.before(local)
 if(edit)review.before(field)
 for(const [,input] of controls)dialog.append(input.parentElement)
 dialog.append(review,close,panel)
 review.textContent='核对本次修改'
 let ticket=0
 async function read(reset){
  const t=++ticket
  const needsLocal=global&&['price','global_discount'].includes(data.kind)
  review.disabled=true
  for(const [,input] of controls){input.disabled=true;input.value=''}
  panel.textContent=''
  info.textContent='正在读取最新商品信息…'
  if(edit){
   field.style.display='block'
   field.replaceChildren(el('span',data.kind==='stock'?'新库存（件）':'新价格'+(global?'（USD）':'')),value)
  }
  if(reset){local.replaceChildren();delete data.local}
  local.hidden=!needsLocal||!local.options.length
  try{
   const x=await api('listing_state',{uid:data.uid,input:data.id,mode:data.kind,local:needsLocal?local.value:''})
   if(t!==ticket||!dialog.open)return
   info.textContent=currentText(x)
   if(needsLocal){
    if(!local.options.length)for(const id of x.choices)local.add(new Option(id.slice(0,3)+' · '+id,id))
    local.hidden=false
    if(!x.local){if(local.options[0]?.value!=='')local.add(new Option('请选择当地刊登',''),0);local.value='';info.textContent+='\n请选择当地刊登以读取该站点价格';return}
    data.local=x.local
    local.value=x.local
   }
   if(data.kind==='status'&&x.status===data.value){info.textContent+='\n已是目标状态，无需提交';return}
   if(data.kind==='status')info.textContent+='\n将改为：'+listingStatus(data.value)
   for(const [,input] of controls)input.disabled=false
   review.disabled=false
  }catch(e){if(t===ticket)info.textContent='读取失败：'+e.message}
 }
 type.onchange=()=>{data.kind=type.value;read(true)}
 local.onchange=()=>read(false)
 refresh.onclick=()=>{if(controls.every(([,i])=>!i.value)||confirm('刷新会清空已填内容，继续吗？'))read(false)}
 read(true)
 return locked=>{for(const n of [type,local,refresh])n.disabled=locked}
}
function preloadVisits(jobs){
 const ticket=seq,uid=$('shop').value
 async function worker(){
  while(jobs.length&&ticket===seq&&uid===$('shop').value){
   const [id,button]=jobs.shift()
   button.disabled=true
   try{
    const result=await api('item_visits',{uid,input:id})
    if(ticket!==seq)return
    const rows=result.rows
    const summary=id.startsWith('CBT')?rows.map(r=>r[0]+' '+(r[2]??'未取得')).join(' · '):rows[0]?.[1]
    button.textContent='近7天访问量：'+(summary==null||summary===''?'暂无数据':summary)
    button.onclick=()=>{
     const body=showPanel('近7天访问量 · '+id)
     body.append(rawTable(result),el('p',result.notice||''))
    }
   }catch(e){
    button.textContent='访问量读取失败 · 重试'
    button.title=e.message
    button.onclick=()=>preloadVisits([[id,button]])
   }finally{button.disabled=false}
  }
 }
 worker();worker()
}


