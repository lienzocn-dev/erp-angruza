function ownerButton(label, kind, target, fields=[], fixed={}) {
 const button=el('button','核对'+label)
 const uid=$('shop').value, shopName=$('shop').selectedOptions[0].textContent
 button.type='button'
 button.onclick=()=>{
  if(uid!==$('shop').value)return
  const dialog=el('dialog','')
  dialog.style.cssText='width:min(530px,94vw);max-height:88vh;overflow:auto;border:1px solid #cad7de;border-radius:16px;padding:22px;color:#183047'
  const close=el('button','取消')
  close.onclick=()=>dialog.close()
  dialog.onclose=()=>dialog.remove()
  const data={uid,kind,id:String(target),...fixed}
  dialog.append(el('h2','真实操作 · '+label),el('p',shopName+' ｜ '+target))
  const controls=[]
  for(const [name,title,type] of fields){
   const field=el('label',title+' ')
   field.style.display='block'
   const input=el('input','')
   input.type=type||'text'
   input.required=true
   field.append(input)
   controls.push([name,input])
   dialog.append(field)
  }
  if(kind==='stock')dialog.append(el('p','库存设为 0 可能暂停销售，补货可能恢复销售。跨境库存可能影响多个站点。'))
  if(kind==='question')dialog.append(el('p','回复将在商品页公开。'))
  const review=el('button','获取最新数据并核对'),panel=el('div','')
  dialog.append(review,close,panel)
  document.body.append(dialog)
  dialog.showModal()
  review.onclick=async()=>{
   for(const [key,input] of controls){
    if(!input.reportValidity())return
    if(input.type==='file'){
     const file=input.files[0]
     if(!file||file.size>1000000){panel.textContent='请选择 1 MB 以内的 PDF';return}
     const reader=new FileReader()
     data.pdf=await new Promise((resolve,reject)=>{
      reader.onload=()=>resolve(reader.result.split(',')[1])
      reader.onerror=()=>reject(Error('文件读取失败'))
      reader.readAsDataURL(file)
     })
     data.filename=file.name
    }else data[key]=input.value.trim()
   }
   review.disabled=true
   panel.textContent='正在核对…'
   try{
    if(kind==='invoice')data.id=data.order
    const plan=await api('review_live',data)
    if(!dialog.open||uid!==$('shop').value)return
    for(const [,input] of controls)input.disabled=true
    review.hidden=true
    const phrase='确认提交 '+data.id
    const input=el('input','')
    input.autocomplete='off'
    const submit=el('button','老板确认并提交至美客多')
    submit.style.background='#a22b25'
    submit.style.color='white'
    submit.disabled=true
    input.oninput=()=>submit.disabled=input.value!==phrase
    const preview=el('p',JSON.stringify(plan.before,null,2)+'\n→\n'+JSON.stringify(plan.after,null,2))
    preview.style.whiteSpace='pre-wrap'
    panel.replaceChildren(preview,el('p','3 分钟内输入「'+phrase+'」后逐笔提交'),input,submit)
    submit.onclick=async()=>{
     if(uid!==$('shop').value||input.value!==phrase)return
     input.disabled=submit.disabled=close.disabled=true
     dialog.oncancel=e=>e.preventDefault()
     panel.append(el('p','提交中，请勿重复操作'))
     try{
      const result=await api('commit_live',{...data,ticket:plan.ticket,confirm:phrase})
      panel.replaceChildren(el('p',result.note))
     }catch(error){
      panel.replaceChildren(el('p',error.message+'。如提交结果不明，请先在平台核对，避免重复操作。'))
     }finally{
      dialog.oncancel=null
      close.disabled=false
      close.textContent='关闭'
     }
    }
   }catch(error){panel.textContent=error.message;review.disabled=false}
  }
 }
 return button
}

