from pathlib import Path
p=Path('workspace.html')
s=p.read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
rep('</style>',"""
#grid .catalog,#grid .orderList{table-layout:fixed;width:100%}
#grid :is(.catalog,.orderList) :is(td,th){white-space:normal;overflow-wrap:anywhere;vertical-align:top;padding:12px 7px;min-width:0;line-height:1.55}
#grid .catalog th:nth-child(1){width:8%}
#grid .catalog th:nth-child(2){width:11%}
#grid .catalog th:nth-child(3){width:23%}
#grid .catalog th:nth-child(4){width:8%}
#grid .catalog th:nth-child(5){width:6%}
#grid .catalog th:nth-child(6){width:8%}
#grid .catalog th:nth-child(7){width:5%}
#grid .catalog th:nth-child(8){width:9%}
#grid .orderList th:nth-child(3){width:19%}
#grid .orderList th:last-child{width:18%}
#grid :is(.catalog,.orderList) td:nth-child(3){font-weight:500;line-height:1.7}
#grid :is(.catalog,.orderList) button{max-width:100%;margin:2px 4px 3px 0;white-space:normal;padding:5px 8px}
#grid :is(.catalog,.orderList) .explorer{margin:0 0 6px;padding:6px;font-size:12px}
#grid .practice{color:#586679;margin-top:8px;font-size:12px;cursor:pointer}
#grid .catalog td img{max-width:100%}
@media(max-width:1150px){
 #grid :is(.catalog,.orderList),#grid :is(.catalog,.orderList) tbody{display:block}
 #grid :is(.catalog,.orderList) tr:first-child{display:none}
 #grid :is(.catalog,.orderList) tr:not(:first-child){display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-bottom:2px solid #d8e2eb;padding:10px 0}
 #grid :is(.catalog,.orderList) td{display:block;border:0;padding:5px}
 #grid :is(.catalog,.orderList) td:before{display:block;content:attr(data-label);font-size:12px;color:#53697a}
 #grid :is(.catalog,.orderList) td:is(:nth-child(3),:last-child){grid-column:1/-1}
}
</style>""")
rep(" if(product)header.append", " t.className=product?'catalog':'orderList'\n if(product)header.append")
rep(" header.append(el('th','详情'))"," header.append(el('th',product?'详情与操作 · 提交前需核对':'详情与操作'))")
rep("    actions.append(sim)\n    sim.style.display='block'","""    const practice=el('details','','practice')
    practice.append(el('summary','模拟练习 · 不提交美客多'),sim)
    actions.append(practice)""")
rep("  addOwnerActions(row,d,tr)\n  t.append(tr)","""  addOwnerActions(row,d,tr)
  const practiceBox=actions.querySelector('.practice')
  if(practiceBox)actions.append(practiceBox)
  Array.from(tr.cells).forEach((cell,i)=>cell.setAttribute('data-label',header.cells[i].textContent))
  t.append(tr)""")
p.write_text(s)
