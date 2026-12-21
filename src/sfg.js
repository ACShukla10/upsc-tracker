/* ---------- SFG paper reader ----------
   Turns a ForumIAS "Question based analysis" PDF (the page printed to PDF)
   into one test object. Every reader ("engine") returns the same shape, so
   swapping the built-in reader for an AI model later means adding one engine
   below and nothing else: the review screen, storage, analysis and export
   only ever see this shape.

   Test shape (schema version 1):
   { name:   'SFG 2027 | Level 1 - Test 1',
     printed:'2026-12-21' or '',                 // date printed in the PDF header
     qs: [ { n: 1,                               // question number
             q: 'Which of the following …\n1. …',// question text ("\n" = line break)
             o: ['…','…','…','…'],               // options a–d
             a: 'c',                             // correct option
             my:'c' | 'b' | '',                  // your answer; '' = not attempted
             d: 'E' | 'M' | 'H' | '',            // difficulty shown on the paper
             mp:30.08 | null,                    // % who marked the same wrong option as you
             x: 'Option c is the correct answer …' } ],
     warn: ['Q.12: …'] }                         // anything the reader was unsure of
*/
const SFG=(()=>{
  const DIFF={EASY:'E',MEDIUM:'M',MODERATE:'M',HARD:'H',DIFFICULT:'H',TOUGH:'H'};
  const LET='abcd';

  /* 1. PDF -> positioned words (pdf.js) */
  async function readPdf(data,lib,onPage){
    const doc=await lib.getDocument({data,isEvalSupported:false}).promise,pages=[];
    for(let i=1;i<=doc.numPages;i++){const pg=await doc.getPage(i),vp=pg.getViewport({scale:1}),tc=await pg.getTextContent();
      pages.push({w:vp.width,h:vp.height,items:tc.items.filter(t=>t.str&&t.str.trim()).map(t=>({s:t.str,x:t.transform[4],y:vp.height-t.transform[5],w:t.width,h:t.height||Math.abs(t.transform[3])}))});
      pg.cleanup();if(onPage)onPage(i,doc.numPages)}
    await doc.destroy();return pages}

  /* 2. positioned words -> test (built-in reader) */
  const HEAD=/^\d{1,2}\/\d{1,2}\/\d{4},?\s+\d{1,2}:\d{2}/,FOOT=/^(https?:\/\/|\d+\/\d+$)/;
  function lines(pages,qx){
    const out=[];
    pages.forEach((pg,pi)=>{
      let it=pg.items.slice();
      /* page header (print date + site title) and footer (address + page count) */
      const top=it.filter(t=>t.y<60&&HEAD.test(t.s.trim())).map(t=>t.y),bot=it.filter(t=>t.y>pg.h-60&&FOOT.test(t.s.trim())).map(t=>t.y);
      it=it.filter(t=>!top.some(y=>Math.abs(t.y-y)<1.5)&&!bot.some(y=>Math.abs(t.y-y)<1.5));
      const anchor=t=>qx!=null&&/^[1-4]$/.test(t.s.trim())&&t.x>qx+6&&t.x<qx+26;
      const badge=t=>qx!=null&&DIFF[t.s.trim().toUpperCase()]&&t.x>qx+140&&t.s.trim()===t.s.trim().toUpperCase();
      for(const t of it)if(anchor(t))out.push({p:pi,y:t.y,x:t.x,kind:'opt',n:+t.s.trim(),t:t.s.trim()});
        else if(badge(t))out.push({p:pi,y:t.y,x:t.x,kind:'badge',t:t.s.trim().toUpperCase()});
      const rest=it.filter(t=>!anchor(t)&&!badge(t)).sort((a,b)=>a.y-b.y||a.x-b.x);
      let cur=null;
      for(const t of rest){if(cur&&Math.abs(t.y-cur.y)<=1.2){cur.parts.push(t)}else{cur={p:pi,y:t.y,parts:[t],kind:'text'};out.push(cur)}}
    });
    for(const l of out)if(l.kind==='text'){l.parts.sort((a,b)=>a.x-b.x);l.x=l.parts[0].x;
      let s='';for(let i=0;i<l.parts.length;i++){const a=l.parts[i-1],b=l.parts[i];s+=(a&&b.x-(a.x+estW(a))>1.5&&!/\s$/.test(s)?' ':'')+b.s}
      l.t=s.replace(/\s+/g,' ').trim()}
    return out.sort((a,b)=>a.p-b.p||a.y-b.y||a.x-b.x)}
  const estW=t=>t.w!=null?t.w:t.s.length*t.h*0.5;

  function join(ls){let s='';
    for(const l of ls){const t=l.t;if(!t)continue;
      if(!s)s=t;else if(/[-‐]$/.test(s)&&/^[a-z]/.test(t)&&!/\s[-‐]$/.test(s))s+=t;else if(/—$/.test(s)||/^—/.test(t))s+=t;else s+=' '+t}
    return s.trim()}

  /* put back the line breaks the web page had: numbered statements, "Statement 1:", list tables, the closing question */
  const PRE_OK=/[.?:;!”"’')\]]/,NOUN=/\b(?:Articles?|Art|Sections?|Parts?|Schedules?|Clauses?|Nos?|Rs|Lists?|Statements?|Pairs?|Options?|Para|Items?|Pages?|Chapters?|Entry|Entries|Rules?|Amendments?|Acts?|Phases?|Levels?|Tests?|Q|Figures?|Tables?|Grade|Class|Plan|Model|Version)$/i;
  function seqAt(s,labels,from,guardFollow){const at=[];let pos=from;
    for(const k of labels){let found=-1;const re=new RegExp(`${k.replace('.','\\.')}\\.(?=\\s*[A-Z“"‘'(\\[])`,'g');re.lastIndex=pos;let m;
      while((m=re.exec(s))){const i=m.index,pre=s.slice(0,i).replace(/\s+$/,''),c=pre.slice(-1),gap=pre.length<i;
        const num=/^\d/.test(k),rom=/^[IVX]+$/.test(k),ok=!pre||PRE_OK.test(c)||(/[A-Za-z]/.test(c)&&!gap&&num)||(gap&&/[A-Za-z]/.test(c)&&(num||rom?!NOUN.test(pre):guardFollow&&!/\b(?:Dr|Mr|Mrs|Ms|St|Sr|Jr|[A-Z])\.?$/.test(pre)));
        if(ok&&!(guardFollow&&/^[A-Z]\.\s*[A-Z]\.\s/.test(s.slice(i)))){found=i;break}}
      if(found<0)break;at.push(found);pos=found+k.length+1}
    return at}
  function fmtQ(s){
    s=s.replace(/([a-z)\]”"’'])\.([A-Z“"‘])/g,'$1. $2');
    const cut=new Set(),table=/\bList[\s-]*I\b/.test(s)&&/\bList[\s-]*II\b/.test(s);
    const nums=seqAt(s,['1','2','3','4','5','6','7','8','9'],0,table);
    if(nums.length>=2)nums.forEach(i=>cut.add(i));
    const rom=seqAt(s,['I','II','III','IV','V','VI'],0,false);
    if(rom.length>=2)rom.forEach(i=>cut.add(i));
    let lets=[];if(table){lets=seqAt(s,['A','B','C','D','E'],0,true);if(lets.length>=2)lets.forEach(i=>cut.add(i));else lets=[]}
    const st=[...s.matchAll(/Statement[\s-]*(?:\d+|I{1,3}|IV|V)\s*[:.–-]/g)].map(m=>m.index);
    if(st.length>=2)st.forEach(i=>cut.add(i));
    for(const m of s.matchAll(/(?:Assertion|Reason)\s*\([AR]\)\s*:/g))cut.add(m.index);
    const hd=/List[\s-]*I\s*(\([^)]*\))?\s*List[\s-]*II\s*(\([^)]*\))?/.exec(s);if(hd&&table)cut.add(hd.index);
    const code=/\bCode[s]?\s*:\s*A\s+B\s+C\s+D/.exec(s);if(code&&table)cut.add(code.index);
    const last=cut.size?Math.max(...cut):-1;
    if(last>=0&&!(code&&table)){
      const tail=/(Select the (?:correct )?answer|Which (?:of the|one of the|among the)|How many of the|Choose the correct|In the light of|What is the correct|With reference to the above|As per the)/g;tail.lastIndex=last+3;const m=tail.exec(s);
      if(m)cut.add(m.index);
      else if(/[?:]\s*$/.test(s)){const seg=s.slice(last);let k=-1;for(const mm of seg.matchAll(/[.!”"’]\s*(?=[A-Z])/g))if(mm.index>2)k=mm.index+mm[0].length;if(k>0)cut.add(last+k)}}
    const at=[...cut].filter(i=>i>0).sort((a,b)=>a-b);
    if(!at.length)return s;
    let parts=[],prev=0;for(const i of at){parts.push(s.slice(prev,i).trim());prev=i}parts.push(s.slice(prev).trim());
    parts=parts.filter(Boolean);
    /* the closing question often sticks to the last item of a list */
    const kind=p=>/^\d+\.\s/.test(p)?'n':/^[IVX]+\.\s/.test(p)?'r':/^Statement/.test(p)?'s':/^[A-E]\.\s/.test(p)?'l':'';
    const TAIL=/(Select the (?:correct )?answer|Which (?:of the|one of the|among the)|How many of the|Choose the correct|In the light of|What is the correct|With reference to the above|As per the)/;
    for(let i=0;i<parts.length;i++){const k=kind(parts[i]);if(!k||kind(parts[i+1]||'')===k)continue;
      const m=TAIL.exec(parts[i].slice(4));if(m){const j=4+m.index;parts.splice(i,1,parts[i].slice(0,j).trim(),parts[i].slice(j).trim());i++}}
    /* a two-column list: put "A. …" and "1. …" on one row */
    if(table&&lets.length>=2){const out=[];for(let i=0;i<parts.length;i++){const p=parts[i],n=parts[i+1];
        if(/^[A-E]\.\s/.test(p)&&n&&/^[1-9]\.\s/.test(n)){out.push(p+' | '+n);i++}else out.push(p.replace(/^(List[\s-]*I\s*(?:\([^)]*\))?)\s*(List[\s-]*II)/,'$1 | $2'))}
      parts=out}
    return parts.join('\n')}
  function fmtX(s){
    s=s.replace(/^Exp\s*:?\s*\)?\s*/i,'').replace(/([a-z)\]”"’'])\.([A-Z“"‘])/g,'$1. $2');
    const RE=/(?:(?:Option|Statement|Pair|Assertion|Reason)\s*\(?[a-dA-D1-9IV]{1,3}\)?\s*(?:is|are)\s+(?:the\s+)?(?:not\s+)?(?:in)?(?:correct|wrong|true|false|right)(?:ly)?\b|List[\s-]*I\s*\([A-E]\)\s*match|Hence,?\s+(?:the\s+)?correct answer|Knowledge Base\s*:)/gi;
    let out='',prev=0,m;
    while((m=RE.exec(s))){const i=m.index;if(!i)continue;const pre=s.slice(0,i),c=pre.replace(/\s+$/,'').slice(-1),glued=!/\s$/.test(pre);
      if(glued||/[.:;!?)\]”"’]/.test(c)){out+=s.slice(prev,i).replace(/\s+$/,'')+'\n';prev=i}}
    return(out+s.slice(prev)).replace(/\n{2,}/g,'\n').trim()}
  function keyFromX(x){const m=/option\s*\(?([a-d])\)?\s*is\s+the\s+correct\s+answer/i.exec(x)||/correct\s+answer\s+is\s*:?\s*\(?\s*([a-d])\s*\)/i.exec(x)||/answer\s*:\s*\(\s*([a-d])\s*\)/i.exec(x);return m?m[1].toLowerCase():''}

  function parsePages(pages){
    const warn=[];
    let qx=null;
    for(const pg of pages){const t=pg.items.find(t=>/^Q\.\s*1\s*\)/.test(t.s.trim()));if(t){qx=t.x;break}}
    if(qx==null)return{name:'',printed:'',qs:[],warn:['No questions found. Is this the "Question based analysis" page saved as a PDF?']};
    const L=lines(pages,qx);
    /* header: test name and print date */
    let name='',printed='';
    for(const l of L){const m=l.kind==='text'&&/Result and Analytics\s*:\s*(.+)/i.exec(l.t);if(m){name=m[1].trim();break}}
    const p0=pages[0].items.find(t=>t.y<60&&HEAD.test(t.s.trim()));
    if(p0){const m=/^(\d{1,2})\/(\d{1,2})\/(\d{4})/.exec(p0.s.trim());if(m)printed=`${m[3]}-${String(m[2]).padStart(2,'0')}-${String(m[1]).padStart(2,'0')}`}
    /* split into questions */
    const QRE=/^Q\.\s*(\d+)\s*\)\s*/;const blocks=[];let cur=null;
    for(const l of L){
      if(l.kind==='text'&&QRE.test(l.t)&&Math.abs(l.x-qx)<4){cur={n:+QRE.exec(l.t)[1],ls:[{...l,t:l.t.replace(QRE,'')}]};blocks.push(cur);continue}
      if(l.kind==='text'&&/^(Center Locations|Get the app|Follow us|Copyright @)/i.test(l.t)){cur=null;continue}
      if(cur)cur.ls.push(l)}
    const qs=[];
    for(const b of blocks){
      const W=m=>warn.push(`Q.${b.n}: ${m}`);
      let ph='stem';const stem=[],ex=[],anchors=[],otext=[];let diff='',right=null,marked=null;
      for(const l of b.ls){
        if(l.kind==='badge'){if(ph==='stem'||ph==='opts')diff=DIFF[l.t]||'';else if(ph==='ex')ex.push({...l,t:l.t});continue}
        if(ph!=='ex'&&l.kind==='text'&&/^My Surety\s*:/i.test(l.t)){ph='opts';continue}   /* the surety line only marks where the options start */
        if(ph!=='ex'&&l.kind==='text'&&/^Explanation\s*:?\s*$/i.test(l.t)){ph='ex';continue}
        if(ph==='stem'&&l.kind==='opt')ph='opts';
        if(ph==='stem'){stem.push(l);continue}
        if(ph==='opts'){
          if(l.kind==='opt'){anchors.push(l);continue}
          const r=/^([\d.]+)\s*%\s*Got it right$/i.exec(l.t),k=/^([\d.]+)\s*%\s*marked this$/i.exec(l.t);
          if(r){right={y:l.p*1e5+l.y,v:+r[1]};continue}
          if(k){if(marked)W('more than one "marked this" line');else marked={y:l.p*1e5+l.y,v:+k[1]};continue}
          if(l.x>=qx+20)otext.push(l);else stem.push(l);continue}
        ex.push(l)}
      /* options: text lines form one cluster per option box (a box can be split by a page break);
         each cluster belongs to the option number printed inside it */
      const A=anchors.map(a=>({n:a.n,p:a.p,y:a.y,ls:[]}));
      if(A.map(a=>a.n).join('')!=='1234')W(`found options ${A.map(a=>a.n).join(',')||'none'} (expected 1–4)`);
      const C=[];for(const l of otext){const c=C[C.length-1],gap=Math.max(9,(l.parts[0].h||7)*2.2);
        if(c&&c.p===l.p&&l.y-c.y1<=gap){c.ls.push(l);c.y1=l.y}else C.push({p:l.p,y0:l.y,y1:l.y,ls:[l],a:[]})}
      for(const a of A){let best=null,bd=1e9;for(const c of C){if(c.p!==a.p)continue;const d=a.y<c.y0?c.y0-a.y:a.y>c.y1?a.y-c.y1:0;if(d<bd){bd=d;best=c}}
        if(best&&bd<=12)best.a.push(a);else W(`option ${a.n} has no text`)}
      for(let i=0;i<C.length;i++){const c=C[i];if(c.a.length)continue;
        const pv=C[i-1],nx=C[i+1],firstOnPage=!pv||pv.p!==c.p,lastOnPage=!nx||nx.p!==c.p;
        const to=firstOnPage&&pv&&pv.p===c.p-1&&pv.a.length?pv:lastOnPage&&nx&&nx.p===c.p+1&&nx.a.length?nx:null;
        if(to){to.ls.push(...c.ls)}else{let best=null,bd=1e9;for(const a of A){const d=Math.abs((a.p-c.p)*1e4+a.y-c.y0);if(d<bd){bd=d;best=a}}
          if(best){W('an option line had no number next to it; attached it to the nearest option');best.ls.push(...c.ls)}}}
      for(const c of C){if(c.a.length>1)W('two option numbers share one box');if(c.a.length)c.a[0].ls.push(...c.ls)}
      const o=[0,1,2,3].map(i=>{const a=A.find(a=>a.n===i+1);return a?join(a.ls.sort((p,q)=>p.p-q.p||p.y-q.y)):''});
      o.forEach((t,i)=>{if(!t)W(`option ${LET[i]} is empty`)});
      const gy=a=>a.p*1e5+a.y,above=m=>{if(!m)return'';let best=null;for(const a of A)if(gy(a)<m.y&&(!best||gy(a)>gy(best)))best=a;return best?LET[best.n-1]:''};
      const x=fmtX(join(ex)),xk=keyFromX(x);
      let a=above(right);
      if(!a){if(xk){a=xk;W('the answer key mark was missing; took the answer from the explanation')}else W('could not find the correct answer')}
      else if(xk&&xk!==a)W(`the paper marks option ${a} correct but the explanation says ${xk}`);
      let my='';
      if(marked){my=above(marked);if(!my)W('could not tell which option you marked');else if(my===a)W('your marked option is also the correct one')}
      else my=a;   /* unmarked: counted as right until you mark it not attempted on the check screen */
      const q=fmtQ(join(stem));if(!q)W('question text is empty');if(!x)W('no explanation');
      qs.push({n:b.n,q,o,a,my,d:diff,mp:marked?marked.v:null,x})}
    qs.sort((p,q)=>p.n-q.n);
    qs.forEach((q,i)=>{if(q.n!==i+1)warn.push(`question numbers jump to Q.${q.n} after Q.${i}`)});
    const seen=new Set();for(const q of qs){if(seen.has(q.n))warn.push(`Q.${q.n} appears twice`);seen.add(q.n)}
    if(!qs.length)warn.push('No questions found.');
    return{name,printed,qs,warn}}

  /* 3. shape check, used for every engine */
  function clean(t){
    const s=v=>typeof v==='string'?v:'',n=v=>v==null||v===''||!isFinite(+v)?null:+v;
    const qs=(Array.isArray(t&&t.qs)?t.qs:[]).map(q=>({n:Math.round(+q.n)||0,q:s(q.q),o:[0,1,2,3].map(i=>s((q.o||[])[i])),a:/^[abcd]$/.test(q.a)?q.a:'',my:/^[abcd]$/.test(q.my)?q.my:'',d:/^[EMH]$/.test(q.d)?q.d:'',mp:n(q.mp),x:s(q.x)})).filter(q=>q.n>0);
    return{name:s(t&&t.name).slice(0,200),printed:/^\d{4}-\d{2}-\d{2}$/.test(t&&t.printed)?t.printed:'',qs,warn:Array.isArray(t&&t.warn)?t.warn.map(String):[]}}

  /* 4. engines */
  const PDFJS='https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/';
  async function pdfjs(){if(typeof window==='undefined')throw new Error('no window');
    if(!window.pdfjsLib){await loadScript(PDFJS+'pdf.min.js');window.pdfjsLib.GlobalWorkerOptions.workerSrc=PDFJS+'pdf.worker.min.js'}
    return window.pdfjsLib}
  /* An AI engine (Claude or another model) gets the same words the built-in
     reader sees and must answer with the test shape above as JSON. It needs a
     small server function holding the API key (for example /api/sfg on Vercel);
     set AI.endpoint to its address to switch it on. Nothing is sent anywhere
     while the endpoint is empty. */
  const AI={endpoint:'',prompt:'Read this ForumIAS test analysis. Return only JSON: {"name","printed","qs":[{"n","q","o":[4 options],"a":"a-d","my":"a-d or empty if not attempted","d":"E|M|H","mp","x"}]}. Copy text exactly; do not correct or summarise it.'};
  const ENGINES={
    layout:{label:'Built-in reader',async run(buf,onPage){return parsePages(await readPdf(buf,await pdfjs(),onPage))}},
    ai:{label:'AI reader',async run(buf,onPage){
      const pages=await readPdf(buf,await pdfjs(),onPage),text=pages.map(p=>p.items.map(t=>t.s).join(' ')).join('\n\n');
      const r=await fetch(AI.endpoint,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({prompt:AI.prompt,text})});
      if(!r.ok)throw new Error('AI reader: '+r.status);return await r.json()}}};
  async function read(buf,onPage){const e=AI.endpoint?ENGINES.ai:ENGINES.layout;return clean(await e.run(buf,onPage))}

  return{read,readPdf,parsePages,clean,fmtQ,fmtX,ENGINES,AI,pdfjs}
})();
if(typeof module!=='undefined')module.exports=SFG;
