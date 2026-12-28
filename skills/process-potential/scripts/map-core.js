// What rests on what. Sits on top of core.js (from "Paste and see"), which reads sizes, parts and checks.
// The text is the only record. Every change here returns new text; nothing is kept anywhere else.
if(typeof require!=="undefined"&&typeof module!=="undefined")Object.assign(globalThis,require("./core.js"),{nice:v=>String(+(+v).toFixed(2))});
const tidy=l=>l.replace(/^[\s*\-•]+/,"").replace(/\*\*|`/g,"").trim(),low=s=>s.trim().toLowerCase();
const halves=s=>{const i=s.indexOf(";");return i<0?[s.trim(),""]:[s.slice(0,i).trim(),s.slice(i+1).trim()]};
const TOL=/\s*(?:\+\/-|\+-|±)\s*([\d.]+)/;
const KINDS="size|choice|part|check|note|tried|reason",esc=n=>n.replace(/[.*+?^${}()|[\]\\]/g,"\\$&");
const plainName=s=>low(s).replace(/^["'“]+|["'”.]+$/g,"").replace(/[-_\s]+/g," ").trim().replace(/^(the|a|an) /,"");
// The name an AI wrote, matched to the one item it can only mean. Two possible items is no match: the map never guesses.
function named(items,s){const n=low(s);if(items.has(n))return n;const k=n.match(new RegExp("^("+KINDS+")\\s+(.+)$")),try_=k?[`${k[2]} (${k[1]})`,k[2]]:[];for(const t of try_)if(items.has(t))return t;
 for(const t of[n,...try_]){const hit=[...items.keys()].filter(x=>plainName(x)===plainName(t));if(hit.length===1)return hit[0]}return null}
const reasonOf=why=>low(why).replace(/[;:]+/g,",").replace(/\s+/g," ").replace(/[.,\s]+$/,"");
// A guide page may hold the map in a code block. Keep the words around it, and read only the block.
function open_(text){const m=text.replace(/\r/g,"").match(/^([\s\S]*?```[^\n]*\n)([\s\S]*?\n)(```[\s\S]*)$/);return m&&/^\s*(thing|size|choice|note)\b/m.test(m[2])?{pre:m[1],body:m[2],post:m[3]}:{pre:"",body:text.replace(/\r/g,""),post:""}}
function readMap(text){const f=open_(text),lines=f.body.split("\n"),items=new Map(),links=[],same=[],recheck=new Map(),gone=new Map(),fits=new Map(),log=[],bad=[],plain=[];
 const hard=new Set(lines.map(l=>tidy(l).match(/^(?:size\s+(.+?)\s*=|part\s+(.+?)\s*:)/i)).filter(Boolean).map(x=>low((x[1]||x[2]).replace(/\s*\(?\bclear\b\)?/i,""))));
 // One name for two kinds of thing (a size and a note, say): keep both, and let the second rest on the first.
 const add=(name,o)=>{let n=name;if(!/size|part/.test(o.kind)&&hard.has(name)||items.has(name)&&items.get(name).kind!==o.kind&&!/size|part/.test(o.kind)){n=`${name} (${o.kind})`;same.push([n,name])}
  if(items.has(n)){bad.push(`Line ${o.line+1}: "${name}" is used twice, so links to it are unclear`);return n}items.set(n,{name:n,as:name,by:[],...o});return n};
 lines.forEach((raw,line)=>{const l=tidy(raw);let m,keep="";const oops=w=>bad.push(`Line ${line+1}, "${l.slice(0,60)}": ${w}`);
  if(!l||/^(#|```|\/\/)/.test(raw.trim()));
  else if(m=l.match(/^choice\s+(.+?)\s*=\s*(.+)$/i)){const[v,why]=halves(m[2]);add(low(m[1]),{kind:"choice",value:v,why,line})}
  else if(m=l.match(/^(note|tried)\s+(.+?)\s*:\s*(.+)$/i)){const[v,why]=halves(m[3]);add(low(m[2]),{kind:m[1].toLowerCase(),value:v,why,line})}
  else if(m=l.match(/^rests on\s+(.+?)\s*:\s*(.+)$/i)){const[v,why]=halves(m[2]);v.split(",").map(low).filter(Boolean).forEach(n=>links.push({from:low(m[1]),to:n,why,line}))}
  else if(m=l.match(/^recheck\s+(.+?)\s*:\s*(.+)$/i))recheck.set(low(m[1]),m[2]);
  else if(m=l.match(/^what else fits\s+(.+?)\s*:\s*(.+)$/i))fits.set(low(m[1]),m[2]);
  else if(m=l.match(/^gone\s+([^;]+)(?:;\s*(.+))?$/i))gone.set(low(m[1]),m[2]||"");
  else if(/^(changed|looked|asked)\s/i.test(l))log.push(l);
  else{keep=l;const[a]=halves(l),t=a.match(TOL);
   if(m=l.match(/^size\s+(.+?)\s*=/i)){if(t)keep=l.replace(t[0]," ");add(low(m[1]),{kind:"size",tol:t?+t[1]:0,line})}
   else if(m=l.match(/^part\s+(.+?)\s*:/i)){const[v,why]=halves(l);keep=v;add(low(m[1].replace(/\s*\(?\bclear\b\)?/i,"")),{kind:"part",why,line})}
   else if(m=l.match(/^check\s+(.+?)\s*:/i)){let[v,why]=halves(l);const n=add(low(m[1]),{kind:"check",why,line}),e=v.slice(v.indexOf(":")+1);
    // "a = b" is a fair thing to check; core.js knows only at most and at least
    const q=!/[<>≤≥]/.test(e)&&e.match(/^(.+?)\s*==?\s*(.+)$/);keep=`check ${n}: ${q?`min(${q[1]}, ${q[2]}) >= max(${q[1]}, ${q[2]})`:e}`}}
  plain.push(keep)});
 const d=parse(plain.join("\n"));d.bad.unshift(...bad);
 for(const s of d.sizes){const i=items.get(s.name);if(i)Object.assign(i,{from:s.from,why:s.why,range:s.range,plain:s.plain,text:s.text})}
 for(const p of d.parts){const i=items.get(p.name);if(i)i.part=p}
 for(const c of d.checks){const i=items.get(low(c.say));if(i)i.check=c}
 for(const[n,i]of items)if(i.kind==="size"&&!i.text||i.kind==="part"&&!i.part||i.kind==="check"&&!i.check)items.delete(n);
 // Why a choice was made is something that can stop being true, so it gets a place of its own.
 const because=[];for(const i of[...items.values()])if(i.why&&(i.kind==="choice"||i.kind==="size"&&/chosen|suggested/.test(i.from||""))){let n=reasonOf(i.why),at=named(items,n);if(!n||at===i.name)continue;
  // a trial, note or check that happens to have the same words is not the reason itself
  if(at&&/tried|note|check/.test(items.get(at).kind)){n+=" (reason)";at=items.has(n)?n:null}
  if(!at)items.set(n,{name:n,as:n,kind:"reason",value:"",why:"",by:[],line:i.line});because.push([i.name,at||n])}
 // sums: read from the line itself, so nobody has to write these links
 const names=[...items.values()].filter(i=>i.kind==="size"||i.kind==="part").map(i=>i.name).sort((a,b)=>b.length-a.length);
 const refs=t=>{t=t.toLowerCase();const got=[];for(const n of names){const q=new RegExp("(^|[^a-z0-9_])"+n.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")+"(?![a-z0-9_])","g"),u=t.replace(q,"$1|");if(u!==t){got.push(n);t=u}}return got};
 const tie=(to,from,hand,why)=>{const i=items.get(to);if(i&&!i.by.some(b=>b.name===from))i.by.push({name:from,hand,why})};
 for(const i of items.values()){const e=i.kind==="size"&&!i.plain?[i.text]:i.part?[...i.part.size,...i.part.at]:i.check?[i.check.a,i.check.b]:[];refs(e.join(" | ")).forEach(n=>n!==i.name&&tie(i.name,n,false,""))}
 for(const l of links){const a=named(items,l.from),b=named(items,l.to);if(!a)d.bad.push(`Line ${l.line+1}: nothing here is called "${l.from}"`);if(!b)d.bad.push(`Line ${l.line+1}: nothing here is called "${l.to}"`);if(a&&b&&a!==b)tie(b,a,true,l.why)}
 for(const[a,b]of because)tie(a,b,true,"the reason for it");for(const[a,b]of same)tie(a,b,true,"it has the same name");
 const fix=(k,M)=>{for(const[n,v]of[...M]){const x=named(items,n);M.delete(n);if(x)M.set(x,v);else d.bad.push(`"${k} ${n}": nothing here is called that`)}};fix("recheck",recheck);fix("gone",gone);fix("what else fits",fits);
 return{...f,lines,d,items,recheck,gone,fits,log,bad:d.bad}}
// A file pasted from a chat, made easier to read. Only spelling and layout are put right; a line it can't place is left as it is, so the map can say so.
const WORDS="thing|title|units?|size|choice|part|check|note|danger|tried|rests on|recheck|gone|changed|looked|asked|what else fits";
function loosen(text){let t=String(text).replace(/\r/g,"");
 if(/<(html|body|pre|code|table|p|div)\b/i.test(t))t=t.replace(/<(style|script|head)\b[\s\S]*?<\/\1>/gi,"").replace(/<br\s*\/?>|<\/(p|div|li|tr|h\d|pre)>/gi,"\n").replace(/<[a-z\/!][^>]*>/gi,"").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&quot;/g,'"').replace(/&#39;|&apos;/g,"'").replace(/&plusmn;/g,"±").replace(/&nbsp;/g," ").replace(/&amp;/g,"&");
 const L=t.split("\n"),bare=l=>l.replace(/^[\s>*\-•]+/,"").replace(/\*\*|`/g,"").trim(),kind=l=>new RegExp("^("+WORDS+")\\b\\s*:?\\s*\\S","i").test(bare(l))&&(/^(gone|changed|looked|asked)\b/i.test(bare(l))||/[:=]/.test(l)),fence=l=>/^\s*(```|~~~)/.test(l);
 // the block with the most project lines, or, with no block, the stretch from the first project line to the last
 let best=null,from=-1;L.forEach((l,i)=>{if(!fence(l))return;if(from<0){from=i;return}const n=L.slice(from+1,i).filter(kind).length;if(n&&(!best||n>best.n))best={a:from+1,b:i,n};from=-1});
 if(!best&&from>=0&&L.slice(from+1).some(kind)){L.push("```");best={a:from+1,b:L.length-1}}
 if(!best){const k=L.map((l,i)=>kind(l)&&/^(thing|units?|size|choice|part|check|note|danger|tried|rests on)\b/i.test(bare(l))?i:-1).filter(i=>i>=0);if(k.length<2)return null;let a=k[0],b=k.at(-1);L.splice(b+1,0,"```");L.splice(a,0,"```");best={a:a+1,b:b+2}}
 // a length written in another unit is turned into the file's own, never just stripped of its unit
 const UN={mm:1,cm:10,m:1000,in:25.4,inch:25.4,inches:25.4},own=UN[(L.slice(best.a,best.b).map(bare).join("\n").match(/^units?\s*:\s*(\w+)/im)||[])[1]?.toLowerCase()]||1,num=s=>s.replace(/([\d.]+)\s*(mm|cm|m|inch(?:es)?|in)\b/gi,(x,a,u)=>+(a*UN[u.toLowerCase()]/own).toFixed(3));
 const names=[],fix=raw=>{if(!raw.trim()||/^\s*(#|\/\/)/.test(raw))return raw;let l=bare(raw).replace(/[“”]/g,'"').replace(/[‘’]/g,"'").replace(/−/g,"-"),m;
  l=l.replace(new RegExp("^("+WORDS+")\\s*:\\s*(?=\\S.*[:=])","i"),(x,k)=>/^(thing|title|units?)$/i.test(k)?x:k+" ");
  if(m=l.match(/^danger\s+(.+)$/i))l=/:/.test(m[1])?"note danger "+m[1]:"note danger: "+m[1];
  if(m=l.match(/^(size|choice)\s+([^:=]+?)\s*[:=]\s*(.+)$/i)){let[,k,n,v]=m;const i=v.search(/\s*;/),w=i<0?"":v.slice(i);if(i>=0)v=v.slice(0,i);
   if(/,/.test(n))names.push(n);if(/^size$/i.test(k)){if(/\d\s*(kg|g|lbs?|litres?|l|watts?|w|volts?|v|°|degrees|%)(?![a-z])/i.test(v))return`note ${n}: ${v}${w}`;v=num(v).replace(/[()]?\s*\b(assumed|estimated?|approx(imately)?|about|roughly|to be confirmed|not agreed yet)\b\s*[()]?/gi,x=>/\b(measured|printed|chosen|suggested|guess)\b/i.test(m[3])?" ":" guess ").replace(/\b(label(led)?|data ?sheet|standard)\b/gi,x=>/\b(measured|printed|chosen|suggested|guess)\b/i.test(m[3])?" ":" printed ").replace(/\b(calculated|worked out|sum)\b/gi," ").replace(/\s{2,}/g," ").trim();
    if(/^(unknown|not known|tbd|\?+|undecided|not measured|to measure|none|-+)\b/i.test(v)&&!/\d/.test(v)||!v)return`note ${n}: not known yet${w}`}
   l=`${k} ${n} = ${v}${w}`}
  else if(m=l.match(/^part\s+(.+?)\s*[:=]\s*(.+?)\s+at\s+([^;]+)(;.*)?$/i))l=`part ${m[1]}: ${num(m[2]).replace(/\s*[X×]\s*/g," x ")} at ${num(m[3]).split(",").map(s=>s.replace(/^\s*(left|front|bottom)\s*=?\s*(?=[\d(a-z])/i,"").trim()).join(", ")}${m[4]?" "+m[4]:""}`;
  else if(/^check\b/i.test(l))l=num(l);
  return l};
 const body=L.slice(best.a,best.b).map(fix).map(l=>names.reduce((x,n)=>x.split(n).join(n.replace(/,/g,"")),l));
 return[...L.slice(0,best.a),...body,...L.slice(best.b)].join("\n")}
const upstream=(m,n)=>(m.items.get(n)?.by||[]).map(b=>b.name),downstream=(m,n)=>[...m.items.values()].filter(i=>i.by.some(b=>b.name===n)).map(i=>i.name);
function reach(step,m,n){const got=new Set(),todo=[n];while(todo.length)for(const x of step(m,todo.pop()))if(x!==n&&!got.has(x)){got.add(x);todo.push(x)}return[...got]}
// Room left in each check: positive is spare, negative is over. Worst case turns every tolerance (or open range) the bad way at once.
function solveMap(m,change={}){const d={...m.d,sizes:[...m.d.sizes]};m.d.checks.forEach((c,i)=>d.sizes.push({name:`§a${i}`,text:c.a},{name:`§b${i}`,text:c.b}));
 const S=solve(d,change);S.boxes=S.boxes.filter(b=>!m.gone.has(b.name));S.clashes=clashes(S.boxes);
 S.err=S.err.filter(e=>e[0]!=="§");S.room=m.d.checks.map((c,i)=>{const a=S.sizes[`§a${i}`],b=S.sizes[`§b${i}`];return a==null||b==null?null:c.op[0]==="<"?b-a:a-b});return S}
function judge(m,change={}){const S=solveMap(m,change),base=m.d.sizes.filter(s=>s.plain),ends={};
 for(const s of base){const i=m.items.get(s.name),v=S.sizes[s.name];if(!i||v==null)continue;const set=[];if(i.tol)set.push(["tol",[v-i.tol,v+i.tol]]);if(i.range&&!(s.name in change)&&/guess|suggested|undecided/.test(i.from))set.push(["range",i.range]);
  for(const[k,pair]of set)for(const v2 of pair)(ends[k]??=[]).push([s.name,v2,solveMap(m,{...change,[s.name]:v2}).room])}
 const out=m.d.checks.map((c,i)=>{const r={name:low(c.say),room:S.room[i],ok:S.checks.find(x=>x.say===c.say)?.ok,sum:S.checks.find(x=>x.say===c.say)?.sum};
  for(const k of["tol","range"]){const pick={};for(const[n,v,room]of ends[k]||[])if(room[i]!=null&&room[i]<S.room[i]-1e-9&&(!pick[n]||room[i]<pick[n][1]))pick[n]=[v,room[i]];
   const w=Object.fromEntries(Object.entries(pick).map(([n,p])=>[n,p[0]]));if(Object.keys(w).length)r[k]={room:solveMap(m,{...change,...w}).room[i],who:Object.keys(w)}}return r});
 return{S,checks:new Map(out.map(c=>[c.name,c]))}}
const near=(a,b)=>Math.abs(a-b)<1e-6,boxOf=(S,n)=>S.boxes.find(b=>b.name===n);
// What a change touches. Sums: only what really came out different. Hand-written links: the next step only, because a person has to say.
function touched(m,n,after,was=judge(m)){const moved=[],ask=new Map(),src=new Set([n]);
 for(const i of m.items.values()){if(i.name===n||m.gone.has(i.name))continue;let a,b;
  if(i.kind==="size"&&!i.plain){a=was.S.sizes[i.name];b=after.S.sizes[i.name];if(a!=null&&b!=null&&!near(a,b)){moved.push({name:i.name,was:nice(a),now:nice(b)});src.add(i.name)}}
  if(i.kind==="part"){a=boxOf(was.S,i.name);b=boxOf(after.S,i.name);if(a&&b&&a.box.some((r,k)=>!near(r[0],b.box[k][0])||!near(r[1],b.box[k][1]))){const s=x=>x.box.map(r=>nice(r[1]-r[0])).join(" × ");moved.push({name:i.name,was:s(a),now:s(b)});src.add(i.name)}}
  if(i.kind==="check"){a=was.checks.get(i.name);b=after.checks.get(i.name);if(a&&b&&a.room!=null&&b.room!=null&&!near(a.room,b.room)){moved.push({name:i.name,was:a.ok?"holds":"fails",now:b.ok?"holds":"fails"});src.add(i.name)}}}
 for(const i of m.items.values())if(!m.gone.has(i.name))for(const b of i.by)if(b.hand&&src.has(b.name)&&i.name!==n&&!ask.has(i.name))ask.set(i.name,b.name);
 const later=new Set();for(const a of ask.keys())for(const x of reach(downstream,m,a))if(x!==n&&!ask.has(x)&&!m.gone.has(x)&&!moved.some(v=>v.name===x))later.add(x);
 return{moved,ask,later:[...later]}}
const join_=(m,lines)=>m.pre+lines.join("\n")+m.post;
const put=(lines,l)=>{let i=lines.length;while(i&&!lines[i-1].trim())i--;lines.splice(i,0,l)};
const without=(m,lines,word,n)=>lines.filter(l=>{const t=low(tidy(l));if(!t.startsWith(word+" "))return true;const r=t.slice(word.length+1);return named(m.items,r.split(word==="gone"?";":":")[0])!==n});
const clean=s=>String(s).replace(/[\n;`]+/g,",").trim();
function change(m,n,value,from,day,why){const i=m.items.get(n);let lines=[...m.lines],old,now=clean(value),after;
 if(i.kind==="size"){old=nice(solveMap(m).sizes[n]);const v=+now;now=nice(v);after=judge(m,{[n]:v});
  lines[i.line]=`size ${n} = ${now} ${from}${i.tol?` +/- ${i.tol}`:""}${i.range&&/guess|suggested|undecided/.test(from)?` ${i.range.join("..")}`:""}${i.why?` ; ${i.why}`:""}`}
 else{old=i.value;after=judge(m);lines[i.line]=`${i.kind} ${i.as}${i.kind==="choice"?" =":":"} ${now}${i.kind==="choice"?clean(why||"")?` ; ${clean(why)}`:"":i.why?` ; ${i.why}`:""}`;
  // the old reason leaves with the old choice, unless something else still uses it
  if(i.kind==="choice"&&i.why&&reasonOf(why||"")!==reasonOf(i.why)){const whys=x=>m.items.get(x).by.find(b=>b.why==="the reason for it")?.name,w=whys(n);const rest=downstream(m,w).filter(x=>x!==n);if(m.items.get(w)?.kind==="reason"&&!rest.some(x=>whys(x)===w)){if(rest.length)put(lines,`note ${w}: was the reason for ${n}`);else lines=without(m,without(m,lines,"gone",w),"what else fits",w)}}}
 const t=old===now?{ask:new Map()}:touched(m,n,after);lines=without(m,lines,"recheck",n);if(old!==now)put(lines,`changed ${n}: ${old} to ${now}${i.kind==="choice"&&i.why?` (the reason was: ${i.why})`:""} ; ${day}`);
 for(const[a,b]of t.ask){lines=without(m,lines,"recheck",a);put(lines,`recheck ${a}: ${b===n?`${n} was ${old} and is now ${now}`:`${b} moved when ${n} went from ${old} to ${now}`}`)}
 if(old!==now&&i.kind!=="note"&&i.kind!=="tried"){lines=without(m,lines,"what else fits",n);put(lines,`what else fits ${n}: it was ${old} and is now ${now}`)}
 return join_(m,lines)}
// The maker names something that was made to fit n. It becomes a note that rests on n; if n has just changed, it needs a look too.
function madeToFit(m,n,what,day){const w=clean(what).replace(/[:,=]+/g," ").replace(/\s+/g," ").trim(),had=named(m.items,w),lines=[...m.lines];if(!w||had===n)return null;const t=had||low(w);
 if(!had)put(lines,`note ${t}: the maker says it was made to fit ${n} ; ${day}`);if(!had||!m.items.get(had).by.some(b=>b.name===n))put(lines,`rests on ${n}: ${t}`);
 if(m.fits.has(n)&&!m.recheck.has(t))put(lines,`recheck ${t}: ${n} changed. ${m.fits.get(n)}`);return join_(m,lines)}
function nothingElse(m,n,day){const l=without(m,m.lines,"what else fits",n);put(l,`asked ${n}: the maker can't think of anything else made to fit it ; ${day}`);return join_(m,l)}
function stillTrue(m,n,day){const l=without(m,m.lines,"recheck",n);put(l,`looked ${n}: still true (${m.recheck.get(n)||"checked"}) ; ${day}`);return join_(m,l)}
function drop(m,n,day,now=""){if(m.items.get(n).kind==="reason"){const l=[...m.lines],s=clean(now);put(l,`gone ${n} ; ${s?`now: ${s}, `:"no longer true, "}${day}`);
  for(const x of downstream(m,n))if(!m.gone.has(x)&&!m.recheck.has(x))put(l,`recheck ${x}: the reason was "${n}"${s?`, and now it's "${s}"`:", and that's no longer true"}`);put(l,`what else fits ${n}: ${s?`now it's "${s}"`:"it's no longer true"}`);return join_(m,l)}
 let l=without(m,m.lines,"recheck",n);put(l,`gone ${n} ; ${(m.recheck.get(n)||"no longer needed").replace(/;/g,",")}, ${day}`);
 for(const x of downstream(m,n))if(!m.gone.has(x)&&!m.recheck.has(x))put(l,`recheck ${x}: ${n} is no longer needed`);return join_(m,l)}
// What a note is for, read from how it starts: "not known yet, ..." is still to find out, "suggested, ..." waits for the maker's yes.
const UNKNOWN=/^(?:not (?:yet )?known|unknown|nobody knows)(?: yet)?\b[\s,.:]*/i,IDEA=/^suggested(?: by \w+)?\b[\s,.:]*(?:(?:but )?not agreed(?: to)?(?: yet)?\b[\s,.:]*)?/i;
const noteIs=i=>i.kind!=="note"?i.kind:/^danger\b/.test(i.name)?"warn":UNKNOWN.test(i.value)?"open":IDEA.test(i.value)?"idea":"note",gist=i=>{const k=noteIs(i);return k==="open"?i.value.replace(UNKNOWN,"")||"not known yet":k==="idea"?i.value.replace(IDEA,"")||i.value:i.value};
// The maker says yes to a suggestion: it becomes a choice, under the same name, so whatever rests on it still does.
function agree(m,n,day){const i=m.items.get(n),l=[...m.lines],v=gist(i);l[i.line]=i.as===n?`choice ${i.as} = ${v}${i.why?` ; ${i.why}`:""}`:`note ${i.as}: agreed, ${v}`;put(l,`changed ${n}: suggested to agreed ; ${day}`);return join_(m,l)}
const bringBack=(m,n)=>join_(m,without(m,without(m,m.lines,"gone",n),"what else fits",n));
// Words outside the map that name something which has changed since. The map can't correct these; it can point.
function staleWords(m){const out=[],hit=(t,w)=>w&&new RegExp("(^|[^a-z0-9.])"+w.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")+"(?![a-z0-9]|\\.\\d)").test(t);
 const ch=m.log.map(l=>l.match(/^changed (.+?): (.+?) to (.+?)(?: \(the reason was: .*)? ; /i)).filter(Boolean);
 for(const raw of(m.pre+"\n"+m.post).split("\n")){const t=raw.toLowerCase();if(!raw.trim()||/^\s*(#|```)/.test(raw))continue;
  const c=ch.find(c=>hit(t,low(c[1]))&&hit(t,low(c[2]))&&low(m.items.get(low(c[1]))?.value??"")!==low(c[2]));if(c)out.push({line:tidy(raw),name:low(c[1])});
  else for(const n of m.gone.keys())if(hit(t,n)){out.push({line:tidy(raw),name:n});break}}
 return out}
// The same file for the drawing tool (build.py), so the two can't hold different numbers.
function toBuild(m){const id={},used=new Set(),K={width:"w",wide:"w",depth:"d",deep:"d",height:"h",high:"h"};
 for(const i of m.items.values())if(i.kind==="size"||i.kind==="part"){let s=i.name.replace(/[^a-z0-9]+/g,"_").replace(/^(?=\d)|^_/,"n");while(used.has(s)||/^(min|max|abs|sqrt|sin|cos|tan|and|or|not|if|in|is|for|from|else|as)$/.test(s))s+="_";used.add(s);id[i.name]=s}
 const names=Object.keys(id).sort((a,b)=>b.length-a.length),E=t=>{let s=t.toLowerCase().replace(/×/g,"*").replace(/−/g,"-");names.forEach((n,k)=>{const r=n.replace(/[.*+?^${}()|[\]\\]/g,"\\$&"),part=m.items.get(n).kind==="part";
   s=s.replace(new RegExp("(^|[^a-z0-9_§])"+r+(part?"(?:\\.|'s | )\\s*(left|right|front|back|bottom|top|wide|deep|high|width|depth|height)\\b":"(?![a-z0-9_])"),"g"),(_,a,e)=>a+`§${k}§`+(part?"."+(K[e]||e):""))});return s.replace(/§(\d+)§/g,(_,k)=>id[names[k]])};
 const live=n=>!m.gone.has(n),sizes={};for(const s of m.d.sizes){const i=m.items.get(s.name);sizes[id[s.name]]={name:s.name,v:s.plain?+s.text:E(s.text),...(s.plain?{from:s.from}:{}),...(s.range?{range:s.range}:{}),why:[s.why,i.tol?`plus or minus ${i.tol}`:""].filter(Boolean).join("; ")}}
 return{title:m.d.title,version:String(1+m.log.filter(l=>/^changed/i.test(l)).length),units:m.d.units,depth:"make it",for:"made from the project map",sizes,
  not_drawn:[...[...m.items.values()].filter(i=>i.kind==="choice"&&live(i.name)).map(i=>`choice: ${i.name} is ${i.value}`),...[...m.recheck].map(([n,w])=>`look again at ${n}: ${w}`)],
  parts:m.d.parts.filter(p=>live(p.name)).map(p=>({id:id[p.name],name:p.name,at:p.at.map(E),size:p.size.map(E),...(p.clear?{clear:true}:{})})),
  checks:m.d.checks.filter(c=>live(low(c.say))).map(c=>({say:c.say,test:`${E(c.a)} ${c.op} ${E(c.b)}`,why:m.items.get(low(c.say))?.why||""})),walk:[]}}
if(typeof module!=="undefined")module.exports={noteIs,gist,agree,loosen,readMap,solveMap,judge,touched,change,stillTrue,drop,bringBack,madeToFit,nothingElse,named,staleWords,toBuild,upstream,downstream,reach};
