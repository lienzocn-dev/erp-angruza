from pathlib import Path
p=Path('work/owner_actions.py')
s=p.read_text().replace('import json','import base64\nimport hashlib\nimport json',1)
s=s.replace("    if kind=='publish':","""    if kind=='invoice':
        require(not global_shop,'仅接入本土销售发票')
        number(target)
        order=get('/orders/'+target)
        require(str(order['id'])==target and str(order['seller']['id'])==uid,'订单归属异常',403)
        pack=number(order.get('pack_id'))
        require(pack==number(p['pack']),'包裹号与订单不符',409)
        pdf=base64.b64decode(p['pdf'],validate=True)
        require(len(pdf)<=1000000 and pdf.startswith(b'%PDF-') and b'%%EOF' in pdf[-1024:],'请使用 1 MB 以内的 PDF 发票')
        path='/packs/'+pack+'/fiscal_documents'
        before=dict(order=target,pack=pack)
        body=dict(filename=p['filename'],size=len(pdf),sha256=hashlib.sha256(pdf).hexdigest())
    elif kind=='coupon':
        require(not global_shop and target==site and 0<len(p['name'].strip())<=60)
        start,end=date.fromisoformat(p['start']),date.fromisoformat(p['end'])
        require(start<=end,'日期范围无效')
        body=dict(promotion_type='SELLER_COUPON_CAMPAIGN',name=p['name'].strip(),
                  min_purchase_amount=money(p['minimum']),budget=money(p['budget']),
                  start_date=start.isoformat()+'T00:00:00',finish_date=end.isoformat()+'T23:59:59')
        if p['type']=='amount':
            body.update(sub_type='FIXED_AMOUNT',fixed_amount=money(p['value']))
            require(body['fixed_amount']<body['min_purchase_amount'],'减免金额须低于门槛')
        else:
            require(p['type']=='percent' and p['value'].isdigit() and 0<int(p['value'])<100,'请填写有效折扣百分比')
            body.update(sub_type='FIXED_PERCENTAGE',fixed_percentage=int(p['value']),max_purchase_amount=money(p['cap']))
        path='/seller-promotions/promotions?app_version=v2'
    elif kind=='publish':""")
s=s.replace("        require(global_shop and target=='CBT','仅支持跨境远程自营刊登')","""        require(target==site and site in ('CBT','MLA','MLM'))
        if global_shop:""")
i=s.index('        account=get(')
j=s.index('        require(re.fullmatch(\'CBT',i)
s=s[:i]+''.join('    '+line for line in s[i:j].splitlines(True))+s[j:]
s=s.replace("re.fullmatch('CBT[0-9]+',p['category'])","re.fullmatch(site+'[0-9]+',p['category'])")
s=s.replace("body=dict(sites_to_sell=[dict(site_id=p['market'],logistic_type='remote')],","body=dict(sites_to_sell=[dict(site_id=p.get('market'),logistic_type='remote')],")
s=s.replace("    elif kind=='global_discount':","""        if not global_shop:
            path='/items'
            body.pop('sites_to_sell')
            body['currency_id']={'MLM':'MXN','MLA':'ARS'}[site]
            body['buying_mode']='buy_it_now'
            profile=get('/users/me')
            require(str(profile['id'])==uid and profile['site_id']==site,'站点不匹配',403)
            if 'user_product_seller' in (profile.get('tags') or []):
                body['family_name']=body.pop('title')
    elif kind=='global_discount':""")
