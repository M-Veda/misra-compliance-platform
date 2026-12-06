import { useState } from 'react';
import { Download, ArrowRight, Layers3, ShieldCheck, CircleAlert, CheckCheck, FileCode2 } from 'lucide-react';
import { violationStableKey } from '../types';
import { useAppContext } from '../context/AppContext';

export default function Reports() {
  const {analysisResult,workingCode,allViolations,decisions,isFolderMode,folderName,fileList,setActiveTab,setActiveFileIndex,setSelectedViolation}=useAppContext();
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState<string|null>(null);
  const [scope,setScope]=useState('');
  const downloadZipArchive = async () => {
    if (!analysisResult) return;
    setLoading(true);
    setError(null);
    try {
      const payloadFiles = isFolderMode ? fileList.map(f=>({file_name:f.file_name,corrected_code:f.working_code})) :
        [{file_name:analysisResult.file_name, corrected_code:workingCode}];
      const res = await fetch('http://localhost:8000/api/download-zip', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          folder_name: folderName || 'Project',
          files: payloadFiles,
        }),
      });

      if (!res.ok) throw new Error('Failed to package ZIP archive.');

      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${(folderName || 'Project').replace(/\s+/g, '_')}_fixed.zip`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err: any) {
      setError(err.message || 'Error downloading ZIP archive.');
    } finally {
      setLoading(false);
    }
  };


  if (!analysisResult) return <section className="review-empty"><Layers3/><h2>Compliance Reports</h2><p>Analyze a C file to see its review summary.</p><button onClick={()=>setActiveTab('analysis')}>Open Analysis Engine</button></section>;
  const files=isFolderMode ? fileList : [{file_name:analysisResult.file_name,all_violations:allViolations,violations:analysisResult.violations,decisions,analysis_complete:analysisResult.analysis_complete}];
  const scoped=files.some(f=>f.file_name===scope)?files.filter(f=>f.file_name===scope):files;
  const baseline=scoped.flatMap(f=>f.all_violations);
  const current=scoped.flatMap(f=>f.violations);
  const outcomes=scoped.flatMap(f=>Object.values(f.decisions));

  const categories=[...new Set([...baseline,...current].map(v=>v.category))].sort();
  const complete=scoped.every(f=>f.analysis_complete);
  const resolved=Math.max(0,baseline.length-current.length);
  const percent=baseline.length?Math.round(resolved/baseline.length*100):0;
  const required=baseline.filter(v=>v.severity==='Required').length;
  const requiredPercent=baseline.length?(required/baseline.length)*100:0;
  const rules=[...new Set([...baseline,...current].map(v=>v.rule_number))].sort((a,b)=>a.localeCompare(b,undefined,{numeric:true}));
  const reviewRemaining=()=>{
    const file=scoped.find(f=>f.violations.length);
    if(!file)return;
    if(isFolderMode)setActiveFileIndex(fileList.findIndex(f=>f.file_name===file.file_name));
    setSelectedViolation(file.violations[0]);
    setActiveTab('violations');
  };
  return <main className="review-summary summary-redesign">
    <header>
      <div><span className="summary-eyebrow">Review overview</span><h1>Compliance Reports</h1><p>{scope || folderName || analysisResult.file_name} · {scoped.length} source {scoped.length===1?'file':'files'}</p></div>
      <div className="summary-header-actions">
        {isFolderMode && <select aria-label="Summary scope" value={scope} onChange={e=>setScope(e.target.value)}><option value="">All files</option>{files.map(f=><option key={f.file_name}>{f.file_name}</option>)}</select>}
        <button disabled={loading} onClick={downloadZipArchive}><Download size={16}/>{loading?'Packaging…':'Download Source ZIP'}</button>
      </div>
    </header>
    {error && <p role="alert">{error}</p>}
    <section className="summary-hero">
      <div className="progress-orbit" role="img" aria-label={complete?percent+' percent of initial findings resolved':'Resolution percentage unavailable'} style={{background:complete?'conic-gradient(#54d9b5 '+percent+'%, #27364c 0)':'#27364c'}}>
        <div><strong>{complete?percent+'%':'—'}</strong><span>resolved</span></div>
      </div>
      <div className="summary-hero-copy">
        <span className="summary-status"><ShieldCheck size={15}/>{complete?'Analysis complete':'Analysis incomplete'}</span>
        <h2>{!complete?'Review the analysis limitations':current.length?current.length+' findings need attention':baseline.length?'All detected findings resolved':'No findings detected'}</h2>
        <p>{complete?resolved+' of '+baseline.length+' initial findings resolved across the implemented checks.':'Counts reflect the findings available so far.'}</p>
        <p className="summary-scope-note">10 implemented MISRA C:2012 checks</p>
      </div>
      <button className="summary-primary" disabled={!current.length} onClick={reviewRemaining}>Review remaining <ArrowRight size={16}/></button>
    </section>
    <div className="summary-kpis">
      {[[Layers3,'Detected',baseline.length,'Initial analysis'],[CircleAlert,'Remaining',current.length,'In the working source'],[CheckCheck,'Accepted',outcomes.filter(d=>d==='Accept').length,'Verified automatic fixes'],[FileCode2,'Manually fixed',outcomes.filter(d=>d==='Manual').length,'Verified manual edits']].map(([Icon,name,n,note])=>{
        const MetricIcon=Icon as typeof Layers3;
        return <article key={String(name)}><div className="metric-label"><span>{String(name)}</span><MetricIcon size={17}/></div><strong>{String(n)}</strong><small>{String(note)}</small></article>;
      })}
    </div>
    <div className="summary-columns">
      <section className="category-panel"><h2>Findings by category</h2><p className="panel-description">Initial findings and unresolved items</p>
        <div className="bar-legend"><span><i className="initial-dot"/>Detected</span><span><i className="remaining-dot"/>Remaining</span></div>
        {categories.map(category=>{
          const total=baseline.filter(v=>v.category===category).length;
          const remaining=current.filter(v=>v.category===category).length;
          const max=Math.max(1,...categories.map(c=>baseline.filter(v=>v.category===c).length),...categories.map(c=>current.filter(v=>v.category===c).length));
          return <div className="category-bar-row" key={category}><div><span>{category}</span><span><b>{remaining}</b> / {total}</span></div><div className="category-track"><div className="initial-bar" style={{width:Math.max(total,remaining)/max*100+'%'}}/><div className="remaining-bar" style={{width:remaining/max*100+'%'}}/></div></div>;
        })}
        {!categories.length && <p>No findings recorded.</p>}
      </section>
      <section className="severity-panel"><h2>Detected by severity</h2><p className="panel-description">Distribution of the initial findings</p>
        <div className="severity-layout">
          <div className="severity-ring" role="img" aria-label={['Required','Advisory'].map(k=>k+' '+baseline.filter(v=>v.severity===k).length).join(', ')} style={{background:baseline.length?'conic-gradient(#f3c579 0 '+requiredPercent+'%, #a69afa '+requiredPercent+'% 100%)':'#334258'}}><div><strong>{baseline.length}</strong><span>detected</span></div></div>
          <div>{['Required','Advisory'].map((k,i)=><div className="count-row" key={k}><span><i style={{background:['#f3c579','#a69afa'][i]}}/>{k}</span><b>{baseline.filter(v=>v.severity===k).length}</b></div>)}</div>
        </div>
      </section>
      <section><h2>Review decisions</h2><p className="panel-description">Skipped and rejected findings remain visible until resolved.</p>
        {(['Accept','Reject','Skip','Manual'] as const).map((d,i)=><div className="count-row" key={d}><span>{['Accepted','Rejected','Skipped','Manually fixed'][i]}</span><b>{outcomes.filter(x=>x===d).length}</b></div>)}
        <div className="count-row"><span>Awaiting review</span><b>{scoped.reduce((n,f)=>n+f.violations.filter(v=>!f.decisions[violationStableKey(v)]).length,0)}</b></div>
      </section>
      <section><h2>Rule breakdown</h2><div className="rule-table-scroll"><table><thead><tr><th>Rule</th><th>Detected</th><th>Remaining</th></tr></thead><tbody>{rules.map(rule=><tr key={rule}><td><span className="rule-number">{rule}</span></td><td>{baseline.filter(v=>v.rule_number===rule).length}</td><td>{current.filter(v=>v.rule_number===rule).length}</td></tr>)}</tbody></table></div>{!rules.length && <p>No rule findings.</p>}</section>
    </div>
    <footer className="summary-footer"><div><FileCode2 size={18}/><span>Your working source is ready to inspect{isFolderMode?' · ZIP includes all uploaded files':''}.</span></div><button onClick={()=>setActiveTab('generated-code')}>View generated code <ArrowRight size={15}/></button></footer>
  </main>;
}
