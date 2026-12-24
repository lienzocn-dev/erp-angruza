from pathlib import Path
p=Path('workspace.html')
s=p.read_text()
old="  for(const value of row)tr.append(el('td',value))"
assert s.count(old)==1
s=s.replace(old,"  row.forEach((value,i)=>tr.append(el('td',product&&i===2?productStatusLabel(value):value)))")
s=s.replace('function listingStatus(v)',"""function productStatusLabel(value){
 const code=String(value??'').trim().toUpperCase()
 if(!code)return '—'
 const labels={ACTIVE:'激活',PAUSED:'暂停',CLOSED:'已关闭',UNDER_REVIEW:'审核中',INACTIVE:'未激活',PENDING:'待处理',PAYMENT_REQUIRED:'待付款',NOT_YET_ACTIVE:'尚未激活',DELETED:'已删除',PENDING_APPROVAL:'待审批'}
 return code+' / '+(labels[code]||'待核实')
}
function listingStatus(v)""")
p.write_text(s)
