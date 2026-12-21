'use strict';
const FIN_ROWS={
income:[['Revenue','TotalRevenue'],['Operating profit','OperatingIncome'],['Net profit','NetIncome'],['Diluted EPS','DilutedEPS'],['Interest expense','InterestExpense']],
balance:[['Assets','TotalAssets'],['Liabilities','TotalLiabilitiesNetMinorityInterest'],['Shareholders’ equity','StockholdersEquity'],['Total debt','TotalDebt'],['Cash and equivalents','CashAndCashEquivalents'],['Current assets','CurrentAssets'],['Current liabilities','CurrentLiabilities']],
cashflow:[['Operating cash flow','OperatingCashFlow'],['Investing cash flow','InvestingCashFlow'],['Financing cash flow','FinancingCashFlow'],['Capital expenditure','CapitalExpenditure'],['Free cash flow','FreeCashFlow']],
quarterly:[['Revenue','TotalRevenue'],['Operating profit','OperatingIncome'],['Net profit','NetIncome'],['Diluted EPS','DilutedEPS']]
};
function finTable(rows,kind,currency){
 if(!rows?.length)return '<p>Unavailable from this source.</p>';
 const scale=currency==='INR'?1e7:1, suffix=scale===1?' '+(currency||'currency unconfirmed'):' ₹ cr';
 return table(['Period ended',...FIN_ROWS[kind].map(([label,key])=>label+(key==='DilutedEPS'?' / share':suffix))],rows.map(r=>[r.period,...FIN_ROWS[kind].map(([_,key])=>r[key]==null?'—':num(r[key]/(key==='DilutedEPS'?1:scale)))]));
}
function financialView(f,currency,manual=false){
 const labels={income:'Profit & loss',balance:'Balance sheet',cashflow:'Cash flow',quarterly:'Quarterly results'};
 return Object.keys(labels).filter(k=>!manual||k!=='quarterly').map(k=>`<details class="finance-section" ${k==='income'?'open':''}><summary>${labels[k]} <span>${f.sections?.[k]?.length||0} periods</span></summary>${finTable(f.sections?.[k],k,currency)}</details>`).join('')+
 '<h3>Period-matched financial ratios</h3>'+table(['Period','Net margin','Operating margin','Debt / equity','Current ratio'],(f.ratios||[]).map(r=>[r.period,pct(r.net_margin),pct(r.operating_margin),num(r.debt_equity),num(r.current_ratio)]))+'<p>Ratios require matched periods and positive denominators. Sector-specific accounting, especially banks, needs separate interpretation.</p>';
}
function renderCompany(r){
 const f=r.fundamentals||{},i=f.info||{},s=r.stats,div=document.createElement('article');
 div.className='report company-report panel';
 const currency=i.financialCurrency;
 const priceStatus=r.source?.stale_fallback?'Cached fallback':r.source?.kind==='import'?'Manual import (not refreshed)':s?'Provider close; check session date':'Unavailable';
 const pRows=(series)=>(series||[]).map(p=>[p.years+'Y',p.start+' → '+p.end,pct(p.total),pct(p.cagr)]);
 const latest=(f.ratios||[])[0]||{};
 const flags=[];
 if(latest.net_margin!=null&&latest.net_margin<0)flags.push('Latest available annual net margin is negative.');
 if(latest.debt_equity!=null&&latest.debt_equity>2)flags.push('Debt/equity exceeds 2×; check sector context and debt maturity.');
 if(!f.coverage?.income||!f.coverage?.balance||!f.coverage?.cashflow)flags.push('Financial statement coverage is incomplete.');
 if(s?.max_drawdown!=null)flags.push('Historical maximum drawdown '+pct(s.max_drawdown)+'. Recovery is uncertain.');
 div.innerHTML=`<div class="reporthead"><div><div class="ticker">${esc(r.symbol)} · ${esc(r.sector)}</div><h2>${esc(r.name)}</h2><small>Research checked ${esc(timeLabel(r.asof))}</small></div><div><small>Last historical close</small><h2>${s?'₹'+esc(num(s.latest)):'Unavailable'}</h2><small>${esc(s?.latest_date||'No price series')} · ${esc(priceStatus)}</small></div></div>
 <div class="stats">${metric('Market cap (provider quote)',i.marketCap==null?'—': i.currency==='INR'?'₹'+num(i.marketCap/1e7)+' cr':num(i.marketCap)+' '+(i.currency||'currency unconfirmed'))}${metric('Trailing P/E',num(i.trailingPE))}${metric('Price / book',num(i.priceToBook))}${metric('Price history',s?s.years.toFixed(1)+' years':'Unavailable')}</div>
 <h3>Business overview</h3><p>${esc(i.longBusinessSummary||'Business description unavailable.')}</p><p>${esc(i.industry||'Industry unavailable')} · Financial currency: ${esc(currency||'Unconfirmed')}</p>
 <h3>Financial statements</h3><p>${esc(f.source)} · ${esc(f.basis)} · ${esc(f.status)} · Checked ${esc(timeLabel(f.checked_at))}; data retrieved ${esc(timeLabel(f.fetched_epoch?f.fetched_epoch*1000:null))}. Target: 10 annual periods; actual counts shown below. Amounts in ₹ crore only for INR; EPS per share.</p>
 ${financialView(f,currency)}
 ${r.imported_financials?`<h3>Imported annual statements</h3><p>${esc(r.imported_financials.source)} · ${esc(r.imported_financials.basis)} · User-provided, independently unverified.</p>${financialView(r.imported_financials,'INR',true)}`:''}
 <h3>Ownership and valuation</h3><div class="stats">${metric('Insider holdings (provider)',pct(i.heldPercentInsiders))}${metric('Institutional holdings (provider)',pct(i.heldPercentInstitutions))}</div><p>Promoter, FII, DII and pledge breakdown not confirmed. See exchange filings.</p>
 <h3>Price performance</h3><p>${esc(r.source?.source||'Price data unavailable')} · Adjusted series required for CAGR; returns include provider corporate-action adjustments, not a live price.</p><div class="plot"></div>${table(['Period','Dates','Total change','CAGR'],pRows(r.performance))}
 <h3>Benchmark and sector comparison</h3><p>Nifty 50</p>${table(['Period','Dates','Total change','CAGR'],pRows(r.benchmark_performance))}<p>Sector proxy</p>${table(['Period','Dates','Total change','CAGR'],pRows(r.sector_performance))}<p>Related companies (same mapped proxy, not a valuation ranking)</p><div class="chips">${(r.peer_candidates||[]).map(p=>`<button type="button" class="peer" data-symbol="${esc(p.symbol)}">${esc(p.name)}</button>`).join('')||'Unavailable'}</div>
 <h3>Historical event reactions</h3><p>Selected dated events only; observed returns do not establish causation.</p>${table(['Event','Date','Stock 1d','Stock 5d','Nifty 5d'],(r.events||[]).map(e=>[e.name,e.date,pct(e.returns?.['1']?.stock),pct(e.returns?.['5']?.stock),pct(e.returns?.['5']?.market)]))}
 <p>Event sources: ${(r.events||[]).map(e=>'<a href="'+esc(verifiedHttpUrl(e.source)||'#')+'" target="_blank" rel="noopener noreferrer">'+esc(e.date)+'</a>').join(' · ')||'Unavailable'}</p>
 ${reportNews(r)}
 <h3>Research summary & risk checks</h3><ul>${flags.map(t=>'<li>'+esc(t)+'</li>').join('')||'<li>No automated flags from available fields; missing risks may remain.</li>'}</ul><p>Rule-based evidence review. No buy/sell instruction. Verify all figures against annual reports. Missing data is not evidence of low risk.</p><h3>Official filings</h3>${(r.filings||[]).map(x=>`<p><a href="${esc(verifiedHttpUrl(x.url)||'#')}" target="_blank" rel="noopener noreferrer">${esc(x.name)}</a></p>`).join('')}`;
 advanced(div,r);
 if(r.chart?.length)chart(div.querySelector('.plot'),r.chart,2520);
 div.querySelectorAll('.peer').forEach(b=>b.onclick=()=>{$('query').value=b.dataset.symbol;$('chat').requestSubmit()});
 $('thread').append(div);div.scrollIntoView({block:'start',behavior:'smooth'});
}
$('financial-import').onsubmit=async e=>{
 e.preventDefault();const status=$('financial-result');
 try{
  const file=$('financial-file').files[0];if(!file||file.size>1000000)throw Error('CSV file required, max 1 MB');
  const r=await api('financial-import',{method:'POST',body:JSON.stringify({symbol:$('financial-symbol').value,source:$('financial-source').value,basis:$('financial-basis').value,csv:await file.text()})});
  status.textContent='Imported. Search the same ticker to view the annual statements separately.';
 }catch(e){status.textContent=e.message}
};
