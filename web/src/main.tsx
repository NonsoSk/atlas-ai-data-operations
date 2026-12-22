import React,{useEffect,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {QueryClient,QueryClientProvider,useQuery,useQueryClient} from '@tanstack/react-query';
import {Activity,ArrowLeftRight,ArrowUpRight,BarChart3,BookOpenCheck,Boxes,BriefcaseBusiness,CalendarDays,Check,CheckCircle2,ChevronDown,ChevronRight,ClipboardCheck,Clock3,Database,FlaskConical,FolderKanban,Gauge,GitPullRequest,Landmark,LayoutDashboard,ListChecks,Menu,MessageSquareText,PanelLeftClose,Search,ShieldAlert,ShieldCheck,SlidersHorizontal,UsersRound,Wallet,Workflow,X} from 'lucide-react';
import Dashboard from './Dashboard';
import Modules from './Modules';
import {api,Row,roleNames,human,Err,Busy,Panel,initialChartCutoff} from './shared';
import './style.css';
const labels:Record<string,string>={dashboard:'Overview',requirements:'Client briefs',projects:'Projects',workforce:'Workforce',tasks:'Task queue',review:'Review workspace',quality:'Quality assurance',adjudication:'Adjudication',benchmark:'Agent benchmarks',finance:'Finance & planning',incidents:'Risk & incidents',datasets:'Dataset releases',client:'Client portal',assistant:'Operations assistant',audit:'Audit trail'};
const icons:Record<string,any>={dashboard:LayoutDashboard,requirements:BookOpenCheck,projects:FolderKanban,workforce:UsersRound,tasks:ListChecks,review:ClipboardCheck,quality:ShieldCheck,adjudication:GitPullRequest,benchmark:FlaskConical,finance:Wallet,incidents:ShieldAlert,datasets:Database,client:BriefcaseBusiness,assistant:MessageSquareText,audit:Clock3};
const sections=[['Workspace','dashboard','requirements','projects','workforce','tasks'],['Quality & delivery','review','quality','adjudication','benchmark','incidents','datasets'],['Administration','finance','client','assistant','audit']];
function loc(){const p=new URLSearchParams(location.hash.slice(1));return {slug:p.get('view')||'dashboard',record:Number(p.get('id'))||undefined,project:Number(p.get('project'))||1,q:p.get('q')||''};}
function change(slug:string,project:number,id?:number,q?:string){location.hash=new URLSearchParams({view:slug,project:String(project),...(id?{id:String(id)}:{}),...(q?{q}:{})}).toString();}
function Brand(){return <div className="brand"><img src="/atlas.svg" width="35" height="35" alt=""/><span>Atlas</span></div>}
function App(){
 const qc=useQueryClient(),[nav,setNav]=useState(loc()),[mobile,menu]=useState(false),[switcher,sw]=useState(false),[search,searching]=useState(false),[keyword,kw]=useState(''),[msg,notify]=useState(''),[authError,authErr]=useState<any>(),[cutoff,setCutoff]=useState(initialChartCutoff),[dateBox,dates]=useState(false),[booting,boot]=useState(false);
 const [online,setOnline]=useState(()=>navigator.onLine);
 useEffect(()=>{
   const connectivity=()=>{setOnline(navigator.onLine);if(navigator.onLine)void qc.invalidateQueries()};
   window.addEventListener('online',connectivity);window.addEventListener('offline',connectivity);
   return ()=>{window.removeEventListener('online',connectivity);window.removeEventListener('offline',connectivity)};
 },[qc]);
 const toggleRef=useRef<HTMLButtonElement>(null);
 const navRef=useRef<HTMLElement>(null);
 const [narrow,setNarrow]=useState(()=>matchMedia('(max-width:820px)').matches);
 useEffect(()=>{
   const query=matchMedia('(max-width:820px)');
   const resize=()=>{setNarrow(query.matches);if(!query.matches)menu(false)};
   query.addEventListener('change',resize);return ()=>query.removeEventListener('change',resize);
 },[]);
 useEffect(()=>{
   if(!mobile)return;
   navRef.current?.querySelector<HTMLElement>('nav button.active,nav button')?.focus();
   const keyboard=(event:KeyboardEvent)=>{
     if(event.key==='Escape'){event.preventDefault();menu(false);toggleRef.current?.focus();}
     if(event.key==='Tab'){
       const buttons=navRef.current?.querySelectorAll<HTMLButtonElement>('button');
       if(!buttons?.length)return;
       const first=buttons[0],last=buttons[buttons.length-1];
       if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus();}
       if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}
     }
   };
   window.addEventListener('keydown',keyboard);return ()=>window.removeEventListener('keydown',keyboard);
 },[mobile]);
 useEffect(()=>{if(navRef.current)navRef.current.inert=narrow&&!mobile});
 const health=useQuery({queryKey:['health'],queryFn:()=>api('/health'),retry:false,refetchInterval:30000});
 const me=useQuery({queryKey:['me'],queryFn:()=>api('/me'),retry:false});
 const projects=useQuery({queryKey:['projects',me.data?.user?.id],queryFn:()=>api('/projects'),enabled:!!me.data});
 const links=(me.data?.modules||[]).map((v:any)=>typeof v==='string'?v:v.slug||v.id);const user=me.data?.user||{};const projs=projects.data?.rows||[];const project=projs.some((p:Row)=>p.id===nav.project)?nav.project:(projs[0]?.id||1);const name=projs.find((p:Row)=>p.id===project)?.name||'Workspace';const slug=links.includes(nav.slug)?nav.slug:(links[0]||'dashboard');
 const go=(s:string,id?:number)=>{change(s,project,id);menu(false)};
 useEffect(()=>{const on=()=>setNav(loc());window.addEventListener('hashchange',on);return()=>window.removeEventListener('hashchange',on)},[]);
 useEffect(()=>{const key=(e:KeyboardEvent)=>{if((e.metaKey||e.ctrlKey)&&e.key==='k'){e.preventDefault();searching(v=>!v)}};window.addEventListener('keydown',key);return()=>window.removeEventListener('keydown',key)},[]);
 useEffect(()=>{if(msg){const t=setTimeout(()=>notify(''),4500);return()=>clearTimeout(t)}},[msg]);
 async function login(role:string,password?:string){boot(true);authErr(null);try{await api(health.data?.local_demo?'/demo-login':'/login',{role,password});await qc.cancelQueries();qc.clear();await qc.fetchQuery({queryKey:['me'],queryFn:()=>api('/me')});change('dashboard',1);sw(false);menu(false);}catch(e){authErr(e)}finally{boot(false)}}
 if(health.isPending||me.isPending)return <div className="loginPage"><Brand/><Busy/></div>;
 if(!me.data){return <div className="loginPage"><div className="loginCard"><Brand/><div className="eyebrow"><i/> LOCAL OPERATIONS WORKSPACE</div><h1>Enter Atlas</h1><p>Open a scoped session to explore the Northstar engagement.</p><form onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);login(String(f.get('role')),String(f.get('password')||''))}}><label>Demo role<select name="role">{Object.entries(roleNames).sort(([a],[b])=>a==='lead'?-1:b==='lead'?1:0).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>{!health.data?.local_demo&&<label>Password<input type="password" name="password" required autoComplete="current-password"/></label>}<button className="primary" disabled={booting}>{booting?'Opening workspace…':'Open workspace'}<ArrowUpRight size={16}/></button></form>{(authError||health.error)&&<Err error={authError||health.error}/>}<span className="demoPill"><i/>Synthetic data • Portfolio simulation</span></div></div>}
 return <div className="shell">{mobile&&<button className="scrim" aria-label="Close navigation" onClick={()=>menu(false)}/>}<aside ref={navRef} id="workspace-nav" aria-label="Workspace navigation" className={mobile?'side mobileOpen':'side'}><div className="brandBlock"><Brand/><span className="workspaceType">OPERATIONS</span></div><nav>{sections.map(([g,...items])=>{const valid=items.filter(x=>links.includes(x));return !!valid.length&&<div className="navGroup" key={g}><h2>{g}</h2>{valid.map(s=>{const Icon=icons[s];return <button key={s} title={labels[s]} className={s===slug?'active':''} onClick={()=>go(s)}><Icon size={17}/>{labels[s]}{s===slug&&<i/>}</button>})}</div>})}</nav><button className="account" onClick={()=>{menu(false);sw(true)}}><span className="avatar">{String(user.name||'Atlas').split(' ').map(x=>x[0]).slice(0,2).join('')}</span><span><strong>{user.name}</strong><small>{roleNames[user.role]||human(user.role)}</small></span><ChevronDown size={15}/></button></aside>
 <main><header className="top"><button ref={toggleRef} className="icon hamburger" aria-label="Open navigation" aria-expanded={mobile} aria-controls="workspace-nav" onClick={()=>menu(true)}><Menu size={20}/></button><div className="crumb"><Boxes size={16}/> Workspace <ChevronRight size={13}/> <b>{labels[slug]}</b></div><div className="topRight"><button className="searchTop" aria-label="Search workspace" onClick={()=>{kw('');searching(true)}}><Search size={15}/><span>Search workspace</span><kbd>⌘ K</kbd></button><span className="demoPill"><i/> Synthetic data • Portfolio simulation</span></div></header>
 <div className="content">{(!online||health.isError)&&<p className="connectionNotice" role="status">{!online?'Offline. Reconnect to refresh data or save changes.':'Atlas service unavailable. Displayed records may be out of date.'}</p>}<div className="scopeBar"><div className="projectSelect"><span className="projIcon"><Workflow size={16}/></span><select aria-label="Project" value={project} onChange={e=>change(slug,+e.target.value)}>{projs.map((p:Row)=><option key={p.id} value={p.id}>{p.name}</option>)}</select></div>{slug==='dashboard'&&<button className="dateBtn" onClick={()=>dates(true)}><CalendarDays size={15}/>{new Date(cutoff+'T12:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})}<ChevronDown size={13}/></button>}</div>
 {projects.error?<Err error={projects.error} retry={projects.refetch}/>:!projs.length?<Busy/>:slug==='dashboard'?<Dashboard key={project} project={project} cutoff={cutoff} go={go}/>:<Modules key={slug+'-'+project} slug={slug} project={project} record={nav.record} go={go} searchTerm={nav.q} notify={notify}/>}
 <footer><span className={!online||health.isError?'disconnected':undefined}><i/>{!online?'Offline workspace':health.isError?'Service unavailable':'Local workspace'}</span><span>Atlas · {name}</span></footer></div></main>
 {msg&&<div className="toast" role="status"><CheckCircle2 size={16}/>{msg}</div>}
 {switcher&&<Panel title="Session" onClose={()=>sw(false)}><p className="muted">Signed in as {user.name} · {roleNames[user.role]}.</p>{health.data?.local_demo&&<><h3>Open a demo session</h3><div className="roleList">{Object.entries(roleNames).map(([k,v])=><button key={k} className="outline" disabled={booting} onClick={()=>login(k)}>{v}{k===user.role&&<Check size={14}/>}</button>)}</div></>}{authError&&<Err error={authError}/>}<button className="textBtn" onClick={async()=>{await api('/logout',{});sw(false);qc.clear();await me.refetch()}}>Sign out</button></Panel>}
 {search&&<Panel title="Search workspace" onClose={()=>searching(false)}><label>Module or task title<input data-dialog-autofocus autoFocus value={keyword} onChange={e=>kw(e.target.value)}/></label><div className="roleList">{links.filter((s:string)=>labels[s]?.toLowerCase().includes(keyword.toLowerCase())).map((s:string)=><button key={s} className="outline" onClick={()=>{searching(false);go(s)}}>{labels[s]}<ChevronRight size={14}/></button>)}{links.includes('tasks')&&keyword&&<button className="primary" onClick={()=>{searching(false);change('tasks',project,undefined,keyword)}}>Search tasks for “{keyword}”</button>}</div></Panel>}
 {dateBox&&<Panel title="Chart reporting cutoff" onClose={()=>dates(false)}><form onSubmit={e=>{e.preventDefault();setCutoff(String(new FormData(e.currentTarget).get('cutoff')));dates(false)}}><label>Inclusive UTC date<input type="date" name="cutoff" defaultValue={cutoff} required/></label><button className="primary">Apply cutoff</button></form></Panel>}</div>
}
const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:10000,refetchOnWindowFocus:false}}});
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><App/></QueryClientProvider>);
