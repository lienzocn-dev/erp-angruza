from pathlib import Path
p=Path('work/owner_actions.py')
s=p.read_text().replace("    elif kind=='budget':","""    elif kind=='campaign':
        require(global_shop,'仅支持跨境广告主')
        from .crossborder import campaigns
        from .operations import grid
        accounts=campaigns(get,'',{},grid)
        account=next((r for r in accounts['rows'] if r[0]==target),None)
        require(account is not None,'广告主归属不符',403)
        require(0<len(p['name'].strip())<=60,'请核对广告活动名称')
        before=dict(site=account[1],advertiser=account[2],name=account[3])
        path=f'/marketplace/advertising/{account[1]}/advertisers/{account[2]}/product_ads/campaigns'
        headers={'api-version':'2'}
        body=dict(name=p['name'].strip(),budget=money(p['value']),strategy='profitability',
                  channel='marketplace',roas_target=money(p['roas']),status='active')
    elif kind in ('budget','campaign_status'):""")
s=s.replace("        body={'budget':money(p['value'])}\n        require(body['budget']!=row[3],'预算无变化')","""        if kind=='budget':
            body={'budget':money(p['value'])}
            require(body['budget']!=row[3],'预算无变化')
        else:
            require(row[2] in ('active','paused') and p['value'] in ('active','paused') and row[2]!=p['value'],'投放状态已变化')
            body={'status':p['value']}""")
p.write_text(s)
p=Path('work/owner.js')
s=p.read_text().replace(" if(op==='ads'&&globalShop&&d.head[0]==='活动编号'){",""" if(op==='ads'&&globalShop&&d.head[0]==='查询编号'){
  buttons.push(ownerButton('新建并启用跨境广告','campaign',row[0],[['name','广告活动名称'],['value','日预算（广告账户原币）'],['roas','目标 ROAS']]))
 }
 if(op==='ads'&&globalShop&&d.head[0]==='活动编号'){
  if(['active','paused'].includes(row[2])){
   const pause=row[2]==='active'
   buttons.push(ownerButton(pause?'暂停投放':'恢复投放','campaign_status',row[0],[],{account:$('query').value.trim(),offset:String(offset),value:pause?'paused':'active'}))
  }""").replace("const labels={invoice:","const labels={campaign:'新建广告',campaign_status:'广告状态',invoice:")
p.write_text(s)
p=Path('work/deploy_owner3.sh')
s=p.read_text().replace('base=lz-erp:1.1.0-ml-owner2-20261224','base=lz-erp:1.1.0-ml-owner3-20261224').replace('version=lz-erp:1.1.0-ml-owner3-20261224','version=lz-erp:1.1.0-ml-owner4-20261224').replace('rH1WIy/compose.cooldown-web.yaml")','rH1WIy/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.SS9KKU/compose.cooldown-web.yaml")')
s=s.replace('docker cp "$container:/app/server.py" server.py','docker run --rm --network none --entrypoint cat lz-erp:1.1.0-ml-global-20261224 /app/server.py > server.py')
Path('work/deploy_owner4.sh').write_text(s)
