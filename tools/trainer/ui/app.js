'use strict';
const $ = id => document.getElementById(id);
const node = (tag, text) => Object.assign(document.createElement(tag), {textContent:text});
const message = text => $('msg').textContent = text;
const fail = e => message(e.message);
const fixed = n => n == null ? '—' : n.toFixed(4);
let session, report, active, busy=false, lastPlots='', previous='', lastHistory='';
async function api(path, data={}, image=false) {
  const res = await fetch('/'+path,{method:'POST', headers:{'X-Session':session.key},body:JSON.stringify(data)});
  if (!res.ok) throw new Error((await res.json()).error);
  return image ? URL.createObjectURL(await res.blob()) : res.json();
}
function table(id, headers, rows) {
  const t=document.createElement('table');
  [headers,...rows].forEach((items,i)=>{
    const tr=t.insertRow();
    for(const value of items){
      const cell=node(i?'td':'th','');
      cell.append(value);
      tr.append(cell);
    }
  });
  $(id).replaceChildren(t);
}
function buttons(){
  $('start').disabled=busy||!!active||!report||!!report.errors.length;
  $('audit').disabled=busy;
  $('export').disabled=busy||!!active;
  $('stop').disabled=!active||busy||active!==$('run').value;
}
function reset(){
  report=null;
  $('exportResult').textContent='';
  $('preview').hidden=$('issues').hidden=true;
  $('distribution').replaceChildren();
  $('hint').textContent='請檢查目前的資料夾。';
  buttons();
}
$('root').oninput=reset;
$('export').onclick=async()=>{
  busy=true; buttons(); message('');
  $('root').disabled=true;
  const out=$('exportResult');
  out.textContent='重新核對圖片與標註，正在建立 ZIP…';
  try{
    const data=await api('export',{root:$('root').value});
    out.textContent=[
      '已匯出 '+data.train+' 張訓練圖、'+data.val+' 張驗證圖',
      ...data.warnings.map(w=>'警告　'+w),
      data.path,
      'SHA-256  '+data.sha256,
      '將 ZIP 放入私人雲端硬碟 NarutoAR 資料夾，再於 Colab 開啟 tools/colab/NarutoAR_Trainer.ipynb。'
    ].join('\n');
  }catch(e){out.textContent='匯出失敗，請按「檢查資料」查看詳情。';fail(e)}
  finally{busy=false;$('root').disabled=false;buttons()}
};
$('audit').onclick=async()=>{
  busy=true; reset(); message('');
  $('hint').textContent='正在檢查影像、標註和跨組重複…';
  $('root').disabled=true;
  try{
    report=await api('audit',{root:$('root').value});
    const {counts,errors,warnings,samples,root}=report;
    $('root').value=root;
    $('hint').textContent='有效 '+samples.length+' 張　錯誤 '+errors.length+'　警告 '+warnings.length;
    $('issues').hidden=!(errors.length+warnings.length);
    $('issues').textContent=[...errors,...warnings].join('\n');
    table('distribution',['類別','Train','Val','Test'],session.labels.map((name,i)=>[name,...Object.values(counts).map(nums=>{
      const span=node('span','');
      span.append(Object.assign(node('meter',''),{max:Math.max(1,...nums),value:nums[i]}),nums[i]);
      return span;
    })]));
    $('sample').replaceChildren(...samples.map((v,i)=>new Option(session.labels[v.label]+' · '+v.split+' / '+v.name,i)));
    $('preview').hidden=!samples.length;
    if(samples.length) await preview();
  }catch(e){$('hint').textContent='檢查未完成'; fail(e)}
  finally{busy=false; $('root').disabled=false; buttons()}
};
let previewId=0;
async function preview(){
  const id=++previewId;
  const url=await api('preview',{root:report.root,index:$('sample').selectedIndex},true);
  if(id!==previewId) return URL.revokeObjectURL(url);
  URL.revokeObjectURL($('photo').src);
  $('photo').src=url;
}
$('sample').onchange=()=>preview().catch(fail);
for(const [id,step] of [['prev',-1],['next',1]]) $(id).onclick=()=>{
  const s=$('sample');
  s.selectedIndex=(s.selectedIndex+s.length+step)%s.length;
  s.onchange();
};
async function command(action,data){
  busy=true; buttons(); message('');
  try{
    const result=await api(action,data);
    if(result.id) previous=result.id;
    if(action==='stop') message('已要求停止，等待本輪驗證及權重寫入完成。');
    await refresh();
  }catch(e){ fail(e) }
  finally{busy=false;buttons()}
}
$('config').onsubmit=e=>{
  e.preventDefault();
  if(!report || busy || active) return;
  const data={root:report.root};
  for(const f of e.target.elements) if(f.name)
    data[f.name]=f.type==='checkbox'?f.checked:f.type==='number'?f.valueAsNumber:f.value;
  command('start',data);
};
$('resume').onclick=()=>command('resume',{id:$('run').value});
$('stop').onclick=()=>command('stop',{id:active});
const names=['Epoch','Box','Cls','DFL','Precision','Recall','mAP50','mAP50-95'];
function chart(id,rows,indices){
  const canvas=$(id), c=canvas.getContext('2d');
  canvas.hidden=!rows.length;
  c.clearRect(0,0,600,210);
  if(!rows.length)return;
  const max=id==='scores'?1:Math.max(.01,...rows.flatMap(r=>indices.map(i=>r[i])));
  c.font='16px monospace'; c.fillStyle='#bbb';
  c.fillText(max.toFixed(2),0,46); c.fillText('0',0,186);
  c.fillText('Epoch '+rows.at(-1)[0],470,207);
  for(let y=42;y<=182;y+=35)c.fillRect(54,y,540,1);
  indices.forEach((k,j)=>{
    c.fillStyle=c.strokeStyle=['#e2b76d','#78d4c0','#fa8373','#9baff9'][j];
    c.fillText(names[k],54+j*135,18);
    c.beginPath();c.lineWidth=2;
    rows.forEach((row,i)=>{
      const x=54+540*i/Math.max(1,rows.length-1),y=182-140*row[k]/max;
      c.lineTo(x,y);
      if(rows.length===1)c.fillRect(x,y,4,4);
    });
    c.stroke();
  });
}
let seq=0;
async function refresh(){
  const token=++seq;
  const {history,active:running,now}=await api('state');
  if(token!==seq)return;
  active=running;
  $('connection').textContent=active?'訓練程序運行中':'● 本機已連線';
  const list=$('run');
  if(!history.length){
    $('history').textContent='尚無模型';
    lastHistory='[]';
  }
  const selected=previous||list.value||active;
  previous='';
  if(lastHistory!==JSON.stringify(history)){
    list.replaceChildren(...history.map(h=>new Option(h.id+' · '+h.settings.model,h.id)));
    if(history.some(h=>h.id===selected)) list.value=selected;
    table('history',['紀錄','模型','狀態','Epoch','Precision','Recall','mAP50','mAP50-95'],
      history.map(h=>[h.id,h.settings.model,h.status.state||'啟動中',h.status.epoch||0,
        ...['precision','recall','map50','map'].map(k=>fixed(h.summary[k]))]));
    lastHistory=JSON.stringify(history);
  }
  buttons();
  const h=history.find(h=>h.id===list.value);
  for(const id of ['loss','scores'])$(id).hidden=!h;
  if(!h)return;
  const {id,status:s,settings:cfg,summary}=h;
  $('params').textContent=h.root+'　'+Object.entries(cfg).map(([k,v])=>k+'='+v).join('　');
  $('resume').disabled=!!active||s.state!=='已暫停';
  const d=await api('detail',{id});
  if(token!==seq||id!==list.value)return;
  $('state').textContent=s.state||'啟動中';
  const epoch=s.epoch||0,elapsed=Math.round((s.end||now)-(s.start||now)), done=epoch-(s.initial||0);
  const eta=done>0&&!s.end?Math.round(elapsed*(cfg.epochs-epoch)/done)+' s':'—';
  $('progress').textContent='Epoch '+epoch+' / '+cfg.epochs+'　已用 '+elapsed+' s　預估剩餘 '+eta+
    '　保留顯存 '+(s.vram??'—')+' MiB　'+(s.error||'');
  $('bar').value=100*epoch/cfg.epochs;
  $('metrics').replaceChildren(...(d.curves.at(-1)||[]).slice(1).map((v,i)=>node('span',names[i+1]+' '+fixed(v))));
  chart('loss',d.curves,[1,2,3]);chart('scores',d.curves,[4,5,6,7]);
  $('log').hidden=!d.log;
  if($('log').textContent!==d.log){$('log').textContent=d.log;$('log').scrollTop=$('log').scrollHeight}
  $('ap').textContent=summary.ap?'驗證集 AP50–95　'+Object.entries(summary.ap).map(([k,v])=>k+' '+fixed(v)).join('　'):'';
  const key=id+JSON.stringify(d.plots)+s.state;
  if(lastPlots!==key){
    const images=await Promise.all(d.plots.map(async file=>Object.assign(node('img',''),{src:await api('plot',{id,file},true),alt:file})));
    if(token!==seq){images.forEach(i=>URL.revokeObjectURL(i.src));return}
    for(const i of $('plots').children)URL.revokeObjectURL(i.src);
    $('plots').replaceChildren(...images);lastPlots=key;
  }
}
$('run').onchange=()=>refresh().catch(fail);
async function poll(){
  try{await refresh()}catch(e){$('connection').textContent='連線異常';fail(e)}
  setTimeout(poll,1800);
}
fetch('/init').then(r=>r.json()).then(data=>{
  session=data;$('root').value=data.root;
  for(const [k,v] of Object.entries(data.env))$('env').append(node('span',k+'  '+(v||'不可用')));
  poll();
}).catch(fail);
