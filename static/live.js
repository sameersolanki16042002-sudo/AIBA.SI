'use strict';
let currentFeed;
async function startTicks(button,symbol){
 if(currentFeed){const prev=currentFeed;prev.abort();if(button.dataset.running)return}
 const control=new AbortController();currentFeed=control;
 const out=button.nextElementSibling;
 button.dataset.running='1';button.textContent='Stop stream';out.textContent='Connecting…';
 let timer,last=0;
 try{
 const resp=await fetch('/api/ticks?symbol='+encodeURIComponent(symbol),{headers:{'x-aiba-token':token},cache:'no-store',signal:control.signal});
 if(!resp.ok)throw Error((await resp.json()).detail);
 const reader=resp.body.pipeThrough(new TextDecoderStream()).getReader();
 let buffer='';
 while(true){
 const part=await reader.read();if(part.done)break;
 buffer+=part.value;
 const lines=buffer.split('\n');buffer=lines.pop();
 for(const line of lines){
 if(!line)continue;
 const row=JSON.parse(line);if(row.error)throw Error(row.error);
 if(row.state){clearInterval(timer);out.textContent=row.state;continue}
 if(row.stamp<last)continue;last=row.stamp;
 const received=performance.now();
 const paint=()=>{const age=Math.max(Date.now()-row.stamp,row.age+performance.now()-received);out.textContent='Upstox · '+row.instrument+' · ₹'+num(row.price)+' · '+timeLabel(row.stamp)+' · '+(age>15000?'Stale':row.kind==='snapshot'?'Snapshot':'Broker update')+' · '+Math.floor(age/1000)+'s old'};
 clearInterval(timer);paint();timer=setInterval(paint,1000);
 }
 }
 out.textContent='Stream ended. Reconnect to resume.';
 }catch(e){out.textContent=control.signal.aborted?'Stream stopped':e.message}
 finally{clearInterval(timer);control.abort();if(currentFeed===control)currentFeed=null;delete button.dataset.running;button.textContent='Start Upstox ticks'}
}
window.addEventListener('pagehide',()=>currentFeed?.abort());
function checkDevice(btn){
 const box=btn.nextElementSibling;
 const controls=['query','send','update-data','access'];
 const issues=controls.filter(id=>{const r=$(id).getBoundingClientRect();return !r.width||r.right>innerWidth+1||r.left<0});
 box.textContent=innerWidth+' × '+innerHeight+' CSS px · '+(document.documentElement.scrollWidth>innerWidth+1?'Horizontal overflow':'Page width fits')+' · '+(issues.length?'Check controls '+issues.join(', '):'Search, refresh and access controls fit')+' · '+(CSS.supports('backdrop-filter','blur(10px)')?'Glass blur supported':'Blur fallback')+' · Layout only';
}
