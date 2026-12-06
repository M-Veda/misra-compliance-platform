import CodeChat from './CodeChat';
import { useState, useMemo, useEffect, useRef, useCallback } from 'react';
import {
  Code, Check, X, SkipForward, MessageSquare, Terminal, Loader2,
  RefreshCw, Search, Edit3, ChevronDown, Zap, Folder, ArrowRight, AlertCircle
} from 'lucide-react';
import { DiffEditor } from '@monaco-editor/react';
import { motion, AnimatePresence } from 'framer-motion';
import { useAppContext } from '../context/AppContext';
import type { RuleViolation } from '../types';
import type { editor } from 'monaco-editor';
import { violationStableKey } from '../types';
import BulkActionModal from './BulkActionModal';
import type { BulkDecision, BulkSeverityFilter, BulkPhase, BulkSummary } from './BulkActionModal';

// ─── helpers ────────────────────────────────────────────────────────────────

const SEVERITY_COLORS: Record<string, string> = {
  Mandatory: 'bg-red-500/20 text-red-400',
  Required:  'bg-amber-500/20 text-amber-400',
  Advisory:  'bg-blue-500/20 text-blue-400',
};

type BulkItem = { decision: BulkDecision; severity: BulkSeverityFilter; label: string };

// ─── Toast ────────────────────────────────────────────────────────────────────

interface ToastProps { message: string; onDone: () => void }

