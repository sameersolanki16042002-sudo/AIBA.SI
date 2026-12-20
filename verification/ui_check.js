const fs=require('fs'),vm=require('vm'),assert=require('assert');
const elements={};
function el(id){return elements[id]??={classList:{add(){},remove(){},contains(){return false}},addEventListener(){},textContent:'',innerHTML:''}}
const ctx={document:{getElementById:el,querySelectorAll:()=>[]},window:{addEventListener(){}},navigator:{},sessionStorage:{getItem(){}},URL,console,fetch:async path=>({ok:true,json:async()=>path.endsWith('catalog')?{sources:[]}:{status:'not_checked'}})};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('static/app.js','utf8'),ctx);
(async()=>{
 await new Promise(resolve=>setImmediate(resolve));
 ctx.fetch=async(path,options)=>{assert.equal(options.method,'POST');return {ok:true,json:async()=>({status:'partial',market:{status:'manual_import',latest_session:'2026-11-20'},feeds:[{source:'RBI',status:'unavailable',items:[]}]})}};
 await el('update-data').onclick();
 assert(el('update-status').textContent.includes('Partial update'));
 assert(el('update-details').innerHTML.includes('Manual import'));
 assert(!el('send').disabled);
 assert(!ctx.headlineList([{items:[{title:'<b>',url:'javascript:bad()'}]}]).includes('javascript:'));
 const rows=Array.from({length:5},(_,i)=>({horizon:i+1,price_model:{status:'evaluated',price:100+i,day_change:.01}}));
 assert(ctx.weeklyPanel({week_version:1,forecast:rows}).includes('₹104'));
 console.log('PASS UI functions, manual refresh, fallback, safe links, five rows');
})()
