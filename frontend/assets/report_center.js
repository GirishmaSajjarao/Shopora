/* Administrator report navigation, previews and downloads. */
const reportState={view:localStorage.getItem('shopora-report-view')||'table', page:1, filters:{},
    selected:new Set(), timer:null, request:null, data:null};
const reportFormats=['pdf','xlsx','csv','json'];
const reportEnvironments={direct:'Direct · host unrecorded',direct_render:'Direct Render',github_actions:'GitHub Actions',
    local_worker:'Local worker',offline:'Offline'};
const reportFilterLabels={framework:'Framework',metric:'Metric',dataset:'Dataset',execution:'Execution environment',
    provider:'AI provider',model:'Model',outcome:'Status',evaluation_mode:'Evaluation type'};
const reportSorts={newest:'Newest',oldest:'Oldest',id:'Report ID',title:'Title',framework:'Framework',metric:'Metric',
    dataset:'Dataset',execution:'Execution environment',model:'Model',passed:'Passed cases',status:'Status',
    duration:'Duration',score:'Score'};
const asReportLabel=(name,key)=>name==='framework'?reportState.data?.labels[key]||key:
    name==='execution'?reportEnvironments[key]||key:statusText(key);
const reportTitle=r=>r.custom_name||r.title;
const asDate=value=>{
    if(!value)return '\u2014';
    const iso=value.replace(' ','T').replace(/([+-]\d{2})$/,'$1:00');
    return new Date(/(?:Z|[+-]\d{2}:?\d{2})$/i.test(iso)?iso:iso+'Z').toLocaleString('en-IN');
};
const reportDuration=value=>value==null?'—':(value>=1000?(value/1000).toFixed(1)+' s':value+' ms');
const reportScore=value=>value==null?'—':Number(value).toFixed(2);
function reportSelectionLabel(row){
    return '<label><input type="checkbox" '+(reportState.selected.has(row.rid)?'checked':'')+
        ' aria-label="Select report '+row.rid+'" onchange="toggleReport('+row.rid+',this)"></label>';
}
function selectOptions(values,current,name){
    return values.map(key=>'<option value="'+esc(key)+'" '+(key===current?'selected':'')+'>'+
        esc(asReportLabel(name,key))+'</option>').join('');
}
function mountReportCenter(capabilities){
    const target=$('reportCenter');
    if(!target)return;
    reportState.available=Object.values(capabilities.execution_by_suite||{}).filter(mode=>mode!=='unavailable').length;
    target.innerHTML=`
    <div class="report-controls card">
      <div class="report-toolbar">
        <label class="report-search">Search reports <input id="reportSearch" type="search" maxlength="160" placeholder="Title, model, report ID or tag" value="${esc(reportState.filters.q||'')}"></label>
        <label>Layout <select id="reportLayout"><option value="table">Table view</option><option value="card">Card view</option><option value="folder">Folder view</option></select></label>
        <label>Sort reports <select id="reportSort">${Object.entries(reportSorts).map(([value,label])=>`<option value="${value}" ${(reportState.filters.sort||'newest')===value?'selected':''}>${label}</option>`).join('')}</select></label>
        <button class="secondary" type="button" onclick="resetReportFilters()">Clear all filters</button>
      </div>
      <details id="reportAdvanced"><summary>Advanced filters</summary><div id="reportFilterFields" class="report-filters"></div></details>
      <div id="reportFilterChips" class="report-chips" aria-label="Active report filters"></div>
    </div>
    <div id="reportSummary" class="report-summary"></div>
    <div class="report-chips"><button class="secondary" onclick="setReportFilter('archived','')">Active reports</button>
    <button class="secondary" onclick="setReportFilter('archived','true')">Archived reports</button></div>
    <div id="reportCategories" class="report-categories" aria-label="Framework categories"></div>
    <div class="report-actions"><span id="reportSelectionStatus" aria-live="polite"></span>
      <button id="reportsCompareButton" class="secondary" onclick="compareReports()">Compare selected</button>
      <label>ZIP format <select id="reportZipFormat">${reportFormats.map(fmt=>`<option value="${fmt}">${fmt==='xlsx'?'Excel':fmt.toUpperCase()}</option>`).join('')}</select></label>
      <button id="reportsBulkButton" onclick="downloadReportZIP()">Download ZIP</button>
      <button id="reportsClearSelection" class="secondary" onclick="clearReportSelection()">Clear selection</button>
    </div>
    <p id="reportCenterStatus" role="status" aria-live="polite"></p>
    <div id="reportResults"></div>
    <details class="card report-analytics"><summary>Evaluation analytics</summary><div id="reportAnalytics"></div></details>
    <dialog id="reportPreview" aria-labelledby="reportPreviewTitle"><form method="dialog"><button class="secondary">Close report</button></form><div id="reportPreviewBody"></div></dialog>
    <dialog id="reportComparison" aria-labelledby="reportComparisonTitle"><form method="dialog"><button class="secondary">Close comparison</button></form><div id="reportComparisonBody"></div></dialog>`;
    $('reportLayout').value=reportState.view;
    $('reportLayout').addEventListener('change',event=>{
        reportState.view=event.target.value;
        localStorage.setItem('shopora-report-view',reportState.view);
        if(reportState.data)renderReportResults(reportState.data);
    });
    $('reportSearch').addEventListener('input',event=>{
        const text=event.target.value.trim();
        clearTimeout(reportState.timer);
        reportState.timer=setTimeout(()=>setReportFilter('q',text),240);
    });
    $('reportSort').addEventListener('change',event=>setReportFilter('sort',event.target.value));
    updateReportSelection();
    loadReportCenter();
}
function setReportFilter(key,value){
    clearTimeout(reportState.timer);
    if(value)reportState.filters[key]=value;
    else delete reportState.filters[key];
    if(key==='framework')delete reportState.filters.metric;
    if(key==='q'&&$('reportSearch'))$('reportSearch').value=value||'';
    reportState.page=1;
    loadReportCenter();
}
function resetReportFilters(){
    reportState.filters={};
    reportState.page=1;
    if($('reportSearch'))$('reportSearch').value='';
    if($('reportSort'))$('reportSort').value='newest';
    loadReportCenter();
}
function reportFramework(key){
    if(!$('reportCenter'))return;
    setReportFilter('framework',key);
    $('evaluation-history').focus();
    $('evaluation-history').scrollIntoView({block:'start'});
}
function openReportFolder(framework,metric){
    reportState.filters.framework=framework;
    if(metric)reportState.filters.metric=metric;
    else delete reportState.filters.metric;
    reportState.page=1;
    loadReportCenter();
}
function goReportPage(page){
    reportState.page=page;
    loadReportCenter();
}
async function loadReportCenter(){
    const target=$('reportResults');
    if(!target)return;
    reportState.request?.abort();
    const request=new AbortController();
    reportState.request=request;
    const args=new URLSearchParams({...reportState.filters,page:reportState.page});
    $('reportCenterStatus').textContent='Loading reports…';
    target.setAttribute('aria-busy','true');
    if(!target.children.length)target.innerHTML='<div class="report-skeleton" aria-hidden="true"></div>';
    try{
        const data=await api('admin/report-center?'+args,'GET',undefined,request.signal);
        if(reportState.request!==request||!target.isConnected)return;
        reportState.data=data;
        reportState.page=data.page;
        renderReportControls(data);
        renderReportResults(data);
        renderReportAnalytics(data.analytics);
        $('reportCenterStatus').textContent=data.total+' matching reports';
    }catch(error){
        if(error.name!=='AbortError'&&target.isConnected){
            $('reportCenterStatus').textContent=error.message;
            target.innerHTML='<button class="secondary" onclick="loadReportCenter()">Retry loading reports</button>';
        }
    }finally{if(reportState.request===request&&target.isConnected)target.removeAttribute('aria-busy');}
}
function renderReportControls(data){
    const filters=reportState.filters;
    $('reportFilterFields').innerHTML=Object.entries(reportFilterLabels).map(([name,label])=>{
        const options=name==='framework'?Object.keys(data.labels):data.facets[name]||[];
        return `<label>${label}<select onchange="setReportFilter('${name}',this.value)"><option value="">All</option>${selectOptions(options,filters[name],name)}</select></label>`;
    }).join('')+`
      <label>From date <input type="date" value="${esc(filters.start||'')}" onchange="setReportFilter('start',this.value)"></label>
      <label>To date <input type="date" value="${esc(filters.end||'')}" onchange="setReportFilter('end',this.value)"></label>
      <label><input type="checkbox" ${filters.favorite?'checked':''} onchange="setReportFilter('favorite',this.checked?'true':'')">Favorites only</label>
      <label><input type="checkbox" ${filters.archived?'checked':''} onchange="setReportFilter('archived',this.checked?'true':'')">Archived reports</label>`;
    const counts={};
    data.folders.forEach(row=>{counts[row.framework]=(counts[row.framework]||0)+row.total;});
    $('reportCategories').innerHTML=[['','All frameworks'],...Object.entries(data.labels)].map(([key,label])=>
        `<button class="secondary" aria-pressed="${(filters.framework||'')===key}" onclick="reportFramework('${key}')">${esc(label)} <small>${key?counts[key]||0:Object.values(counts).reduce((a,b)=>a+b,0)}</small></button>`
    ).join('');
    $('reportFilterChips').innerHTML='';
    for(const [key,value] of Object.entries(filters)){
        if(key==='sort')continue;
        const chip=document.createElement('button');
        chip.type='button';chip.className='secondary';chip.textContent=
            (reportFilterLabels[key]||({q:'Search',start:'From',end:'To',favorite:'Favorites',archived:'Archived'}[key]||key))+
            (value==='true'?'':': '+asReportLabel(key,value))+' ×';
        chip.addEventListener('click',()=>setReportFilter(key,''));
        $('reportFilterChips').append(chip);
    }
    const add=(rows,key)=>rows.reduce((total,row)=>total+Number(row[key]||0),0);
    const groups=data.counts,jobs=Object.fromEntries(data.jobs.map(r=>[r.state,r.count]));
    const execution=key=>add(groups.filter(row=>row.execution===key),'count');
    const passed=add(groups,'passed'),failed=add(groups,'failed');
    const summary=[['Reports',add(groups,'count')],['Evaluation jobs',add(data.jobs,'count')],['Completed jobs',jobs.completed||0],['Failed jobs',(jobs.failed||0)+(jobs.interrupted||0)],['Pending retries',jobs.retry_pending||0],['Passed evaluations',add(groups.filter(r=>r.outcome==='passed'),'count')],
        ['Failed evaluations',add(groups.filter(r=>r.outcome==='failed'),'count')],['Case pass rate',passed+failed?(100*passed/(passed+failed)).toFixed(1)+'%':'—'],
        ['Running',(jobs.running||0)+(jobs.dispatching||0)],['Queued',(jobs.queued||0)+(jobs.retry_pending||0)],['Cloud',execution('github_actions')],['Direct Render',execution('direct_render')],
        ['Local worker',execution('local_worker')],['Available frameworks',reportState.available],['Latest',asDate(data.latest)]];
    $('reportSummary').innerHTML=summary.map(([label,value])=>`<article class="card"><small>${label}</small><strong>${esc(value)}</strong></article>`).join('');
}
function renderReportResults(data){
    const rows=data.reports;
    const title=row=>`<button class="secondary report-title" onclick="openQaReport(${row.rid})">${esc(reportTitle(row))}</button>`;
    const badge=row=>`<span class="report-state" data-state="${esc(row.outcome)}">${esc(statusText(row.outcome))}</span>`;
    const count=row=>`${row.passed}/${row.passed+row.failed} passed${row.score==null?'':' · '+reportScore(row.score)}`;
    const tags=row=>row.tags.length?`<small>${esc(row.tags.join(' · '))}</small>`:'';
    const cards=entries=>`<div class="report-cards">${entries.map(row=>`<article class="card">
       <div class="report-card-top">${reportSelectionLabel(row)} ${badge(row)}</div>${title(row)}
       <p>${esc(data.labels[row.framework])} · ${esc(asReportLabel('execution',row.execution)||'Environment unrecorded')}</p>
       <p>${esc(count(row))} · ${esc(reportDuration(row.duration))}</p><small>${esc(asDate(row.created))}</small>${tags(row)}
       <button class="secondary" onclick="openQaReport(${row.rid})">Details and exports</button></article>`).join('')}</div>`;
    let markup='';
    if(reportState.view==='folder'){
        const groups=Object.groupBy(data.folders,item=>item.framework);
        markup=Object.entries(groups).map(([framework,items])=>`<details class="card report-folder" ${reportState.filters.framework===framework?'open':''}>
            <summary>${esc(data.labels[framework])} · ${items.reduce((a,b)=>a+b.total,0)}</summary>
            <button class="secondary" onclick="openReportFolder('${framework}','')">Show framework reports</button>
            <div class="report-chips">${items.map(item=>`<button class="secondary" data-metric="${esc(item.metric)}" onclick="openReportFolder('${framework}',this.dataset.metric)">${esc(asReportLabel('metric',item.metric)||'Suite checks')} · ${item.total}</button>`).join('')}</div>
            ${reportState.filters.framework===framework?cards(rows):''}</details>`).join('');
    }else if(reportState.view==='card'){
        markup=cards(rows);
    }else{
        const headings=[['','Select'],['id','ID'],['title','Report'],['framework','Framework'],['metric','Metric'],['dataset','Dataset'],
            ['execution','Environment'],['','Provider'],['model','Model'],['passed','Result'],['','Execution status'],['status','Evaluation outcome'],['duration','Duration'],['newest','Date'],['','Actions']];
        markup=`<div class="tablewrap report-table" tabindex="0" aria-label="Report table"><table><thead><tr>${headings.map(([key,label])=>
            `<th scope="col">${key?`<button class="secondary" onclick="setReportSort('${key}')">${label}</button>`:label}</th>`).join('')}</tr></thead><tbody>
            ${rows.map(row=>`<tr> <td>${reportSelectionLabel(row)}</td><td>#${row.rid}</td><td>${title(row)}${tags(row)}</td>
            <td>${esc(data.labels[row.framework])}</td><td>${esc(asReportLabel('metric',row.metric)||'—')}</td><td>${esc(row.dataset||'—')}</td>
            <td>${esc(asReportLabel('execution',row.execution)||'—')}</td><td>${esc(row.provider||String.fromCharCode(8212))}</td><td>${esc(row.model||'—')}</td><td>${esc(count(row))}</td>
            <td>${esc(row.execution_status?statusText(row.execution_status):'Unrecorded')}</td><td>${badge(row)}</td><td>${esc(reportDuration(row.duration))}</td><td>${esc(asDate(row.created))}</td>
            <td><button class="secondary" onclick="openQaReport(${row.rid})">Open</button></td></tr>`).join('')}</tbody></table></div>`;
    }
    if(!rows.length)markup+='<p class="card">No reports match these filters. Clear filters or select another folder.</p>';
    if(reportState.view!=='folder'||reportState.filters.framework)
        markup+=`<nav class="report-toolbar" aria-label="Report pages"><button class="secondary" onclick="goReportPage(${data.page-1})" ${data.page===1?'disabled':''}>Previous reports</button>
        <span>Page ${data.page} of ${data.last}</span><button class="secondary" onclick="goReportPage(${data.page+1})" ${data.page===data.last?'disabled':''}>Next reports</button></nav>`;
    $('reportResults').innerHTML=markup;
}
function setReportSort(key){
    const sort=key==='newest'&&reportState.filters.sort==='newest'?'oldest':key;
    $('reportSort').value=sort;
    setReportFilter('sort',sort);
}
function toggleReport(id,input){
    if(input.checked&&reportState.selected.size>=8){
        input.checked=false;
        $('notice').textContent='Select at most eight reports.';
        return;
    }
    if(input.checked)reportState.selected.add(id);else reportState.selected.delete(id);
    updateReportSelection();
}
function updateReportSelection(){
    const n=reportState.selected.size;
    $('reportSelectionStatus').textContent=n+' selected';
    $('reportsBulkButton').disabled=n<1;
    $('reportsCompareButton').disabled=n<2||n>4;
    $('reportsClearSelection').disabled=n===0;
}
function clearReportSelection(){
    reportState.selected.clear();
    updateReportSelection();
    if(reportState.data)renderReportResults(reportState.data);
}
const downloadReportZIP=act(async()=>{
    const blob=await privateFile('admin/report-center/bulk',{
        method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({ids:[...reportState.selected],format:$('reportZipFormat').value})
    });
    downloadBlob(blob,'shopora-evaluation-reports.zip');
});
let previewRevision=0;
const openQaReport=act(async id=>{
    const revision=++previewRevision;
    const dialog=$('reportPreview'),body=$('reportPreviewBody');
    if(!dialog)return;
    if(!dialog.open)dialog.showModal();
    body.innerHTML='<h2 id="reportPreviewTitle">Loading report</h2>';
    const detail=await api('admin/report-center/'+id);
    const {summary:r,report,job}=detail;
    if(revision!==previewRevision||!dialog.open||!body.isConnected)return;
    body.innerHTML=`<h2 id="reportPreviewTitle">${esc(detail.custom_name||r.title)}</h2>
    <p>#${id} · ${esc(statusText(r.outcome))} · ${esc(asDate(detail.created))}</p>
    <dl class="report-metadata">${Object.entries({
        Framework:reportState.data?.labels[r.framework]||r.framework,Version:report.framework_version,Metric:r.metric,
        Dataset:r.dataset,Environment:asReportLabel('execution',r.execution),Provider:r.provider,Model:r.model,
        'Embedding model':report.embedding_model,Score:r.score==null?'':reportScore(r.score),Duration:reportDuration(r.duration),
        'Case counts':r.passed+' passed · '+r.failed+' failed · '+r.controls+' negative controls ('+r.controls_failed+' failed)',
        Attempts:job?.attempts??report.attempt,Status:job?.state,Error:job?.error
    }).filter(([,value])=>value!=null&&value!=='').map(([key,value])=>`<div><dt>${esc(key)}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>
    ${/^\d+$/.test(r.execution_id)?`<p><a href="https://github.com/GirishmaSajjarao/Shopora/actions/runs/${r.execution_id}">GitHub execution run</a></p>`:''}
    ${report.definition?`<p>${esc(report.definition)}</p>`:''}
    <div class="report-toolbar">${reportFormats.map(fmt=>`<button class="secondary" onclick="downloadReport(${id},'${fmt}')">${fmt==='xlsx'?'Excel':fmt.toUpperCase()}</button>`).join('')}</div>
    <form class="report-filters" id="reportAnnotations">
      <label>Display name <input name="name" maxlength="100" value="${esc(detail.custom_name)}"></label>
      <label>Tags, separated by commas <input name="tags" maxlength="264" value="${esc(detail.tags.join(', '))}"></label>
      <label><input type="checkbox" name="favorite" ${detail.favorite?'checked':''}> Favorite</label>
      <label><input type="checkbox" name="archived" ${detail.archived?'checked':''}> Archived</label>
      <button>Save report settings</button><span id="reportAnnotationStatus" role="status"></span>
    </form>
    <h3>Case results</h3><div class="tablewrap" tabindex="0" aria-label="Report case results">
      <table><thead><tr><th>Test case</th><th>Metric</th><th>Outcome</th><th>Latency</th><th>Evidence</th></tr></thead>
      <tbody>${reportRows({data:report},'','','')}</tbody></table></div>`;
    $('reportAnnotations').addEventListener('submit',act(async event=>{
        event.preventDefault();
        const form=event.target;
        await api('admin/report-center/'+id,'PUT',{name:form.elements.name.value,
            tags:form.elements.tags.value.split(',').map(x=>x.trim()).filter(Boolean),
            favorite:form.elements.favorite.checked,archived:form.elements.archived.checked});
        if($('reportAnnotationStatus'))$('reportAnnotationStatus').textContent='Report settings saved.';
        await loadReportCenter();
    }));
});
const compareReports=act(async()=>{
    const dialog=$('reportComparison'),body=$('reportComparisonBody');
    dialog.showModal();
    body.innerHTML='<h2 id="reportComparisonTitle">Loading comparison</h2>';
    const data=await api('admin/report-center/compare','POST',{ids:[...reportState.selected]});
    body.innerHTML=`<h2 id="reportComparisonTitle">Compare evaluation reports</h2>
      <p>${data.compatible?'Comparable execution configurations.':'Configuration or case evidence differs. Deltas are hidden.'}</p>
      ${data.score_difference==null?'':`<p>Score change, newest minus oldest: ${esc(reportScore(data.score_difference))}</p>`}
      ${data.duration_difference==null?'':`<p>Duration change: ${esc(reportDuration(data.duration_difference))}</p>`}
      <div class="tablewrap"><table><thead><tr><th>Report</th><th>Configuration</th><th>Results</th><th>Duration</th></tr></thead>
      <tbody>${data.reports.map(row=>`<tr><td>#${row.id} · ${esc(row.custom_name||row.title)}</td>
        <td>${esc([row.metric,row.dataset,row.model,asReportLabel('execution',row.execution)].filter(Boolean).join(' · '))}</td>
        <td>${row.passed} passed · ${row.failed} failed · ${row.controls} negative controls
        ${row.score==null?'':`<meter min="0" max="1" value="${row.score}"></meter> ${esc(reportScore(row.score))}`}</td>
        <td>${esc(reportDuration(row.duration))}</td></tr>`).join('')}</tbody></table></div>
      ${data.reports.map(row=>`<details><summary>Evidence for report #${row.id}</summary>${row.checks.map(check=>
        `<p><strong>${esc(check.name)}</strong>${check.expected_pass===false?' · Negative control':''}
        ${check.threshold==null?'':' · Threshold '+esc(check.threshold)}${check.reason?' · '+esc(check.reason):''}</p>`).join('')}</details>`).join('')}`;
});
function renderReportAnalytics(data){
    const meters=(heading,rows,key,label,format=String)=>{
        const maximum=Math.max(1,...rows.map(row=>Number(row[key]||0)));
        return `<section class="card"><h3>${heading}</h3>${rows.length?`<ul class="report-meters">${rows.map(row=>`<li><span>${esc(label(row))}</span>
            <meter min="0" max="${maximum}" value="${Number(row[key]||0)}" aria-label="${esc(label(row))}"></meter>
            <strong>${esc(format(row[key]))}</strong></li>`).join('')}</ul>`:'<p>No matching data.</p>'}</section>`;
    };
    const totals=(rows,key)=>Object.entries(rows.reduce((acc,row)=>{acc[row[key]||'unrecorded']=(acc[row[key]||'unrecorded']||0)+row.count;return acc;},Object.create(null)))
        .map(([label,count])=>({label,count}));
    const completed=data.cloud.find(row=>row.state==='completed')?.count||0;
    const terminal=data.cloud.filter(row=>['completed','failed','timed_out'].includes(row.state))
        .reduce((total,row)=>total+row.count,0);
    $('reportAnalytics').innerHTML=`<div class="report-cards">
      ${meters('Runs by date',data.timeline,'count',row=>row.day)}
      ${meters('Average duration by date',data.timeline.filter(row=>row.duration!=null),'duration',row=>row.day,reportDuration)}
      ${meters('Case outcomes',[{label:'Passed',count:data.timeline.reduce((a,b)=>a+Number(b.passed||0),0)},
        {label:'Failed',count:data.timeline.reduce((a,b)=>a+Number(b.failed||0),0)}],'count',row=>row.label)}
      ${meters('Frameworks',totals(data.distribution,'framework'),'count',row=>reportState.data.labels[row.label]||row.label)}
      ${meters('Execution environments',totals(data.distribution,'execution'),'count',row=>asReportLabel('execution',row.label))}
      ${meters('Comparable score trend',data.trend,'score',row=>'#'+row.rid,reportScore)}
      ${meters('Cloud success rate',terminal?[{label:'Completed among completed, failed and timed out',rate:100*completed/terminal}]:[],'rate',row=>row.label,value=>value.toFixed(1)+'%')}
      ${meters('Cloud job states · all time',data.cloud,'count',row=>row.state)}
      ${meters('Cloud retries · all time',data.cloud,'retries',row=>row.state)}
      ${meters('Average queue wait · all time',data.cloud.filter(row=>row.queue_seconds!=null),'queue_seconds',
        row=>row.state,value=>Math.round(value)+' s')}
    </div><p>Comparable score trends require matching framework, metric, dataset, model, execution type and environment.</p>`;
}
