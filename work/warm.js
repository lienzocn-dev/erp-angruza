const pageCache=new Map(),visitCache=new Map()
function cachedRead(cache,key,ttl,max,read){
 const prior=cache.get(key)
 if(prior&&(prior.pending||Date.now()-prior.time<ttl))return prior.promise
 const entry={pending:true}
 entry.promise=read().then(data=>{
  entry.pending=false;entry.time=Date.now();entry.data=data
  return data
 },e=>{if(cache.get(key)===entry)cache.delete(key);throw e})
 cache.delete(key);cache.set(key,entry)
 if(cache.size>max)cache.delete(cache.keys().next().value)
 return entry.promise
}
function pageRead(uid,index){
 return cachedRead(pageCache,uid+':'+index,30000,24,()=>api('items',{uid,offset:String(index)}))
}
function visitRead(uid,id){
 return cachedRead(visitCache,uid+':'+id,300000,400,()=>api('item_visits',{uid,input:id}))
}
let warming=0
async function warmShop(){
 const run=++warming,selected=$('shop').value
 if(op==='items'&&selected!=='*')return
 const ids=selected==='*'?shops.map(s=>String(s.id)):[selected]
 for(const uid of ids){
  if(!uid||run!==warming||document.hidden)return
  try{
   const d=await pageRead(uid,0)
   if(run!==warming)return
   if(uid===ids[0]||selected!=='*'){
    for(const row of d.rows.slice(0,3)){
     if(run!==warming||document.hidden)return
     visitRead(uid,row[0]).catch(()=>{})
     await new Promise(resolve=>setTimeout(resolve,1000))
    }
   }
  }catch{}
  if(ids.length>1)await new Promise(resolve=>setTimeout(resolve,1500))
 }
}