function addOwnerActions(row,d,tr){
 const globalShop=$('shop').selectedOptions[0].dataset.site==='CBT'
 const buttons=[]
 if(op==='items'&&row[2]){
  buttons.push(ownerButton('库存','stock',row[0],[['value','新库存']]))
  if(globalShop){
   buttons.push(ownerButton('远程站点调价','price',row[0],[['local','当地刊登号'],['value','新价格（USD）']]))
   if(['active','paused'].includes(row[2])){
    const pause=row[2]==='active'
    buttons.push(ownerButton(pause?'暂停全球刊登':'恢复全球刊登','status',row[0],[],{value:pause?'paused':'active'}))
   }
   buttons.push(ownerButton('站点折扣','global_discount',row[0],[['local','当地刊登号'],['value','当地折扣价'],['start','开始日期','date'],['end','结束日期','date']]))
  }
  if(!globalShop){
   buttons.push(ownerButton('价格','price',row[0],[['value','新价格（'+row[5]+'）']]))
   if(['active','paused'].includes(row[2])){
    const pause=row[2]==='active'
    buttons.push(ownerButton(pause?'暂停刊登':'恢复刊登','status',row[0],[],{value:pause?'paused':'active'}))
   }
   buttons.push(ownerButton('单品折扣','discount',row[0],[['value','折扣价'],['start','开始日期','date'],['end','结束日期','date']]))
  }
 }
 if(op==='ads'&&globalShop&&d.head[0]==='查询编号'){
  buttons.push(ownerButton('新建并启用跨境广告','campaign',row[0],[['name','广告活动名称'],['value','日预算（广告账户原币）'],['roas','目标 ROAS']]))
 }
 if(op==='ads'&&globalShop&&d.head[0]==='活动编号'){
  if(['active','paused'].includes(row[2])){
   const pause=row[2]==='active'
   buttons.push(ownerButton(pause?'暂停投放':'恢复投放','campaign_status',row[0],[],{account:$('query').value.trim(),offset:String(offset),value:pause?'paused':'active'}))
  }
  buttons.push(ownerButton('日预算','budget',row[0],[['value','新日预算（账户原币）']],{account:$('query').value.trim(),offset:String(offset)}))
 }
 if(op==='promos'&&!globalShop&&row[1]==='SELLER_COUPON_CAMPAIGN'){
  buttons.push(ownerButton('增加券预算','coupon_budget',row[0],[['value','新总预算（站点原币）']],{offset:String(offset)}))
 }
 if(op==='shipping'){
  if(globalShop&&row.length>2)buttons.push(ownerButton('自配送追踪','tracking',row[0],[['carrier','承运商'],['value','追踪号'],['url','追踪链接','url']]))
  if(!globalShop)buttons.push(ownerButton('订单备注','note',row[0],[['value','卖家备注']]))
 }
 if(buttons.length){
  if(tr.cells.length===d.head.length)tr.append(el('td',''))
  tr.lastElementChild.append(...buttons)
 }
}

const historyButton=el('button','真实提交记录')
$('shop').before(historyButton)
historyButton.onclick=async()=>{
 const selected=$('shop').value
 if(!selected||selected==='*')return state('请先选择具体店铺',true)
 const shopName=$('shop').selectedOptions[0].textContent
 const labels={campaign:'新建广告',campaign_status:'广告状态',invoice:'发票',coupon:'新建优惠券',question:'售前回复',thread:'售后回复',publish:'新建刊登',price:'价格',status:'刊登状态',stock:'库存',discount:'单品折扣',global_discount:'站点折扣',note:'备注',tracking:'追踪',budget:'广告预算',coupon_budget:'券预算'}
 try{
  const data=await api('live_history',{uid:selected})
  if($('shop').value!==selected)return
  const dialog=el('dialog','')
  const close=el('button','关闭')
  close.onclick=()=>dialog.close()
  dialog.onclose=()=>dialog.remove()
  dialog.append(close,el('h2',shopName+' · 最近 50 笔提交'))
  if(!data.entries.length)dialog.append(el('p','暂无真实提交'))
  for(const [time,kind,target,status,note] of data.entries){
   dialog.append(el('p',new Date(time*1000).toLocaleString()+' ｜ '+(labels[kind]||kind)+' ｜ '+target+' ｜ '+note))
  }
  document.body.append(dialog)
  dialog.showModal()
 }catch(error){state(error.message,true)}
}

function localControls(key){
 document.querySelectorAll('.localLive').forEach(node=>node.remove())
 const site=$('shop').selectedOptions[0]?.dataset.site
 if(!['MLM','MLA'].includes(site))return
 const insert=button=>{button.classList.add('localLive');$('reload').after(button)}
 if(key==='billing')insert(ownerButton('上传销售发票','invoice',site,[['order','订单编号'],['pack','包裹号'],['pdf','发票 PDF','file']]))
 if(key==='items')insert(ownerButton('新建本土刊登','publish',site,[
  ['category','站点类目编号'],['title','新品标题或商品系列名'],['listing','刊登类型 gold_special 或 gold_pro'],
  ['quantity','库存'],['value','站点原币价格'],['pictures','平台图片编号（逗号分隔）'],['attributes','类目属性 JSON，例如 {"SELLER_SKU":"SKU01"}']]))
 if(key==='promos')for(const type of ['amount','percent']){
  const fields=[['name','活动名称'],['minimum','最低消费'],['budget','总预算'],['start','开始日期','date'],['end','结束日期','date']]
  if(type==='percent')fields.push(['value','减免百分比'],['cap','减免上限'])
  else fields.push(['value','减免金额'])
  insert(ownerButton(type==='percent'?'百分比券':'固定金额券','coupon',site,fields,{type}))
 }
}
