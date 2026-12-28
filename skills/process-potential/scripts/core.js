// Reads the short text, does the sums, finds clashes. No page code here, so it can be tested alone.
const SIDES={left:[0,0],right:[0,1],front:[1,0],back:[1,1],bottom:[2,0],top:[2,1],wide:[0,2],deep:[1,2],high:[2,2]};
const SURE={measured:"measured",printed:"from a label",chosen:"chosen",suggested:"Claude's suggestion",guess:"a guess",undecided:"not decided"};
const nice=v=>String(+(+v).toFixed(2));
function split(s,re){const out=[];let d=0,cur="";for(let i=0;i<s.length;i++){const c=s[i];if(c==="(")d++;if(c===")")d--;const m=d===0&&s.slice(i).match(re);if(m){out.push(cur.trim());cur="";i+=m[0].length-1}else cur+=c}out.push(cur.trim());return out}
function parse(text){const d={title:"Untitled",units:"mm",sizes:[],parts:[],checks:[],asks:[],bad:[]};
 text.split(/\r?\n/).forEach((raw,n)=>{const line=raw.replace(/^[\s*\-•]+/,"").replace(/\*\*|`/g,"").trim();if(!line||/^(#|```|\/\/)/.test(raw.trim()))return;
  const fail=why=>d.bad.push(`Line ${n+1}, "${line.slice(0,60)}": ${why}`);let m;
  if(m=line.match(/^(?:thing|title)\s*:\s*(.+)/i))d.title=m[1];
  else if(m=line.match(/^units?\s*:\s*(\w+)/i))d.units=m[1];
  else if(m=line.match(/^ask\s*:?\s*(.+)/i))d.asks.push(m[1]);
  else if(m=line.match(/^size\s+(.+?)\s*=\s*(.+)$/i)){const name=m[1].trim().toLowerCase();let v=m[2],why="",from="",range=null;
   const w=v.match(/^(.*?)\s*(?:;|--|—|#|\bbecause\b)\s*(.+)$/);if(w){v=w[1];why=w[2]}
   const r=v.match(/\(?\s*(-?[\d.]+)\s*(?:\.\.+|to|–)\s*(-?[\d.]+)\s*\)?/);if(r){range=[+r[1],+r[2]].sort((a,b)=>a-b);v=v.replace(r[0]," ")}
   const f=v.match(/[(,]?\s*\b(measured|printed|chosen|suggested|guess(?:ed)?|undecided)\b\s*\)?/i);if(f){from=f[1].toLowerCase().replace("guessed","guess");v=v.replace(f[0]," ")}
   v=v.replace(/\b(mm|cm|in|inches)\b/gi," ").replace(/[,\s]+$/,"").trim();if(!v&&range)v=String((range[0]+range[1])/2);
   if(d.sizes.some(s=>s.name===name))return fail("this size is there twice");
   const plain=/^-?[\d.]+$/.test(v);d.sizes.push({name,text:v,plain,from:from||(plain?"guess":"worked out"),said:!!from||!plain,range,why})}
  else if(m=line.match(/^part\s+(.+?)\s*:\s*(.+?)\s+at\s+(.+)$/i)){let name=m[1].trim().toLowerCase(),clear=/\(?\bclear\b\)?/.test(name);name=name.replace(/\s*\(?\bclear\b\)?/,"").trim();
   const size=split(m[2],/^\s+[x×]\s+|^×/),at=split(m[3],/^\s*,\s*/);
   if(size.length!==3||at.length!==3)return fail("a part needs three sizes and three starting points");
   if(d.parts.some(p=>p.name===name))return fail("this part is there twice");d.parts.push({name,size,at,clear})}
  else if(m=line.match(/^check\s+(.+?)\s*:\s*(.+?)\s*(<=|>=|≤|≥|<|>)\s*(.+)$/i))d.checks.push({say:m[1],a:m[2],op:m[3].replace("≤","<=").replace("≥",">="),b:m[4].replace(/\s*(;|--|—|#).*$/,"")});
  else fail("I don't know this kind of line")});return d}
function solve(d,change={}){const names=[...d.sizes.map(s=>["s",s.name]),...d.parts.map(p=>["p",p.name])].sort((a,b)=>b[1].length-a[1].length),cache={},busy=new Set(),err=[];
 const size=n=>{if(n in change)return change[n];const k="s"+n;if(k in cache)return cache[k];if(busy.has(k))throw Error(`"${n}" is worked out from itself`);busy.add(k);try{return cache[k]=run(d.sizes.find(s=>s.name===n).text)}finally{busy.delete(k)}};
 const edge=(n,ax,w)=>{const p=d.parts.find(p=>p.name===n);const one=(t,k)=>{const c=n+k+ax;if(c in cache)return cache[c];if(busy.has(c))throw Error(`"${n}" is placed from itself`);busy.add(c);try{return cache[c]=run(t)}finally{busy.delete(c)}};return w===0?one(p.at[ax],"@"):w===2?one(p.size[ax],"#"):one(p.at[ax],"@")+one(p.size[ax],"#")};
 function run(src){const s=String(src).toLowerCase();let i=0;const ws=()=>{while(s[i]===" ")i++},eat=c=>{ws();if(s.startsWith(c,i)){i+=c.length;return true}return false};
  const add=()=>{let v=mul();for(;;){if(eat("+"))v+=mul();else if(eat("-")||eat("−"))v-=mul();else return v}},mul=()=>{let v=one();for(;;){if(eat("*")||eat("×"))v*=one();else if(eat("/"))v/=one();else return v}};
  const one=()=>{ws();if(eat("-"))return-one();if(eat("(")){const v=add();if(!eat(")"))throw Error(`a bracket is open in "${src}"`);return v}
   const m=s.slice(i).match(/^\d*\.?\d+/);if(m){i+=m[0].length;return+m[0]}
   for(const f of["min","max"])if(s.slice(i).match(new RegExp("^"+f+"\\s*\\("))){i+=f.length;eat("(");const a=[add()];while(eat(","))a.push(add());eat(")");return Math[f](...a)}
   for(const[k,n]of names)if(s.startsWith(n,i)&&!/[a-z0-9_]/.test(s[i+n.length]||" ")){const e=s.slice(i+n.length).match(/^(?:\.|'s | )\s*(left|right|front|back|bottom|top|wide|deep|high|width|depth|height)\b/);
     if(e&&d.parts.some(p=>p.name===n)){i+=n.length+e[0].length;const q=SIDES[{width:"wide",depth:"deep",height:"high"}[e[1]]||e[1]];return edge(n,...q)}
     if(k==="s"){i+=n.length;return size(n)}}
   throw Error(`I can't find "${s.slice(i,i+24)}" in this file`)};
  const v=add();ws();if(i<s.length)throw Error(`I stopped at "${s.slice(i,i+20)}"`);if(!isFinite(v))throw Error("that sum has no answer");return v}
 const out={sizes:{},boxes:[],checks:[],err};
 for(const s of d.sizes)try{out.sizes[s.name]=size(s.name)}catch(e){err.push(`${s.name}: ${e.message}`)}
 for(const p of d.parts)try{const box=[0,1,2].map(a=>{const l=edge(p.name,a,0);return[l,l+edge(p.name,a,2)]});if(box.some(b=>b[1]<=b[0]))throw Error("one of its sizes is zero or less");out.boxes.push({name:p.name,clear:p.clear,box})}catch(e){err.push(`${p.name}: ${e.message}`)}
 for(const c of d.checks)try{const a=run(c.a),b=run(c.b),ok={"<=":a<=b+1e-6,">=":a>=b-1e-6,"<":a<b,">":a>b}[c.op];out.checks.push({say:c.say,ok,sum:`${nice(a)} ${c.op.replace("<=","≤").replace(">=","≥")} ${nice(b)}`})}catch(e){err.push(`${c.say}: ${e.message}`)}
 out.clashes=clashes(out.boxes);out.ok=!err.length&&!out.clashes.length&&out.checks.every(c=>c.ok);return out}
const lap=(p,q)=>p.box.map((a,i)=>Math.min(a[1],q.box[i][1])-Math.max(a[0],q.box[i][0]));
function clashes(B){const out=[],eps=1e-4*Math.max(1,...B.flatMap(b=>b.box.map(x=>x[1]-x[0])));for(let i=0;i<B.length;i++)for(let j=i+1;j<B.length;j++){const m=Math.min(...lap(B[i],B[j]));if(m>eps)out.push({a:B[i].name,b:B[j].name,by:m})}return out}
// ---- comparing two versions: what each part touches matters more than what moved
const EPS=.01,meet=(p,q)=>{const l=lap(p,q),m=Math.min(...l);return m>EPS?["runs",m]:m>-EPS&&l.filter(v=>v>EPS).length>1?["touch",0]:["apart",Math.max(0,-m)]};
function compare(A,B){const out=[],find=(L,n)=>L.find(p=>p.name===n),both=B.filter(p=>find(A,p.name)),len=b=>b[1]-b[0];
 for(const p of A)if(!find(B,p.name))out.push({look:true,who:[p.name],say:`The ${p.name} is gone.`});
 for(const p of B)if(!find(A,p.name))out.push({look:true,who:[p.name],say:`The ${p.name} is new.`});
 both.forEach((p,i)=>both.slice(i+1).forEach(q=>{const[a]=meet(find(A,p.name),find(A,q.name)),[b,by]=meet(p,q);if(a===b)return;const n=`The ${p.name} and the ${q.name}`;
  out.push({look:true,who:[p.name,q.name],say:b==="runs"?`${n} now run into each other by ${nice(by)}.`:b==="touch"?`${n} now touch.`:a==="touch"?`${n} used to touch and don’t now.`:`${n} no longer run into each other.`})}));
 for(const p of both){const o=find(A,p.name),s=["wide","deep","high"].map((w,i)=>Math.abs(len(p.box[i])-len(o.box[i]))>EPS?`${nice(len(o.box[i]))} to ${nice(len(p.box[i]))} ${w}`:"").filter(Boolean);
  const m=[["right","left"],["back","forward"],["up","down"]].map((w,i)=>{const v=p.box[i][0]-o.box[i][0];return Math.abs(v)>EPS?`${nice(Math.abs(v))} ${w[v>0?0:1]}`:""}).filter(Boolean);
  if(s.length)out.push({who:[p.name],say:`The ${p.name} went from ${s.join(" and ")}${m.length?`, and moved ${m.join(" and ")}`:""}.`});else if(m.length)out.push({who:[p.name],say:`The ${p.name} moved ${m.join(" and ")}.`})}
 return out}
// Sizes that nothing in the design uses. A drawing can look finished while ignoring one.
function unused(d){const names=[...d.sizes,...d.parts].map(x=>x.name).sort((a,b)=>b.length-a.length),used=new Set();
 for(let t of[...d.sizes.map(s=>s.text),...d.parts.flatMap(p=>[...p.size,...p.at]),...d.checks.flatMap(c=>[c.a,c.b])]){t=t.toLowerCase();for(const n of names)if(t.includes(n)){used.add(n);t=t.split(n).join("|")}}
 return d.sizes.filter(s=>!used.has(s.name)).map(s=>s.name)}
// ---- planting one mistake a builder could really make
function plant(B,rnd=Math.random){const pick=a=>a[Math.floor(rnd()*a.length)],eps=1e-3*Math.max(...B.flatMap(b=>b.box.map(x=>x[1]-x[0]))),thin=b=>Math.min(...b.box.map(x=>x[1]-x[0]));
 const pairs=[];B.forEach((p,i)=>B.forEach((q,j)=>{if(i===j)return;const l=lap(p,q),a=l.findIndex(v=>Math.abs(v)<=eps);if(a>=0&&l.every((v,k)=>k===a||v>eps))pairs.push([i,j,a,p.box[a][0]>=q.box[a][1]-eps?0:1])}));
 const copy=()=>B.map(b=>({...b,box:b.box.map(x=>[...x])})),kind=pick(["short","clash","gone","short","clash"]);
 if(kind==="gone"||!pairs.length){const p=pick(B);return{kind:"gone",who:[p.name],boxes:copy().filter(b=>b.name!==p.name),told:`The ${p.name} was missing.`}}
 const[i,j,a,s]=pick(pairs),N=copy(),t=Math.min(thin(B[j]),(B[i].box[a][1]-B[i].box[a][0])/2),x=N[i].box[a],way=["left to right","front to back","up and down"][a];
 if(kind==="short"){x[s]+=s?-t:t;return{kind,who:[B[i].name,B[j].name],boxes:N,told:`The ${B[i].name} stopped ${nice(t)} short of the ${B[j].name}, ${way}.`}}
 x[s]+=s?t:-t;return{kind,who:[B[i].name,B[j].name],boxes:N,told:`The ${B[i].name} ran ${nice(t)} into the ${B[j].name}, ${way}.`}}
if(typeof module!=="undefined")module.exports={parse,solve,plant,clashes,compare,unused};
