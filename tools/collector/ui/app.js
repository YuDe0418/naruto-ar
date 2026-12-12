'use strict';
const $ = id => document.getElementById(id);
const video = document.querySelector('video');
const glyphs = [...'子丑寅卯辰巳午未申酉戌亥','十字印','無結印'];
// Viewports into the original screenshot. Source coordinates are in pixels.
const cells = [
  [24,335,214,236],[240,336,214,236],[456,336,215,236],
  [25,591,215,236],[242,592,214,235],[459,592,215,236],
  [28,848,213,236],[242,849,214,235],[459,849,213,236],
  [29,1101,212,235],[244,1102,212,235],[459,1102,212,236]
];
const startBox = () => [.32,.22,.68,.81];
let box=startBox(), label=0, state, stream, phase='idle', frames=[], index=0, drag=null, run=0;
let ready=false, failed=false, live=null, lastPair=null, lastSeen=0;
const reviewing=()=>phase==='review'||phase==='saving';
const auto=()=>!isBg() && $('auto').checked;
const activeBox=()=>reviewing()?frames[index].box:auto()?live?.box||box:box;
const pending=()=>frames.filter(f=>f.pending).length;
const split = () => $('split').value;
const isBg = () => label===13;
const message = value => $('message').textContent=value;
const liveHint = () => isBg()?'拍攝空景或自然手勢，請避開有效結印。':auto()?'藍色為左手，橘色為右手。漏抓的照片會保留，拍完可手動修框。':'拖曳空白處畫框，拖框內移動，拉右下角縮放。';
function status(text,level=''){
  $('status').textContent=text;
  $('status').dataset.level=level;
}
function draw(){
  const review=reviewing(), current=review?frames[index]:null;
  const b=activeBox(), result=review?current.result:live;
  const level=result?.ok?2:result?.count?1:0;
  const rect=$('rect');
  rect.hidden=isBg()||!b;
  rect.classList.toggle('locked',auto()&&!review);
  rect.style.outlineColor=auto()&&(!review||!current.edited)?Hands.colors[level]:'#ffcf70';
  if (b) Object.assign(rect.style,{left:b[0]*100+'%',top:b[1]*100+'%',width:(b[2]-b[0])*100+'%',height:(b[3]-b[1])*100+'%'});
  Hands.render($('bones'),$('skeleton').checked&&!isBg()?result:null);
  if(isBg())status('無結印 · 空白標註');
  else if(review){
    if(current.pending)status('待修框 · '+(result?.count===1?'僅一手':result?.count?'超出邊界':'未抓到手'),level);
    else status(current.edited?'已手動修框':auto()?'雙手合併框':'手動畫框',current.edited||auto()?2:'');
  }else if(failed)status('追蹤不可用 · 手動畫框',0);
  else if(!ready)status('載入模型中…');
  else if(!stream)status('等待鏡頭');
  else if(!auto())status('手動畫框');
  else status(['未偵測 · 保留供修框',result?.count===2?'靠近邊緣 · 請移入鏡頭':'一隻手 · 請調整姿勢','雙手定位 · 42 點'][level],level);
}
function detect(source){
  try{
    live=Hands.detect(source);
    if(live.ok){lastPair=live.box.slice();lastSeen=performance.now()}
  }catch(err){
    console.error(err);live=null;failed=true;ready=false;
    $('skeleton').checked=false;
    if(phase==='idle') $('auto').checked=false;
    $('auto').disabled=$('skeleton').disabled=true;
    message('追蹤中斷，請手動修框。重新整理頁面可重試。');
  }
  draw();
  return live;
}
async function initModel(){
  try{await Hands.load();ready=true}
  catch(e){
    console.error(e);failed=true;
    $('auto').checked=$('skeleton').checked=false;
  }
  if(phase==='idle')change('idle');
  let last=0,seen=-1;
  function loop(t){
    requestAnimationFrame(loop);
    if(!ready||!stream||video.readyState<2||document.hidden||reviewing()||isBg()||
       (!auto()&&!$('skeleton').checked)||t-last<65||seen===video.currentTime)return;
    last=t;seen=video.currentTime;
    detect(video);
  }
  requestAnimationFrame(loop);
}
function fit(){
  const preview=phase==='review'||phase==='saving';
  const source=preview?frames[index]:{w:video.videoWidth,h:video.videoHeight};
  const stage=$('stage');
  $('empty').hidden=preview||!!stream;
  $('feed').hidden=!preview&&!stream;
  if (!source.w) return;
  const bones=$('bones');
  if(bones.width!==source.w||bones.height!==source.h){bones.width=source.w;bones.height=source.h}
  const ratio=Math.min(stage.clientWidth/source.w,stage.clientHeight/source.h);
  Object.assign($('feed').style,{width:source.w*ratio+'px',height:source.h*ratio+'px'});
  $('size').textContent=source.w+' × '+source.h;
  draw();
}
function catalog(){
  const c=state.counts[split()];
  $('total').textContent=c.reduce((a,b)=>a+b,0)+' 張';
  [...$('grid').children].forEach((btn,i)=>{
    btn.classList.toggle('active',i===label);
    btn.setAttribute('aria-pressed',i===label);
    btn.querySelector('span').textContent=c[i];
  });
  $('dest').textContent='dataset/images/'+split();
  $('kanji').textContent=glyphs[label];
  $('en').textContent=(state.names[label]||'Background').toUpperCase();
  $('ref').hidden=label>=12;
  document.getElementById('cross').hidden=label!==12;
  $('ref').style.display=label<12?'block':'none';
  if(label<12){
    $('ref').setAttribute('viewBox',cells[label].join(' '));
    ['x','y','width','height'].forEach((k,i)=>$('cell').setAttribute(k,cells[label][i]));
  }
  $('hint').textContent=label===11?'原圖右下角局部被按鈕遮擋。':isBg()?'不畫框，輸出空白標註檔。':label>=12?'壬印與十字印共用同一類，雙手交叉成十字。':'讓雙手完整入框，框線貼近手指和手腕。';
  $('counter').textContent=['訓練','驗證','測試'][$('split').selectedIndex]+'集已存　'+c[label]+' 張';
  draw();
}
function reviewButtons(){
  const n=pending();
  $('pending').hidden=!n;
  $('pending').textContent='待修 '+n+' ›';
  $('save').disabled=phase==='saving'||n>0;
  $('save').title=n?'先修正或捨棄所有待修照片':'';
}
function change(next){
  drag=null;
  phase=next;
  const review=reviewing(), busy=next!=='idle';
  if(!busy&&failed)$('auto').checked=false;
  $('mode').textContent=review?'檢查標註':busy?'拍攝中':'取景';
  for(const e of document.querySelectorAll('#grid button,#split,#retry,#amount,#interval'))e.disabled=busy;
  $('auto').disabled=busy||!ready||isBg();
  $('skeleton').disabled=!ready||isBg();
  $('reset').disabled=isBg()||next==='capture'||next==='saving'||(!review&&auto());
  $('shoot').disabled=next==='capture'?false:!stream||(!ready&&auto())||next==='saving';
  $('shoot').textContent=next==='capture'?'停止並檢查':'開始拍攝';
  $('controls').hidden=review;
  $('review').hidden=!review;
  $('still').hidden=!review;
  $('timer').hidden=next!=='capture';
  for (const e of document.querySelectorAll('#review button')) e.disabled=next==='saving';
  if(review){
    $('still').src=frames[index].image;
    $('idx').textContent=(index+1)+' / '+frames.length;
    $('save').textContent='儲存 '+frames.length+' 張';
    $('prev').disabled ||= index===0;
    $('next').disabled ||= index===frames.length-1;
    reviewButtons();
    message(isBg()?'確認畫面沒有有效結印，再儲存。':frames[index].pending?'請拖曳重畫或調整框線，框住雙手。點「待修」可跳到下一張。':'請確認雙手都在框內，拖曳可單獨修正這張的框線。');
  } else if(!busy) message(liveHint());
  fit();
}
function unavailable(reason){
  stream=null;
  $('reason').textContent=reason;
  $('connection').textContent='未連線';
  $('connection').classList.remove('live');
  $('size').textContent='';
  if(phase==='capture'){endCapture();}
  $('shoot').disabled=true;
  fit();
}
async function camera(){
  $('retry').disabled=true;
  if(stream) stream.getTracks().forEach(t=>t.stop());
  stream=null;
  try{
    const s=await navigator.mediaDevices.getUserMedia({video:{width:{ideal:1280},height:{ideal:720}},audio:false});
    video.srcObject=s;
    await video.play();
    stream=s;
    s.getVideoTracks()[0].onended=()=>{if(stream===s)unavailable('鏡頭已中斷，請重新連接。')};
    $('connection').textContent='鏡頭已連線';
    $('connection').classList.add('live');
    change('idle');
  }catch(e){
    if(video.srcObject) video.srcObject.getTracks().forEach(t=>t.stop());
    unavailable(e.name==='NotAllowedError'?'請允許網站使用相機，再按「重連鏡頭」。':'請確認已連接相機並關閉其他使用鏡頭的程式，再按「重連鏡頭」。');
  }finally{$('retry').disabled=false}
}
const clamp=(n,lo=0,hi=1)=>Math.max(lo,Math.min(n,hi));
function point(event){
  const rect=$('feed').getBoundingClientRect();
  return [clamp((event.clientX-rect.left)/rect.width),clamp((event.clientY-rect.top)/rect.height)];
}
function updateBox(b){
  if(phase==='review'){
    const f=frames[index];f.box=b;f.edited=true;
    if(f.pending){f.pending=false;reviewButtons();message('這張已修正，確認框線完整包住雙手後再儲存。')}
  }
  else box=b;
  draw();
}
$('feed').onpointerdown=e=>{
  if(isBg()||(phase==='idle'&&auto())||!['idle','review'].includes(phase)||e.button!==0)return;
  $('feed').setPointerCapture(e.pointerId);
  drag={origin:point(e),b:activeBox().slice(),op:e.target.tagName==='I'?'scale':e.target.id==='rect'?'move':'new'};
};
$('feed').onpointermove=e=>{
  if(!drag)return;
  const [x,y]=point(e),[a,b]=drag.origin,[l,t,r,d]=drag.b;
  if(drag.op==='move'){
    const dx=clamp(x-a,-l,1-r),dy=clamp(y-b,-t,1-d);
    updateBox([l+dx,t+dy,r+dx,d+dy].map(n=>clamp(n)));
  }else if(drag.op==='scale')updateBox([l,t,clamp(x,l+.03),clamp(y,t+.03)]);
  else if(Math.min(Math.abs(x-a),Math.abs(y-b))>=.03)updateBox([Math.min(a,x),Math.min(b,y),Math.max(a,x),Math.max(b,y)]);
};
$('feed').onlostpointercapture=()=>drag=null;
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function endCapture(){
  run++;
  index=Math.max(0,frames.findIndex(f=>f.pending));
  change(frames.length?'review':'idle');
}
async function shoot(){
  if(phase==='capture'){endCapture();return}
  if(!stream||phase!=='idle')return;
  for(const key of ['amount','interval'])if(!$(key).reportValidity()||!$(key).value)return;
  const id=++run,count=$('amount').valueAsNumber,interval=$('interval').valueAsNumber*1000;
  frames=[];index=0;change('capture');
  message('請擺好手勢。中途停止會保留已拍攝的照片。');
  for(let n=3;n>0;n--){
    $('timer').textContent=n;
    await sleep(1000);
    if(id!==run)return;
  }
  const canvas=document.createElement('canvas');
  const ctx=canvas.getContext('2d');
  for(let i=0;i<count;i++){
    if(id!==run)return;
    if(!stream||video.readyState<2||document.hidden){
      endCapture();message('拍攝中斷，已拍照片可繼續檢查。');return;
    }
    const started=performance.now();
    $('timer').textContent=(i+1)+' / '+count;
    canvas.width=video.videoWidth;canvas.height=video.videoHeight;
    // Copy the camera once: the label and JPEG must describe the identical instant.
    ctx.drawImage(video,0,0);
    const result=ready&&!isBg()&&(auto()||$('skeleton').checked)?detect(canvas):null;
    const need=auto()&&!result?.ok;
    const guess=performance.now()-lastSeen<1800&&lastPair?lastPair:box;
    const bounds=isBg()?null:!auto()?box:need?guess:result.box;
    frames.push({image:canvas.toDataURL('image/jpeg',.93),box:bounds?.slice()||null,
                 w:canvas.width,h:canvas.height,result,pending:need});
    if(i+1<count)await sleep(Math.max(1,interval-(performance.now()-started)));
  }
  endCapture();
}
function clearBatch(){frames=[];index=0;live=lastPair=null;$('still').removeAttribute('src');change('idle')}
async function save(){
  if(phase!=='review'||pending())return;
  const total=frames.length;
  change('saving');
  try{
    // Small writes limit the service memory footprint. Remove only acknowledged chunks.
    while(frames.length){
      message('正在儲存 '+(total-frames.length)+' / '+total);
      const batch=frames.slice(0,10);
      const payload={split:split(),label:isBg()?-1:label,frames:batch.map(f=>({image:f.image.split(',')[1],box:f.box}))};
      const response=await fetch('/save',{method:'POST',headers:{'Content-Type':'application/json','X-Session':state.key},body:JSON.stringify(payload)});
      const result=await response.json();
      if(!response.ok||result.saved!==batch.length)throw Error(result.error||'寫入數量不符');
      state.counts=result.counts;
      frames.splice(0,result.saved);
      index=0;
      if(frames.length)change('saving');
    }
    clearBatch();catalog();
    message('已儲存「'+glyphs[label]+'」'+total+' 張及對應標註。');
  }catch(e){index=0;change('review');catalog();message('尚有 '+frames.length+' 張未確認，請檢查本機服務。'+e.message)}
}
async function init(){
  state=await (await fetch('/state')).json();
  glyphs.forEach((name,i)=>{
    const btn=document.createElement('button');
    btn.textContent=name;btn.append(document.createElement('span'));
    btn.onclick=()=>{label=i;live=lastPair=null;catalog();change('idle')};
    $('grid').append(btn);
  });
  $('split').onchange=catalog;
  $('auto').onchange=()=>{live=lastPair=null;change('idle')};
  $('skeleton').onchange=draw;
  $('pending').onclick=()=>{
    const n=frames.findIndex((f,i)=>f.pending&&i>index);
    index=n>=0?n:frames.findIndex(f=>f.pending);
    change('review');
  };
  $('shoot').onclick=shoot;
  document.addEventListener('visibilitychange',()=>{if(document.hidden&&phase==='capture')endCapture()});
  $('retry').onclick=camera;
  $('reset').onclick=()=>{
    if(phase==='review'&&frames[index].pending){frames[index].box=startBox();draw()}
    else updateBox(startBox());
  };
  $('prev').onclick=()=>{index--;change('review')};
  $('next').onclick=()=>{index++;change('review')};
  $('drop').onclick=()=>{
    frames.splice(index,1);
    if(!frames.length)return clearBatch();
    index=Math.min(index,frames.length-1);change('review');
  };
  $('cancel').onclick=()=>{if(frames.length===1||confirm('捨棄這批還沒儲存的照片？')) clearBatch()};
  $('save').onclick=save;
  $('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen();
  window.onbeforeunload=e=>{if(frames.length){e.preventDefault();e.returnValue=''}};
  new ResizeObserver(fit).observe($('stage'));
  video.onresize=fit;
  catalog();change('idle');initModel();await camera();
}
init().catch(e=>message('初始化失敗，請用 python main.py 重新啟動。'+e.message));
