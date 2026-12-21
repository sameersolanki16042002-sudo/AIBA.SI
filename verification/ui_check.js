const fs=require('fs'),vm=require('vm'),assert=require('assert');
const elements={};
function el(id){return elements[id]??={classList:{add(){},remove(){},contains(){return false}},addEventListener(){},textContent:'',innerHTML:''}}
const ctx={document:{getElementById:el,querySelectorAll:()=>[]},window:{addEventListener(){}},navigator:{},sessionStorage:{getItem(){}},URL,console,fetch:async path=>({ok:true,json:async()=>path.endsWith('catalog')?{sources:[]}:{status:'not_checked'}})};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('static/app.js','utf8'),ctx);
vm.runInContext(fs.readFileSync("static/company.js","utf8"),ctx);
(async()=>{
 await new Promise(resolve=>setImmediate(resolve));
 assert(ctx.finTable([{period:'2025-03-31',TotalRevenue:10000000}], 'income','INR').includes('₹ cr'));
 assert(ctx.finTable([], 'cashflow','INR').includes('Unavailable'));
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
vm.runInContext(fs.readFileSync('static/deep.js','utf8'),ctx);
assert(Math.abs(ctx.dcf(100,0,.10,0,10)-100)<1e-6);
assert.equal(ctx.dcf(100,0,.03,.04,10),null);
const node={append(){},querySelector(){return {}},querySelectorAll(){return []},scrollIntoView(){}};
ctx.document.createElement=()=>({...node});
el('thread').append=()=>{};
ctx.renderCompany({symbol:'TEST.NS',sector:'test',fundamentals:{info:{},sections:{}},analysis:{fundamentals:[[],[]]},evidence:{report:{source:'test',rows:{Audit:[[1,'test']]}}}});
console.log('PASS DCF, invalid terminal rate and report rendering with mock DOM');
