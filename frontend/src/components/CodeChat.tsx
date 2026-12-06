import { useEffect, useRef, useState } from 'react';
import { ArrowUp, MessageSquare, X } from 'lucide-react';
import type { RuleViolation } from '../types';

type Turn = { role: 'user' | 'assistant'; content: string };
interface Props {
  open: boolean; close: () => void; file: string; source: string;
  findings: RuleViolation[]; rule?: string; proposed?: string;
}

export default function CodeChat({open,close,file,source,findings,rule,proposed}:Props) {
  const [turns,setTurns]=useState<Turn[]>([]);
  const [input,setInput]=useState('');
  const [pending,setPending]=useState(false);
  const [error,setError]=useState('');
  const controller=useRef<AbortController|null>(null);
  const end=useRef<HTMLDivElement>(null);
  useEffect(()=>()=>controller.current?.abort(),[]);
  useEffect(()=>{end.current?.scrollIntoView({block:'nearest'});},[turns,pending,open]);
  useEffect(()=>{
    if (!open) return;
    const escape=(e:KeyboardEvent)=>{if(e.key==='Escape')close()};
    window.addEventListener('keydown',escape);
    return ()=>window.removeEventListener('keydown',escape);
  },[open,close]);

  async function send(text:string,review=false) {
    const question=text.trim();
    if (!question || controller.current) return;
    const req=new AbortController();
    controller.current=req;
    setPending(true);setError('');setInput('');
    setTurns(prev=>[...prev,{role:'user',content:question}]);
    try {
      const payload=review?{original_code:source,patched_code:proposed,rule_number:rule}:
        {source_code:source,file_name:file,violations:findings,selected_rule:rule,question,history:turns.slice(-8)};
      const res=await fetch('http://localhost:8000/api/'+(review?'review-patch':'chat'),{method:'POST',signal:req.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
      const data=await res.json();
      if(!res.ok)throw new Error(typeof data.detail==='string'?data.detail:'The assistant could not answer.');
      setTurns(prev=>[...prev,{role:'assistant',content:review?data.feedback:data.answer}]);
    }catch(e){if(!req.signal.aborted)setError(e instanceof Error?e.message:String(e));}
    finally {controller.current=null;if(!req.signal.aborted)setPending(false);}
  }
  if(!open)return null;
  return <div className="chat-overlay"><section className="code-chat" role="dialog" aria-modal="true" aria-label="Ask about code">
    <header><MessageSquare/><div><h2>Code conversation</h2><small>{file} · Local TinyLlama</small></div><button aria-label="Close chat" onClick={close}><X size={18}/></button></header>
    <div className="chat-log" role="log" aria-live="polite">{!turns.length && <div className="chat-starters"><h3>Ask about this file</h3>{['What does this file do?','How many violations remain?'].map(q=><button key={q} onClick={()=>send(q)}>{q}</button>)}{rule && proposed && proposed!==source && <button onClick={()=>send('Review this proposed change.',true)}>Review proposed change</button>}</div>}
    {turns.map((t,i)=><article className={'chat-turn '+t.role} key={i}><small>{t.role==='user'?'You':'TinyLlama'}</small><p>{t.content}</p></article>)}{pending && <small>Reading source…</small>}{error && <p role="alert">{error}</p>}<div ref={end}/></div>
    <form onSubmit={e=>{e.preventDefault();send(input)}}><input autoFocus maxLength={1200} aria-label="Code question" placeholder="Ask a question about this code…" value={input} onChange={e=>setInput(e.target.value)}/><button aria-label="Send question" disabled={pending||!input.trim()}><ArrowUp size={19}/></button></form></section></div>;
}
