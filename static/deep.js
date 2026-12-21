'use strict';
const dossier=new Map();
function dcf(f,g,k,t,n){
 if(![f,g,k,t,n].every(Number.isFinite)||f<=0||n<=0||k<=t||k<=0||g<=-1||t<=-1)return null;
 let v=0;for(let i=1;i<=5;i++)v+=f*((1+g)/(1+k))**i;
 return (v+f*((1+g)/(1+k))**5*(1+t)/(k-t))/n;
}
function advanced(div,r){
 const section=document.createElement('section');div.append(section);
 const o=r.evidence?.ownership,doc=r.evidence?.report;
 const warnings=Object.values(r.analysis||{}).flatMap(x=>x[1]);
 const fields=['Annual equity cash flow (₹ cr)','Growth for 5 years (%)','Cost of equity (%)','Terminal growth (%)','Shares outstanding (cr)'];
 const coverage=[r.performance?.length===4,r.fundamentals?.coverage?.income>=10,!!o,!!doc?.rows?.['Audit opinion'],!!r.sector_performance?.length];
 const missing=['10-year performance','10 annual income periods','ownership history','audit extracts','sector returns'].filter((x,i)=>!coverage[i]);
 section.innerHTML=`<h3>Investor review</h3><p>${warnings.length?'Investigate the flagged periods before drawing conclusions.':missing.length?'Evidence incomplete.':'Review the underlying filings and valuation assumptions.'} ${missing.length?'Missing '+esc(missing.join(', ')):''}</p>
 <p>Price history from ${esc(r.stats?.first_date)} to ${esc(r.stats?.latest_date)} · ${esc(r.stats?.observations)} sessions. ${r.stats?.years>=30?'Spans 30+ years; continuity unverified.':'Less than 30 years available or unknown.'}</p>
 <button class="quote">Check minute price</button><p class="quoteResult">Yahoo Finance • may be delayed, separate from streaming</p><button class="ticks">Start Upstox ticks</button><p role="status">Broker access required. Quotes do not validate forecasts.</p>
 <h3>Profitability & accounting checks</h3>${Object.entries(r.analysis||{}).map(([k,[rows,flags]])=>'<p>'+esc(k==='fundamentals'?'Provider':'Imported financials')+'</p>'+table(['Year end','ROE','ROCE proxy','Interest cover','Operating cash / profit'],rows.map(([d,a,b,c,e])=>[d,pct(a),pct(b),num(c),num(e)]))+'<p>'+esc(flags.join(' • ')||'No flags in available inputs. Missing data can hide risks.')+'</p>').join('')}
 <p>ROE uses net income / average equity. ROCE uses operating income / average assets less current liabilities. Cover uses operating income / interest. These screens cannot establish fraud. Financial firms require separate analysis.</p>
 <details open><summary>Management & annual report</summary>${r.leaders?.length?table(['Officer','Position'],r.leaders):'<p>Officers unavailable.</p>'}
 <p>Upload the company’s report below for ranked excerpts. Check the context on the original page. No independent background verification.</p>
 ${doc?'<p>'+esc(doc.source)+'</p>'+Object.entries(doc.rows).map(([k,items])=>'<details><summary>'+esc(k)+'</summary>'+items.map(([n,t])=>'<p>Page '+n+' · '+esc(t)+'</p>').join('')+'</details>').join(''):''}</details>
 <h3>Shareholding history</h3>${o?'<p>'+esc(o.source)+'</p>'+table(['Period','Promoter %','FII %','DII %','Pledged % of promoter stake'],o.rows):'<p>Import shareholding filings below.</p>'}
 <details><summary>Attach evidence for ${esc(r.symbol)}</summary><p>Each upload replaces that evidence category for this ticker. Keep original files. Imported evidence is unverified.</p>
 <p><a href="/static/ownership.csv" download>Ownership CSV header</a> </p><code>period,promoter,fii,dii,pledged_of_promoter</code><p><a href="/static/events.csv" download>Event CSV header</a> </p><code>date,name,after_close</code><p>Dates YYYY-MM-DD. Use 1 for after close, 0 otherwise. Annual report PDF or TXT, max 15 MB. Extraction stops at 500 pages or about 2.25 million characters. No OCR.</p>
 <form class="evidence"><select><option value="report">Annual report</option><option value="ownership">Ownership CSV</option><option value="events">Policy / crisis CSV</option></select><input required placeholder="Source or filing URL"><input required type="file" accept=".pdf,.csv,.txt"><button>Import & review</button><output></output></form></details>
 <h3>Company headline sentiment</h3><p>Experimental classifier trained on 18 example phrases. English only, no validated accuracy.</p>${r.tone?.length?table(['Headline','Tone'],r.tone):'<p>Headlines unavailable.</p>'}
 <h3>Peer comparison</h3><p>Sector proxy ${esc(r.proxy||'unmapped')}. Search another ticker to add it to this session. Check dates, currencies and industry before comparing.</p><div class="compare"></div>
 <h3>Equity DCF scenario</h3><p>Enter your assumptions. Use cash flow available to equity after net borrowing. Discount rate must exceed terminal growth.</p>
 <form class="dcf">${fields.map(t=>'<label>'+t+'<input type="number" step="any" required></label>').join('')}<button>Calculate</button><output></output></form>`;
 const i=r.fundamentals.info||{};
 dossier.set(r.symbol,[r.symbol,r.sector,r.stats?.latest_date,num(i.trailingPE),num(i.priceToBook),pct(r.performance?.find(x=>x.years===3)?.cagr),pct(r.analysis?.fundamentals?.[0]?.[0]?.[1])]);
 section.querySelector('.compare').innerHTML=table(['Ticker','Sector','Close date','P/E','P/B','3Y CAGR','Latest ROE'],[...dossier.values()]);
 section.querySelector('.ticks').onclick=e=>startTicks(e.currentTarget,r.symbol);
 section.querySelector('.quote').onclick=async()=>{const t=section.querySelector('.quoteResult');try{const z=await api('quote?symbol='+encodeURIComponent(r.symbol));t.textContent='₹'+num(z.close)+' · '+timeLabel(z.time)+' · 1 minute bar, possibly delayed'}catch(e){t.textContent=e.message}};
 section.querySelector('.dcf').onsubmit=e=>{e.preventDefault();let [f,g,k,t,n]=[...e.target.querySelectorAll('input')].map(x=>+x.value);let a=dcf(f,g/100,k/100,t/100,n);e.target.querySelector('output').textContent=a!=null&&Number.isFinite(a)?'Scenario ₹'+num(a)+' per share. Sensitive to assumptions.':'Check amounts and growth rates.'};
 section.querySelector('.evidence').onsubmit=async e=>{e.preventDefault();const form=e.target,out=form.querySelector('output'),[source,input]=form.querySelectorAll('input'),file=input.files[0];try{
 if(file.size>15000000)throw Error('File too large');out.textContent='Reading…';
 let body=/\.pdf$/i.test(file.name)?await new Promise((ok,no)=>{const a=new FileReader();a.onload=()=>ok('data:application/pdf;base64,'+a.result.split(',')[1]);a.onerror=no;a.readAsDataURL(file)}):await file.text();
 const kind=form.querySelector('select').value;
 const data=await api('evidence',{method:'POST',body:JSON.stringify({symbol:r.symbol,source:source.value,kind,body})});
 out.textContent='Saved. '+Object.keys(data.rows).length+' groups or entries. Reopening company…';
 $('legacy-forecast').checked=false;$('query').value=r.symbol;$('chat').requestSubmit()
 }catch(err){out.textContent=err.message}};
}
$('findListing').onclick=async()=>{
 const box=$('matches');box.textContent='Checking exchanges…';
 try{const q=$('query').value.trim();if(!q)throw Error('Enter a company name first.');
 const x=await api('listings?q='+encodeURIComponent(q)+'&refresh=true');
 box.textContent=Object.entries(x.coverage||{}).map(([k,v])=>k.toUpperCase()+' '+v.join(' ')).join(' · ')+' • '+x.rows.length+' matches shown';
 for(const row of x.rows){let b=document.createElement('button');b.type='button';b.textContent=row.name+' · '+row.symbol;b.onclick=()=>{$('query').value=row.symbol;box.replaceChildren();$('chat').requestSubmit()};box.append(b)}
 }catch(e){box.textContent=e.message}
};