i=s.index('    request=urllib.request.Request')
j=s.index('    try:',i)
s=s[:i]+'''    content_type='application/json'
    payload=json.dumps(action['body']).encode()
    if 'pdf' in action:
        boundary=secrets.token_hex(24)
        content_type='multipart/form-data; boundary='+boundary
        payload=(f'--{boundary}\\r\\nContent-Disposition: form-data; name="fiscal_document"; filename="invoice.pdf"\\r\\nContent-Type: application/pdf\\r\\n\\r\\n'.encode()
                 +action['pdf']+f'\\r\\n--{boundary}--\\r\\n'.encode())
    request=urllib.request.Request('https://api.mercadolibre.com'+action['path'],
        data=payload,method=action['method'],
        headers={'Authorization':'Bearer '+token,'Content-Type':content_type,**action['headers']})
'''+s[j:]
s=s.replace("    try:\n        state,note=submit", """    if kind=='invoice':
        action['pdf']=base64.b64decode(p['pdf'],validate=True)
    try:
        state,note=submit""")
p.write_text(s)
p=Path('work/owner.js')
s=p.read_text().replace("    data[key]=input.value.trim()","""    if(input.type==='file'){
     const file=input.files[0]
     if(!file||file.size>1000000){panel.textContent='请选择 1 MB 以内的 PDF';return}
     const reader=new FileReader()
     data.pdf=await new Promise((resolve,reject)=>{
      reader.onload=()=>resolve(reader.result.split(',')[1])
      reader.onerror=()=>reject(Error('文件读取失败'))
      reader.readAsDataURL(file)
     })
     data.filename=file.name
    }else data[key]=input.value.trim()""")
s=s.replace("   const plan=await api('review_live',data)","""   if(kind==='invoice')data.id=data.order
    const plan=await api('review_live',data)""")
s=s.replace("const phrase='确认提交 '+target","const phrase='确认提交 '+data.id")
s=s.replace("const labels={question:","const labels={invoice:'发票',coupon:'新建优惠券',question:")
s+="""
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
"""
p.write_text(s)
p=Path('work/deploy_owner2.sh')
s=p.read_text().replace('base=lz-erp:1.1.0-ml-owner-20261224','base=lz-erp:1.1.0-ml-owner2-20261224').replace('version=lz-erp:1.1.0-ml-owner2-20261224','version=lz-erp:1.1.0-ml-owner3-20261224').replace('XTwBCl/compose.cooldown-web.yaml")','XTwBCl/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.rH1WIy/compose.cooldown-web.yaml")')
s=s.replace('cp "$workspace/work/owner_actions.py" .','docker cp "$container:/app/server.py" server.py\ncp "$workspace/work/owner_actions.py" .')
s=s.replace("edit('operations.py',[", """edit('server.py',[("need(0<int(self.headers.get('Content-Length','0'))<=16384,'请求过大',413)","""+"'''"+"""limit=1360000 if self.headers.get('X-ERP-Invoice')=='pdf' else 16384
     need(0<int(self.headers.get('Content-Length','0'))<=limit,'请求过大',413)"""+"'''"+""")])
edit('operations.py',[
 ("all(isinstance(v,str) and len(v)<=3000 for v in p.values())","all(isinstance(v,str) and len(v)<=(1333336 if k=='pdf' and p.get('kind')=='invoice' and p.get('action') in ('review_live','commit_live') else 3000) for k,v in p.items())"),""")
s=s.replace("edit('workspace.html',[","""edit('workspace.html',[
 ("let res=await fetch('/api/ml/workbench',{signal:AbortSignal.timeout(60000),method:'POST',headers:{'Content-Type':'application/json'}","let res=await fetch('/api/ml/workbench',{signal:AbortSignal.timeout(60000),method:'POST',headers:{'Content-Type':'application/json',...(params.kind==='invoice'?{'X-ERP-Invoice':'pdf'}:{})}"),""")
s=s.replace(" $('newGlobal')?.remove()"," localControls(key)\n $('newGlobal')?.remove()")
s=s.replace("printf 'FROM %s\\nCOPY","printf 'FROM %s\\nCOPY --chown=10001:10001 server.py /app/server.py\\nCOPY")
s=s.replace("cd \"$release\"","docker run --rm --network none --entrypoint python3 \"$version\" -c 'compile(open(\"server.py\").read(),\"server.py\",\"exec\")'\ncd \"$release\"")
Path('work/deploy_owner3.sh').write_text(s)
