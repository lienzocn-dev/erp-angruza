const source=require('fs').readFileSync('front_check.html','utf8'),assert=require('assert')
class Element{
 constructor(tag,text){this.tag=tag;this.textContent=text;this.style={};this.childNodes=[];this.dataset={};this.options=[];this.value=''}
 append(...nodes){for(let n of nodes){n.parent=this;n.parentElement=this;this.childNodes.push(n)}}
 get lastElementChild(){return this.childNodes.at(-1)}
 get children(){return this.childNodes} get cells(){return this.childNodes}
 remove(){this.parent.childNodes=this.parent.childNodes.filter(n=>n!==this)}
 replaceChildren(...nodes){this.childNodes=[];this.append(...nodes)}
 add(o){this.options.push(o)}
 querySelector(){return this.childNodes.find(n=>n.className==="practice")} before(...nodes){this.parent?.append(...nodes)}setAttribute(){}showModal(){this.open=true} reportValidity(){return true} addEventListener(){}
}
const el=(...a)=>new Element(...a),nodes={},$=k=>nodes[k]??=el(k),document={body:el('body'),createElement:el},Option=Element
let op,shops=[{}],seq=0,offset=0,requests=[],state=()=>{},accepted=false,confirm=()=>accepted
async function api(action,p){requests.push([action,p]);if(action==='catalog_fields')return {rows:[{code:'title',label:'商品标题',value:'Old title',kind:'text',options:[]}]};if(action==='review_live'&&p.kind==='catalog_edit')return {before:{old:'Old title',new:p.value},ticket:'test'};if(action==='listing_state')return {status:'active',price:22,available_quantity:0,currency_id:'MXN'};if(action==='review_live')return {before:{status:'active'},after:{status:'paused'},ticket:'mock'};if(action==='markets')return {markets:[{id:'22',site:'MLM'},{id:'33',site:'MLA'}]};return {head:['a','b','c'],rows:[['123','name'.repeat(200),'active']],fields:{123:{thumbnail:'https://a.mlstatic.com/test.jpg'}},orderPage:op!=='items',more:true}}
const part=(a,b)=>source.slice(source.indexOf(a),source.indexOf(b,source.indexOf(a)))
eval(part('function explorer(','function customer(')+part('const pageCache=','const historyButton')+part('function actionsFor(','async function detail(id')+`
;(async()=>{
for(const site of ['MLA','MLM','CBT']){
 $('shop').selectedOptions=[{dataset:{site}}];nodes.shop.value=site
 for(op of ['items','shipping','billing','discounts']){
  await load()
  let row=$('grid').lastElementChild.lastElementChild
  if(op==='items'){
   assert.equal(row.cells[3].textContent,'ACTIVE / 激活');assert.equal(productStatusLabel('paused'),'PAUSED / 暂停');assert.equal(productStatusLabel(null),'—');assert.equal(row.cells[2].textContent.length,800);assert(row.cells[0].childNodes[0].src.endsWith('test.jpg'))
   await Promise.resolve();await Promise.resolve()
   assert.equal(requests.at(-1)[0],'item_visits')
   assert.equal(op,'items')
  }else{
   assert.equal(requests.at(-1)[1].input,'')
   if(site==='CBT')assert.equal(requests.at(-1)[1].market,'22')
   offset=20;await load();assert.equal(requests.at(-1)[1].offset,'20');offset=0
  }
 }
}
const tile=el('div','')
assert.equal(storefront(tile,{MLB1:'https://produto.mercadolivre.com.br/MLB-1',MLM2:'http://articulo.mercadolibre.com.mx/MLM-2',MLA4:'https://notmercadolibre.com.ar/a',MLA3:'javascript:alert(1)'}),2)
assert.equal(tile.lastElementChild.target,'_blank')
assert.equal(tile.lastElementChild.href,'https://articulo.mercadolibre.com.mx/MLM-2')
const count=()=>requests.filter(r=>r[0]==='items').length
const before=count()
await Promise.all([pageRead('fresh',0),pageRead('fresh',0)])
await pageRead('fresh',0)
assert.equal(count(),before+1)
const btn=ownerButton('暂停刊登','status','MLM1',[],{value:'paused'})
btn.onclick()
await Promise.resolve()
const dialog=document.body.lastElementChild
assert(dialog.childNodes.some(n=>n.textContent?.includes('当前库存：0')))
await dialog.childNodes.find(n=>n.textContent==='核对本次修改').onclick()
const submit=dialog.lastElementChild.lastElementChild
assert(dialog.lastElementChild.childNodes[0].textContent.includes('销售中 → 已暂停'))
await submit.onclick()
assert.equal(requests.at(-1)[0],'review_live')
accepted=true
await Promise.all([submit.onclick(),submit.onclick()])
assert.equal(requests.filter(r=>r[0]==='commit_live').length,1)
for(const kind of ['edit','discount']){
 ownerButton('test',kind,'MLM1',kind==='edit'?[]:[['value','折扣价']]).onclick()
 await Promise.resolve()
 assert(document.body.lastElementChild.childNodes.some(n=>n.textContent?.includes('当前刊登价：22 MXN')))
}
accepted=false
const c=catalogButton('MLA111',false)
c.onclick()
await Promise.resolve()
const editor=document.body.lastElementChild
const line=editor.lastElementChild.lastElementChild
assert.equal(line.childNodes[0].textContent,'商品标题')
line.childNodes[1].childNodes[1].value='New title'
await line.lastElementChild.onclick()
const popup=document.body.lastElementChild
assert(popup.childNodes[1].textContent.includes('New title'))
await popup.lastElementChild.lastElementChild.onclick()
assert.equal(requests.at(-1)[0],'review_live')
accepted=true
await popup.lastElementChild.lastElementChild.onclick()
assert.equal(requests.at(-1)[0],'commit_live')
assert.equal(requests.at(-1)[1].value,'New title')
console.log('new editor review cancel and submit OK')
console.log('mock UI cache, cancel, double click and price OK')
})()`)






