from pathlib import Path
p=Path('work/owner_actions.py')
s=p.read_text().replace("require(not global_shop and p['value'] in ('active','paused'),'仅支持本土刊登暂停或恢复')","require(p['value'] in ('active','paused'),'请选择暂停或恢复')")
s=s.replace("        elif kind=='price':","""        elif kind=='price' and global_shop:
            from .crossborder import stores
            local=p['local']
            require(re.fullmatch('[A-Z]{3}[0-9]+',local))
            mapping=get('/items/'+target+'/marketplace_items')
            require(mapping['item_id']==target and any(m['item_id']==local for m in mapping['marketplace_items']),'当地刊登映射不匹配',403)
            listing=get('/items/'+local)
            seller=number(listing['seller_id'])
            account=get('/marketplace/users/'+uid)
            require(listing['id']==local and str(account['user_id'])==uid and any(
                str(m['user_id'])==seller and m['site_id']==local[:3] and m['logistic_type']=='remote'
                for m in account['marketplaces']),'仅支持本店远程物流刊登',403)
            require(item.get('currency_id')=='USD' and not item.get('variations') and not listing.get('price_automation'),'请核对美元价格、变体及自动调价状态')
            before.update(local=local,local_price=listing['price'],local_currency=listing['currency_id'])
            body=dict(site_id=local[:3],logistic_type='remote',price=money(p['value']))
        elif kind=='price':""")
s=s.replace("    elif kind=='budget':","""    elif kind=='coupon_budget':
        require(not global_shop and re.fullmatch('C-'+site+'[0-9]+',target),'优惠券与站点不匹配')
        offset=int(p['offset'])
        require(0<=offset<=10000)
        data=get('/seller-promotions/users/'+uid,dict(offset=offset,limit=20,app_version='v2'))
        coupon=next((r for r in data['results'] if r.get('id')==target and r.get('type')=='SELLER_COUPON_CAMPAIGN'),None)
        require(coupon and coupon.get('budget') is not None,'当前优惠券预算不可核实',409)
        before=dict(name=coupon.get('name'),budget=coupon['budget'],site=site)
        body=dict(promotion_type='SELLER_COUPON_CAMPAIGN',budget=money(p['value']))
        require(body['budget']>float(before['budget']),'仅支持增加券预算')
        method='PUT'
        path='/seller-promotions/promotions/'+target+'?app_version=v2'
    elif kind=='budget':""")
s+="""

def history(db,uid):
    db.execute(SCHEMA)
    records=db.execute('''select issued,kind,target,state,note from ml_owner_actions
        where shop=? and state<>'preview' order by issued desc limit 50''',(uid,))
    return dict(entries=[[r[i] for i in range(5)] for r in records])
"""
p.write_text(s)
p=Path('work/owner.js')
s=p.read_text().replace("   buttons.push(ownerButton('站点折扣'", """   buttons.push(ownerButton('远程站点调价','price',row[0],[['local','当地刊登号'],['value','新价格（USD）']]))
   if(['active','paused'].includes(row[2])){
    const pause=row[2]==='active'
    buttons.push(ownerButton(pause?'暂停全球刊登':'恢复全球刊登','status',row[0],[],{value:pause?'paused':'active'}))
   }
   buttons.push(ownerButton('站点折扣'""")
s=s.replace(" if(op==='shipping'){",""" if(op==='promos'&&!globalShop&&row[1]==='SELLER_COUPON_CAMPAIGN'){
  buttons.push(ownerButton('增加券预算','coupon_budget',row[0],[['value','新总预算（站点原币）']],{offset:String(offset)}))
 }
 if(op==='shipping'){""")
s+="""
const historyButton=el('button','真实提交记录')
$('shop').before(historyButton)
historyButton.onclick=async()=>{
 const selected=$('shop').value
 if(!selected||selected==='*')return state('请先选择具体店铺',true)
 const shopName=$('shop').selectedOptions[0].textContent
 const labels={question:'售前回复',thread:'售后回复',publish:'新建刊登',price:'价格',status:'刊登状态',stock:'库存',discount:'单品折扣',global_discount:'站点折扣',note:'备注',tracking:'追踪',budget:'广告预算',coupon_budget:'券预算'}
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
"""
p.write_text(s)
p=Path('work/deploy_owner.sh')
s=p.read_text().replace('base=lz-erp:1.1.0-ml-global-20261224','base=lz-erp:1.1.0-ml-owner-20261224').replace('version=lz-erp:1.1.0-ml-owner-20261224','version=lz-erp:1.1.0-ml-owner2-20261224')
s=s.replace('Mn4YCb/compose.cooldown-web.yaml")','Mn4YCb/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.XTwBCl/compose.cooldown-web.yaml")')
s=s.replace('docker cp "$container:/app/ml_suite/', 'docker cp "$source:/app/ml_suite/')
s=s.replace('docker cp "$source:/app/ml_suite/operations.py"', '''source=$(docker create --network none lz-erp:1.1.0-ml-global-20261224)
trap 'docker rm "$source" >/dev/null' EXIT
docker cp "$source:/app/ml_suite/operations.py"''')
s=s.replace("edit('operations.py',[","""edit('operations.py',[
 ("        a=stores[uid]",'''        a=stores[uid]
        if p.get('action')=='live_history':
            from .owner_actions import history
            return history(db,uid)'''),""")
Path('work/deploy_owner2.sh').write_text(s)