const Toast = ({ message, onDone }: ToastProps) => {
  useEffect(() => {
    const t = setTimeout(onDone, 3000);
    return () => clearTimeout(t);
  }, [onDone]);
  return (
    <AnimatePresence>
      <motion.div
        key="toast"
        initial={{ opacity: 0, y: 40, scale: 0.95 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        exit={{ opacity: 0, y: 40, scale: 0.95 }}
        className="fixed bottom-6 left-1/2 -translate-x-1/2 z-[60] px-6 py-3 rounded-xl bg-slate-800 border border-slate-600 text-white text-sm font-semibold shadow-2xl shadow-black/40 flex items-center gap-2"
      >
        <Zap className="w-4 h-4 text-violet-400" />
        {message}
      </motion.div>
    </AnimatePresence>
  );
};

// ─── Component ────────────────────────────────────────────────────────────────

const Violations = () => {
  const {
    analysisResult,
    setAnalysisResult,
    workingCode,
    originalCode,
    decisions,
    setDecision,
    updateDecisions,
    manualCodes,
    setManualCode,
    selectedViolation,
    setSelectedViolation,
    isFolderMode,
    folderName,
    fileList,
    activeFileIndex,
    setActiveFileIndex,

    getAnalysisMetrics,
  } = useAppContext();

  type DecisionMap = Record<string, 'Accept' | 'Reject' | 'Skip' | 'Manual'>;

  const [patchedCode,          setPatchedCode]          = useState<string>('');
  const [canAutopatch,         setCanAutopatch]          = useState<boolean | null>(null);
  const [noPatchReason,        setNoPatchReason]         = useState<string>('');
  const [loadingPatch,         setLoadingPatch]          = useState(false);
  const [assistantOpen,setAssistantOpen]=useState(false);
  const [explanation,          setExplanation]           = useState<string>('');
  const [structuredAiData,     setStructuredAiData]      = useState<any>(null);
  const [loadingExplanation,   setLoadingExplanation]    = useState(false);
  const [reanalyzing,          setReanalyzing]           = useState(false);
  const [manualMode,           setManualMode]            = useState(false);
  const [manualInput,          setManualInput]           = useState('');
  const [manualReviewKeys,     setManualReviewKeys]      = useState<Set<string>>(new Set());

  // Search & Filter
  const [searchTerm,     setSearchTerm]     = useState('');
  const [severityFilter, setSeverityFilter] = useState<string>('All');

  // Bulk Actions
  const [bulkMenuOpen, setBulkMenuOpen] = useState(false);
  const bulkMenuRef = useRef<HTMLDivElement>(null);

  // Bulk modal state
  const [bulkPhase,         setBulkPhase]         = useState<BulkPhase>('idle');
  const [bulkDecision,      setBulkDecision]       = useState<BulkDecision>('Accept');
  const [bulkSeverityFilter,setBulkSeverityFilter] = useState<BulkSeverityFilter>('All');
  const [bulkTargetCount,   setBulkTargetCount]    = useState(0);
  const [bulkCurrentIndex,  setBulkCurrentIndex]   = useState(0);
  const [bulkSummary,       setBulkSummary]        = useState<BulkSummary | null>(null);

  // Toast
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const [diff, setDiff] = useState<editor.IStandaloneDiffEditor | null>(null);
  const alive = useRef(false);
  const inFlight = useRef(false);
  const [applying, setApplying] = useState(false);
  useEffect(() => { alive.current = true; return () => {alive.current = false}; }, []);
  useEffect(() => {
    if (!diff || !selectedViolation || manualMode) return;
    const pane = diff.getOriginalEditor();
    const decorations = pane.createDecorationsCollection();
    const navigate = () => {
      const model = pane.getModel();
      const line = selectedViolation.line;
      if (!model || line > model.getLineCount()) return;
      // pycparser counts code points and Monaco counts UTF-16 code units.
      const column = Array.from(model.getLineContent(line)).slice(0,selectedViolation.column-1).join('').length+1;
      pane.setPosition({lineNumber:line,column});
      pane.revealLineInCenter(line);
      decorations.set([{range:{startLineNumber:line,endLineNumber:line,startColumn:column,endColumn:column},
        options:{isWholeLine:true,className:'misra-selected-line',linesDecorationsClassName:'misra-gutter'}}]);
    };
    navigate();
    const listener = diff.onDidUpdateDiff(navigate);
    const models = pane.onDidChangeModel(navigate);
    return () => {listener.dispose(); models.dispose(); decorations.clear()};
  }, [diff, selectedViolation, manualMode]);

  // Close bulk menu on outside click
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (bulkMenuRef.current && !bulkMenuRef.current.contains(e.target as Node)) {
        setBulkMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const sharedSymbols = useMemo(()=>{
    const peers=fileList.filter(f=>f.file_name!==analysisResult?.file_name);
    return (analysisResult?.violations ?? []).filter(v=>v.rule_number==='8.7')
      .map(v=>v.message.match(/Global variable '(\w+)'/)?.[1])
      .filter((name):name is string=>!!name && peers.some(f=>new RegExp('\\b'+name+'\\b').test(f.working_code)));
  },[fileList,analysisResult?.file_name,analysisResult?.violations]);
  const sharedKey=JSON.stringify(sharedSymbols);
  const lineage=analysisResult?.receipts?.at(-1);
  useEffect(() => {
    const abort = new AbortController();
    setExplanation(''); setStructuredAiData(null); setManualMode(false);
    setCanAutopatch(false); setPatchedCode(workingCode); setNoPatchReason('');
    if (!selectedViolation) {setLoadingPatch(false); return;}
    setLoadingPatch(true);
    fetch('http://localhost:8000/api/preview-patch',{
      method:'POST', headers:{'Content-Type':'application/json'}, signal:abort.signal,
      body:JSON.stringify({source_code:workingCode,violation:selectedViolation,lineage,external_symbols:JSON.parse(sharedKey),decision:'Accept'})
    }).then(async response => {
      const data=await response.json();
      if (!response.ok) throw new Error(data.detail || 'Preview failed');
      if (abort.signal.aborted) return;
      setPatchedCode(data.modified_code); setCanAutopatch(data.can_autopatch);
      setNoPatchReason(data.no_patch_reason);
    }).catch(error => {if (!abort.signal.aborted) setNoPatchReason(String(error))})
      .finally(() => {if (!abort.signal.aborted) setLoadingPatch(false)});
    return () => abort.abort();
  }, [selectedViolation,workingCode,lineage,sharedKey]);

  const aiSelection = useRef(selectedViolation);
  aiSelection.current = selectedViolation;
  const aiBackdropRef = useRef<HTMLDivElement>(null);

  // ── Dismiss Ask AI modal on Escape key ──────────────────────────────────────
  useEffect(() => {
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && explanation) {
        setExplanation('');
      }
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [explanation]);

  // ── Ask AI ──────────────────────────────────────────────────────────────────
  const handleAskAI = async () => {
    if (!selectedViolation || !analysisResult) return;
    setLoadingExplanation(true);
    setStructuredAiData(null);
    try {
      const response = await fetch('http://localhost:8000/api/explain', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_code: workingCode || analysisResult.source_code,
          violation: selectedViolation, lineage,
        }),
      });
      const data = await response.json();
      if (!alive.current || aiSelection.current !== selectedViolation) return;
      if (!response.ok) throw new Error(data.detail || 'AI unavailable');
      setExplanation(data.explanation);
      setStructuredAiData(data.structured);

    } catch (err) {
      if (alive.current && aiSelection.current === selectedViolation) setExplanation(String(err));
    } finally {
      setLoadingExplanation(false);
    }
  };

  // ── Helper to start manual fix workflow pre-filled with suggested fix ───────
  const startManualFix = () => {
    if (!selectedViolation || !analysisResult) return;
    const currentWorking = workingCode || analysisResult.source_code;
    setManualInput(manualCodes[violationStableKey(selectedViolation)] ?? (canAutopatch ? patchedCode : currentWorking));
    setManualMode(true);
  };

  const applyApproved = async (path: string, payload: object, decision: 'Manual'|'Accept') => {
    if (!analysisResult || inFlight.current) return;
    inFlight.current = true;
    setApplying(true);
    try {
      const response = await fetch('http://localhost:8000/api/'+path,{
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...payload,lineage,external_symbols:sharedSymbols})});
      const data = await response.json();
      if (!alive.current) return;
      if (!response.ok || !data.success || !data.analysis) throw new Error(data.detail || data.error || 'Verification failed.');
      const batch: DecisionMap = Object.fromEntries(data.applied_ids.map((id:string) => [id,decision]));
      updateDecisions(batch);
      setAnalysisResult({...analysisResult,...data.analysis, receipts:[...(analysisResult.receipts ?? []),data.receipt],
                        failed_attempts:analysisResult.failed_attempts ?? 0});
      setManualMode(false);
      setSelectedViolation(data.analysis.violations.find((v:RuleViolation) => !decisions[violationStableKey(v)]) ?? data.analysis.violations[0] ?? null);
      return data;
    } catch (error) {
      if (alive.current) {
        setAnalysisResult({...analysisResult,failed_attempts:(analysisResult.failed_attempts ?? 0)+1});
        setToastMessage(String(error));
      }
    } finally {
      inFlight.current=false;
      if (alive.current) setApplying(false);
    }
  };

  const handleDecision = async (decision:'Accept'|'Reject'|'Skip'|'Manual') => {
    if (!selectedViolation || !analysisResult || inFlight.current) return;
    const key=violationStableKey(selectedViolation);
    if (decision==='Reject' || decision==='Skip') {
      setDecision(key,decision);
      setSelectedViolation(analysisResult.violations.find(v => v!==selectedViolation && !decisions[violationStableKey(v)]) ?? null);
      return;
    }
    await applyApproved('apply-patch',{source_code:workingCode,violation:selectedViolation,decision,
      manual_code:decision==='Manual'?manualInput:undefined},decision);
  };

  const handleReAnalyze=async () => {
    if (!analysisResult || inFlight.current) return;
    setReanalyzing(true);
    try {
      const response=await fetch('http://localhost:8000/api/verify',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({source_code:workingCode,original_code:originalCode,lineage,file_name:analysisResult.file_name})});
      const data=await response.json();
      if(!response.ok) throw new Error(data.detail || 'Verification unavailable.');
      if(!alive.current) return;
      setAnalysisResult({...analysisResult,...data.final});
      setSearchTerm(''); setSeverityFilter('All');
      setSelectedViolation(data.final.violations[0] ?? null);
      setToastMessage(data.verified ? 'Verified working source: '+data.final.violations.length+' findings.' : 'INCOMPLETE analysis.');
    } catch(error) {setToastMessage(String(error))} finally {setReanalyzing(false)}
  };

  const executeBulkActionParams = async (dec: BulkDecision, severity: BulkSeverityFilter) => {
    if (!analysisResult || inFlight.current) return;
    const targets=analysisResult.violations.filter(v=>!decisions[violationStableKey(v)] && (severity==='All'||severity===v.severity));
    setBulkPhase('progress');
    if(dec==='Accept'){
      const data=await applyApproved('apply-patches',{source_code:workingCode,violations:targets},'Accept');
      if(!alive.current)return;
      setManualReviewKeys(new Set((data?.analysis?.violations ?? []).filter((v:RuleViolation)=>!v.patch_preview?.can_autopatch).map(violationStableKey)));
      setBulkSummary({totalBefore:targets.length,count:data?.ops_applied ?? 0,skipped:data?.ops_rejected_overlap ?? 0,failed:data?0:targets.length,
        manualReviewRequired:data?.ops_rejected_validation ?? 0, finalRemaining:data?.analysis?.violations.length ?? analysisResult.violations.length,
        complianceScore:data?.analysis?.compliance_score ?? analysisResult.compliance_score,
        reason:data?.conflicts?.join(' / '),error:data?undefined:'No verified changes were applied.'});
    }else{
      updateDecisions(Object.fromEntries(targets.map(v=>[violationStableKey(v),dec])));
      setSelectedViolation(null);
      setBulkSummary({count:targets.length,skipped:0,failed:0,complianceScore:analysisResult.compliance_score});
    }
    setBulkCurrentIndex(targets.length);
    setBulkPhase('summary');
  };
  const handleBulkMenuSelect = (item: BulkItem) => {
    if (!analysisResult) return;
    setBulkMenuOpen(false);

    const targets = analysisResult.violations.filter(v =>
      !decisions[violationStableKey(v)] &&
      (item.severity === 'All' || v.severity === item.severity)
    );

    if (targets.length === 0) {
      setToastMessage(`No undecided ${item.severity === 'All' ? '' : item.severity + ' '}violations to ${item.decision.toLowerCase()}.`);
      return;
    }

    setBulkDecision(item.decision);
    setBulkSeverityFilter(item.severity);
    setBulkTargetCount(targets.length);
    setBulkCurrentIndex(0);
    setBulkSummary(null);

    setBulkPhase('confirm');
  };

  const handleBulkConfirm = () => executeBulkActionParams(bulkDecision, bulkSeverityFilter);
  const handleBulkCancel  = useCallback(() => setBulkPhase('idle'), []);
  const handleBulkClose = () => setBulkPhase('idle');

  if (!analysisResult) {
    return (
      <div className="h-full flex items-center justify-center text-slate-500 flex-col gap-4">
        <Terminal className="w-12 h-12 text-slate-700" />
        <p>No analysis result found. Please go to the Analysis tab and upload a file.</p>
      </div>
    );
  }

  const currentWorking = workingCode || analysisResult.source_code;
  const metrics = getAnalysisMetrics();

  // Dynamic Bulk Action groups — only render categories that exist in active violations
  const dynamicBulkGroups = (() => {
    if (!analysisResult) return [];
    const active = analysisResult.violations.filter(v => !decisions[violationStableKey(v)]);
    if (active.length === 0) return [];

    const counts = {
      All: active.length,
      Mandatory: active.filter(v => v.severity === 'Mandatory').length,
      Required:  active.filter(v => v.severity === 'Required').length,
      Advisory:  active.filter(v => v.severity === 'Advisory').length,
    };

    const categories: { severity: BulkSeverityFilter; label: string }[] = [
      { severity: 'All', label: `All Violations (${counts.All})` }
    ];
    if (counts.Mandatory > 0) categories.push({ severity: 'Mandatory', label: `Mandatory (${counts.Mandatory})` });
    if (counts.Required > 0)  categories.push({ severity: 'Required', label: `Required (${counts.Required})` });
    if (counts.Advisory > 0)  categories.push({ severity: 'Advisory', label: `Advisory (${counts.Advisory})` });

    return [
      {
        group: 'Accept', color: 'text-emerald-400',
        items: categories.map(c => ({ decision: 'Accept' as BulkDecision, severity: c.severity, label: c.label }))
      },
      {
        group: 'Reject', color: 'text-red-400',
        items: categories.map(c => ({ decision: 'Reject' as BulkDecision, severity: c.severity, label: c.label }))
      },
      {
        group: 'Skip', color: 'text-slate-400',
        items: categories.map(c => ({ decision: 'Skip' as BulkDecision, severity: c.severity, label: c.label }))
      },
    ];
  })();

  const filteredViolations = analysisResult.violations.filter(v => {
    const matchesSearch   = v.rule_number.toLowerCase().includes(searchTerm.toLowerCase()) ||
                            v.rule_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
                            v.message.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesSeverity = severityFilter === 'All' || v.severity === severityFilter;
    return matchesSearch && matchesSeverity;
  });

  const selectedIndex=filteredViolations.findIndex(v=>v.stable_id===selectedViolation?.stable_id);
  const moveFinding=(step:number)=>setSelectedViolation(filteredViolations[((selectedIndex<0?0:selectedIndex+step)+filteredViolations.length)%filteredViolations.length]);
  const acceptEnabled = (
    !!selectedViolation &&
    canAutopatch && !applying && analysisResult.analysis_complete && !loadingPatch &&
    patchedCode !== '' &&
    patchedCode !== currentWorking
  );

  return (
    <>
      {/* Bulk Action Modal */}
      <BulkActionModal
        phase={bulkPhase}
        decision={bulkDecision}
        severityFilter={bulkSeverityFilter}
        totalCount={bulkTargetCount}
        currentIndex={bulkCurrentIndex}
        summary={bulkSummary}
        onConfirm={handleBulkConfirm}
        onCancel={handleBulkCancel}
        onClose={handleBulkClose}
      />

      <CodeChat key={analysisResult.file_name+'|'+workingCode} open={assistantOpen} close={()=>setAssistantOpen(false)} file={analysisResult.file_name} source={workingCode} findings={analysisResult.violations} rule={selectedViolation?.rule_number} proposed={manualMode?manualInput:patchedCode}/>
      {/* Toast */}
      {toastMessage && <Toast message={toastMessage} onDone={() => setToastMessage(null)} />}

      <div className="h-full flex flex-col gap-6 p-2">
        {/* Folder file selector */}
        {isFolderMode && (
          <div className="flex items-center gap-3 bg-slate-800/90 px-4 py-3 rounded-xl border border-slate-700/80 shadow-md">
            <Folder className="w-5 h-5 text-sky-400 flex-shrink-0" />
            <span className="text-sm font-bold text-white">Active File ({folderName}):</span>
            <select
              disabled={applying} value={activeFileIndex}
              onChange={(e) => { setActiveFileIndex(Number(e.target.value)); setSelectedViolation(null); }}
              className="bg-slate-900 text-sm font-mono font-semibold text-white px-3 py-1.5 rounded-lg border border-slate-700 focus:outline-none focus:border-violet-500 cursor-pointer"
            >
              {fileList.map((file, idx) => (
                <option key={idx} value={idx}>
                  {file.file_name} ({file.violations.length} remaining)
                </option>
              ))}
            </select>
            <span className="text-xs text-slate-400 ml-auto font-mono">
              Rules without findings: <span className="font-bold text-emerald-400">{analysisResult.analysis_complete ? analysisResult.compliance_score+"%" : "Incomplete"}</span>
            </span>
          </div>
        )}

        {analysisResult.analysis_complete === false && <p role="status" className="text-amber-300">INCOMPLETE — {analysisResult.error || [...(analysisResult.limitations ?? []),...Object.values(analysisResult.rule_failures ?? {})].join(' ')}</p>}
        {/* Header row */}
        <div className="flex justify-between items-end">
          <div>
            <h2 className="text-3xl font-bold tracking-tight text-white mb-1">Violations Review</h2>
            <p className="text-slate-400">Review deterministic findings and proposed source changes.</p>
          </div>
          <div className="flex items-center gap-3 text-xs text-slate-400">
            <span className="text-emerald-400 font-semibold">{metrics.accepted} Accepted</span>
            <span className="text-red-400 font-semibold">{metrics.rejected} Rejected</span>
            <span className="text-slate-400 font-semibold">{metrics.skipped} Skipped</span>
            <span className="text-amber-400 font-semibold">{metrics.manual} Manual</span>
            <span className="text-slate-500 font-semibold">{metrics.remaining} Remaining</span>

            {/* Bulk Actions */}
            <div className="relative ml-2" ref={bulkMenuRef}>
              <button
                disabled={applying || reanalyzing} onClick={() => setBulkMenuOpen(prev => !prev)}
                className="flex items-center gap-2 px-4 py-2 bg-slate-700 hover:bg-slate-600 text-white rounded-lg transition-colors text-sm font-medium"
              >
                <Zap className="w-4 h-4 text-violet-400" />
                Bulk Actions
                <ChevronDown className={`w-4 h-4 transition-transform duration-200 ${bulkMenuOpen ? 'rotate-180' : ''}`} />
              </button>
              <AnimatePresence>
                {bulkMenuOpen && (
                  <motion.div
                    key="bulk-menu"
                    initial={{ opacity: 0, scale: 0.95, y: -8 }}
                    animate={{ opacity: 1, scale: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.95, y: -8 }}
                    transition={{ duration: 0.15 }}
                    className="absolute right-0 top-full mt-2 w-56 rounded-xl bg-slate-800 border border-slate-700/80 shadow-2xl shadow-black/40 z-30 overflow-hidden"
                  >
                    {dynamicBulkGroups.length === 0 ? (
                      <div className="px-4 py-3 text-xs text-slate-400 text-center">
                        No undecided violations remaining
                      </div>
                    ) : (
                      dynamicBulkGroups.map((group, gi) => (
                        <div key={group.group}>
                          {gi > 0 && <div className="h-px bg-slate-700/60 mx-2" />}
                          <div className={`px-3 py-2 text-[11px] font-bold uppercase tracking-widest ${group.color}`}>
                            {group.group}
                          </div>
                          {group.items.map(item => (
                            <button
                              key={`${item.decision}-${item.severity}`}
                              onClick={() => handleBulkMenuSelect(item)}
                              className="w-full text-left px-4 py-2 text-sm text-slate-300 hover:bg-slate-700 hover:text-white transition-colors flex items-center gap-2"
                            >
                              <span className="text-slate-500">›</span>
                              {item.label}
                            </button>
                          ))}
                        </div>
                      ))
                    )}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            <button className="rounded-lg px-3 py-2 bg-slate-700" onClick={()=>setAssistantOpen(true)}>Ask about code</button>
            {/* Re-analyze */}
            <button
              onClick={handleReAnalyze}
              disabled={reanalyzing || applying}
              className="flex items-center gap-2 px-4 py-2 bg-violet-600 hover:bg-violet-500 text-white rounded-lg transition-colors text-sm font-medium disabled:opacity-50"
            >
              <RefreshCw className={`w-4 h-4 ${reanalyzing ? 'animate-spin' : ''}`} />
              Re-analyze Code
            </button>
          </div>
        </div>

        <div className="flex-1 grid grid-cols-1 lg:grid-cols-4 gap-6 min-h-0">
          {/* Left sidebar — Violation list */}
          <div className="glass-panel flex flex-col overflow-hidden col-span-1">
            <div className="p-4 border-b border-slate-700/50 bg-slate-800/50 flex flex-col gap-3">
              <div className="flex justify-between items-center">
                <h3 className="font-bold text-white flex items-center gap-2">
                  <Terminal className="w-4 h-4 text-violet-400" />
                  Issues ({filteredViolations.length}/{analysisResult.violations.length})
                </h3>
                <div className="flex gap-1"><button aria-label="Previous finding" disabled={filteredViolations.length<2} className="px-2 rounded bg-slate-700" onClick={()=>moveFinding(-1)}>‹</button><button aria-label="Next finding" disabled={filteredViolations.length<2} className="px-2 rounded bg-slate-700" onClick={()=>moveFinding(1)}>›</button></div>
              </div>
              <div className="relative">
                <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-slate-500" />
                <input
                  type="text"
                  placeholder="Search rule or message..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="w-full bg-slate-900/60 border border-slate-700/50 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-violet-500"
                />
              </div>
              <div className="flex gap-1 overflow-x-auto text-[11px] font-semibold">
                {['All', 'Mandatory', 'Required', 'Advisory'].map((sev) => {
                  const count = sev === 'All'
                    ? analysisResult.violations.length
                    : analysisResult.violations.filter(v => v.severity === sev).length;
                  if (sev !== 'All' && count === 0) return null;
                  return (
                    <button
                      key={sev}
                      onClick={() => setSeverityFilter(sev as BulkSeverityFilter)}
                      className={`px-2 py-1 rounded transition-colors flex items-center gap-1 ${
                        severityFilter === sev
                          ? 'bg-violet-500 text-white font-bold'
                          : 'bg-slate-800 text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {sev} <span className="text-[10px] opacity-75 font-mono">({count})</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-2 space-y-2 custom-scrollbar">
              {filteredViolations.length === 0 ? (
                <div className="p-4 text-center text-slate-500 text-sm">
                  {analysisResult.violations.length === 0
                    ? (analysisResult.analysis_complete ? 'No findings in the implemented checks.' : 'Analysis incomplete.')
                    : 'No matching violations.'}
                </div>
              ) : (
                filteredViolations.map((violation, idx) => {
                  const key = violationStableKey(violation);
                  const dec = decisions[key];
                  return (
                    <div
                      key={idx}
                      onClick={() => { setSelectedViolation(violation); setManualMode(false); }}
                      className={`p-3 rounded-lg cursor-pointer transition-all border ${
                        selectedViolation === violation
                          ? 'bg-violet-500/20 border-violet-500/50'
                          : 'bg-slate-800/40 border-slate-700/50 hover:bg-slate-700/50'
                      }`}
                    >
                      <div className="flex justify-between items-start mb-1">
                        <span className="text-xs font-mono font-bold text-violet-300">Rule {violation.rule_number}</span>
                        <div className="flex items-center gap-1.5">
                          {manualReviewKeys.has(key) && (
                            <span className="text-[9px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30 flex items-center gap-1">
                              <AlertCircle className="w-2.5 h-2.5" />
                              Manual Review Required
                            </span>
                          )}
                          <span className={`text-[10px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded ${SEVERITY_COLORS[violation.severity] ?? 'bg-slate-500/20 text-slate-400'}`}>
                            {violation.severity}
                          </span>
                        </div>
                      </div>
                      <div className="text-sm font-semibold text-slate-200 line-clamp-1">{violation.rule_name}</div>
                      <div className="text-xs text-slate-400 mt-1 flex items-center gap-1">
                        <Code className="w-3 h-3" /> <span>Line {violation.line}</span>
                        {dec && <span className={`ml-auto text-[10px] font-bold ${dec === 'Accept' ? 'text-emerald-400' : dec === 'Reject' ? 'text-red-400' : dec === 'Manual' ? 'text-amber-400' : 'text-slate-400'}`}>{dec === 'Skip' ? 'Skipped · unresolved' : dec === 'Reject' ? 'Rejected · unresolved' : dec}</span>}
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>

          {/* Center — Editor & Preview */}
          <div className="lg:col-span-3 flex flex-col gap-4 min-h-0">
            <div className="flex-1 glass-panel overflow-hidden flex flex-col min-h-0">
              <div className="p-3 border-b border-slate-700/50 bg-slate-800/80 flex justify-between items-center">
                <span className="font-mono text-sm text-violet-300 flex items-center gap-2">
                  <Code className="w-4 h-4" />
                  {manualMode ? 'Manual Fix Editor (Pre-filled with Analyzer Suggestion)' : 'Patch Preview — Original vs Proposed'}
                </span>
                {selectedViolation && (
                  <span className="text-xs text-slate-400">
                    Rule {selectedViolation.rule_number} — Line {selectedViolation.line}
                  </span>
                )}
              </div>

              <div className="flex-1 bg-[#1e1e1e] relative flex flex-col min-h-[300px]">
                {loadingPatch && (
                  <div className="absolute inset-0 z-10 bg-[#1e1e1e]/80 flex items-center justify-center backdrop-blur-sm">
                    <Loader2 className="w-8 h-8 text-violet-400 animate-spin" />
                  </div>
                )}

                {selectedViolation && !manualMode ? (
                  <DiffEditor
                    keepCurrentOriginalModel
                    keepCurrentModifiedModel
                    onMount={instance => {
                      const models = instance.getModel();
                      instance.onDidDispose(() => queueMicrotask(() => {
                        models?.original.dispose();
                        models?.modified.dispose();
                      }));
                      setDiff(instance);
                    }}
                    height="100%"
                    language="c"
                    theme="vs-dark"
                    original={currentWorking}
                    modified={patchedCode || currentWorking}
                    options={{
                      minimap: { enabled: false },
                      fontSize: 14,
                      fontFamily: 'Consolas, monospace',
                      scrollBeyondLastLine: false,
                      readOnly: true,
                      renderSideBySide: true,
                      wordWrap: 'on',
                      lineNumbers: 'on',
                    }}
                  />
                ) : manualMode ? (
                  <div className="h-full flex flex-col p-4 gap-4 overflow-y-auto">
                    {/* Guidance banner showing Original -> Suggested -> Editable */}
                    <div className="p-3 bg-slate-800/90 border border-violet-500/30 rounded-xl text-xs flex flex-col gap-2">
                      <div className="flex items-center gap-2 text-violet-300 font-bold">
                        <Edit3 className="w-4 h-4 text-amber-400" />
                        Manual Fix Workflow: Original Snippet <ArrowRight className="w-3 h-3 text-slate-400" /> Analyzer Suggestion <ArrowRight className="w-3 h-3 text-slate-400" /> Your Refactoring
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-slate-300 font-mono">
                        <div className="p-2 bg-slate-900/80 rounded border border-red-500/30">
                          <span className="text-[10px] text-red-400 font-sans font-bold block mb-1">ORIGINAL CODE:</span>
                          <code>{selectedViolation?.code_snippet || 'Selected line'}</code>
                        </div>
                        <div className="p-2 bg-slate-900/80 rounded border border-emerald-500/30">
                          <span className="text-[10px] text-emerald-400 font-sans font-bold block mb-1">ANALYZER SUGGESTED FIX:</span>
                          <code>{selectedViolation?.suggested_fix || 'Automated suggested fix'}</code>
                        </div>
                      </div>
                      <p className="text-slate-400 text-[11px] font-sans">
                        The editor below is pre-filled with the analyzer's best safe suggestion. Adjust formatting, modify parentheses, or refine code logic before clicking Confirm.
                      </p>
                    </div>

                    <textarea
                      className="flex-1 w-full min-h-[260px] bg-slate-950 text-slate-100 font-mono text-sm p-4 rounded-xl border border-slate-700 focus:outline-none focus:border-violet-500 resize-none shadow-inner"
                      placeholder="Modify source code..."
                      value={manualInput}
                      onChange={e => {setManualInput(e.target.value); if(selectedViolation) setManualCode(violationStableKey(selectedViolation),e.target.value)}}
                    />
                  </div>
                ) : (
                  <div className="h-full flex items-center justify-center text-slate-500">
                    Select a violation from the list to view the proposed patch.
                  </div>
                )}
              </div>
            </div>

            {/* AI Engineering Assistant Modal Popup */}
            {explanation && (
              <div
                ref={aiBackdropRef}
                className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
                onClick={(e) => {
                  if (e.target === aiBackdropRef.current) setExplanation('');
                }}
              >
                <div className="glass-panel w-full max-w-xl max-h-[85vh] overflow-y-auto custom-scrollbar bg-slate-900 border border-violet-500/40 rounded-2xl shadow-2xl p-6 space-y-4 relative">
                  <div className="flex items-center justify-between border-b border-slate-700/60 pb-3">
                    <div className="flex items-center gap-2">
                      <div className="p-2 bg-violet-500/20 text-violet-300 rounded-lg">
                        <MessageSquare className="w-5 h-5" />
                      </div>
                      <div>
                        <h4 className="text-sm font-bold text-white flex items-center gap-2">
                          Finding explained
                          {selectedViolation && (
                            <span className="px-2 py-0.5 text-xs bg-violet-500/20 text-violet-300 rounded-full border border-violet-500/30 font-mono">
                              Rule {selectedViolation.rule_number}
                            </span>
                          )}
                        </h4>
                        <p className="text-xs text-slate-400">TinyLlama · source evidence</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      {structuredAiData && structuredAiData.is_available !== false && structuredAiData.confidence && (
                        <div className="flex items-center gap-2 px-3 py-1 bg-emerald-500/10 text-emerald-400 rounded-lg border border-emerald-500/20 text-xs font-mono font-bold">
                          🎯 {(structuredAiData.confidence * 100).toFixed(0)}% Confidence
                        </div>
                      )}
                      <button
                        onClick={() => setExplanation('')}
                        className="w-8 h-8 rounded-lg bg-slate-800 hover:bg-slate-700 flex items-center justify-center text-slate-400 hover:text-white transition-colors border border-slate-700"
                        title="Close Ask AI modal (Esc)"
                      >
                        <X className="w-4 h-4" />
                      </button>
                    </div>
                  </div>

                  {structuredAiData ? <div className="brief-explanation"><code>{selectedViolation?.file} · line {selectedViolation?.line}</code><p>{structuredAiData.finding}</p><h5>Proposed change</h5><p>{structuredAiData.fix}</p></div> : <p role="alert">{explanation}</p>}
                </div>
              </div>
            )}

            {selectedViolation && <p role="note" className="px-3 text-xs text-slate-300">{noPatchReason || selectedViolation.patch_preview?.explanation}</p>}
            {/* Action Bar */}
            <div className="glass-panel p-4 flex gap-4 justify-between items-center bg-slate-800/40">
              <button
                onClick={handleAskAI}
                disabled={!selectedViolation || loadingExplanation || manualMode}
                className="flex items-center gap-2 px-4 py-2 bg-slate-700 hover:bg-slate-600 text-white rounded-lg transition-colors text-sm font-medium disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {loadingExplanation ? <Loader2 className="w-4 h-4 animate-spin" /> : <MessageSquare className="w-4 h-4" />}
                Ask AI
              </button>
              <div className="flex gap-3 flex-wrap">
                {manualMode ? (
                  <>
                    <button
                      onClick={() => { setManualMode(false); setManualInput(''); }}
                      className="flex items-center gap-2 px-4 py-2 bg-slate-700 hover:bg-slate-600 text-white rounded-lg transition-colors text-sm font-medium"
                    >
                      <X className="w-4 h-4" /> Cancel
                    </button>
                    <button
                      disabled={applying} onClick={() => handleDecision('Manual')}
                      className="flex items-center gap-2 px-4 py-2 bg-amber-500/20 text-amber-300 hover:bg-amber-500/30 rounded-lg transition-colors text-sm font-medium"
                    >
                      <Check className="w-4 h-4" /> Confirm Manual Fix
                    </button>
                  </>
                ) : (
                  <>
                    <button
                      onClick={() => handleDecision('Skip')}
                      disabled={!selectedViolation || applying || reanalyzing}
                      className="flex items-center gap-2 px-4 py-2 bg-slate-700 hover:bg-slate-600 text-white rounded-lg transition-colors text-sm font-medium disabled:opacity-50"
                    >
                      <SkipForward className="w-4 h-4" /> Skip
                    </button>
                    <button
                      onClick={() => handleDecision('Reject')}
                      disabled={!selectedViolation || applying || reanalyzing}
                      className="flex items-center gap-2 px-4 py-2 bg-red-500/20 text-red-400 hover:bg-red-500/30 rounded-lg transition-colors text-sm font-medium disabled:opacity-50"
                    >
                      <X className="w-4 h-4" /> Reject
                    </button>
                    <button
                      onClick={startManualFix}
                      disabled={!selectedViolation || applying || reanalyzing}
                      className="flex items-center gap-2 px-4 py-2 bg-amber-500/20 text-amber-300 hover:bg-amber-500/30 rounded-lg transition-colors text-sm font-medium disabled:opacity-50"
                    >
                      <Edit3 className="w-4 h-4" /> Manual Fix
                    </button>
                    <button
                      onClick={() => handleDecision('Accept')}
                      disabled={!acceptEnabled}
                      title={acceptEnabled ? 'Apply this patch' : (noPatchReason || 'No automated patch available — use Manual Fix instead')}
                      className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-colors text-sm font-medium ${
                        acceptEnabled
                          ? 'bg-emerald-500/20 text-emerald-400 hover:bg-emerald-500/30'
                          : 'bg-slate-700/40 text-slate-500 cursor-not-allowed opacity-50'
                      }`}
                    >
                      <Check className="w-4 h-4" /> Accept Patch
                    </button>
                  </>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </>
  );
};

export default Violations;
