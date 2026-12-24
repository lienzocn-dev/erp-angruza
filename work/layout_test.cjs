const source=require('fs').readFileSync('layout_check.html','utf8'),assert=require('assert')
class Element{
 constructor(tag,text){this.tag=tag;this.textContent=text;this.style={};this.childNodes=[];this.options=[];this.value=''}
 append(...nodes){for(let n of nodes){n.parent=this;this.childNodes.push(n)}}
 get lastElementChild(){return this.childNodes.at(-1)}
 get cells(){return this.childNodes}
 remove(){this.parent.childNodes=this.parent.childNodes.filter(n=>n!==this)}
 replaceChildren(...nodes){this.childNodes=[];this.append(...nodes)}
 add(o){this.options.push(o)}
 querySelector(){return this.childNodes.find(n=>n.className==="practice")} before(){}setAttribute(){}showModal(){}
}
const el=(...a)=>new Element(...a),nodes={},$=k=>nodes[k]??=el(k),document={body:el('body'),createElement:el},Option=Element
let op,shops=[{}],seq=0,offset=0,requests=[],state=()=>{},ownerButton=()=>el('button')
async function api(action,p){requests.push([action,p]);if(action==='markets')return {markets:[{id:'22',site:'MLM'},{id:'33',site:'MLA'}]};return {head:['a','b','c'],rows:[['123','name'.repeat(200),'active']],fields:{123:{thumbnail:'https://a.mlstatic.com/test.jpg'}},orderPage:op!=='items',more:true}}
const part=(a,b)=>source.slice(source.indexOf(a),source.indexOf(b,source.indexOf(a)))
eval(part('function explorer(','function customer(')+part('function addOwnerActions(','const historyButton')+part('function actionsFor(','async function detail(id')+`
;(async()=>{
for(const site of ['MLA','MLM','CBT']){
 $('shop').selectedOptions=[{dataset:{site}}]
 for(op of ['items','shipping','billing','discounts']){
  await load()
  let row=$('grid').lastElementChild.lastElementChild
  if(op==='items'){
   assert.equal(row.cells[2].textContent.length,800);assert(row.cells[0].lastElementChild.src.endsWith('test.jpg'))
   row.lastElementChild.childNodes[1].onclick()
   assert.equal(requests.at(-1)[0],'item_visits')
   assert.equal(op,'items')
  }else{
   assert.equal(requests.at(-1)[1].input,'')
   if(site==='CBT')assert.equal(requests.at(-1)[1].market,'22')
   offset=20;await load();assert.equal(requests.at(-1)[1].offset,'20');offset=0
  }
 }
}
console.log('mock UI OK')
})()`)

