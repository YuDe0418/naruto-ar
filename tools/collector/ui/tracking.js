'use strict';
// Landmarks and boxes are always expressed in unmirrored source coordinates.
const Hands = (() => {
  const edges = [[0,1,2,3,4],[0,5,6,7,8],[5,9,10,11,12],[9,13,14,15,16],[13,17,18,19,20],[17,0]];
  const colors = ['#ff5953','#ffcc45','#36f39e'];
  const work = document.createElement('canvas');
  const ctx = work.getContext('2d');
  let model, lastTime = 0;
  async function load(){
    const {HandLandmarker,FilesetResolver} = await import('/mp/vision_bundle.mjs');
    const files = await FilesetResolver.forVisionTasks('/mp');
    model = await HandLandmarker.createFromOptions(files,{
      baseOptions:{modelAssetPath:'/mp/hand.task',delegate:'CPU'},
      runningMode:'VIDEO',numHands:2,
      minHandDetectionConfidence:.45,minHandPresenceConfidence:.5,minTrackingConfidence:.55
    });
  }
  function analyze(landmarks, sides, w, h){
    const hands=landmarks.filter(hand=>hand.length===21 && hand.every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)))
                         .map(hand=>hand.map(({x,y})=>({x,y})));
    const result={hands,sides,count:hands.length,box:null};
    if(!hands.length) return result;
    const points=hands.flat(), xs=points.map(p=>p.x),ys=points.map(p=>p.y);
    const x=Math.min(...xs), y=Math.min(...ys), r=Math.max(...xs), b=Math.max(...ys);
    const pad=Math.max(6,Math.max((r-x)*w,(b-y)*h)*.085);
    const box=[Math.max(0,x-pad/w),Math.max(0,y-pad/h),Math.min(1,r+pad/w),Math.min(1,b+pad/h)];
    if(box[2]-box[0]>.03 && box[3]-box[1]>.03) result.box=box;
    result.clipped=x<=0||y<=0||r>=1||b>=1;
    result.ok=!!result.box && hands.length===2 && !result.clipped;
    return result;
  }
  function detect(source){
    const w=source.videoWidth||source.width,h=source.videoHeight||source.height;
    const scale=Math.min(1,720/w);
    const sw=Math.round(w*scale),sh=Math.round(h*scale);
    if(work.width!==sw||work.height!==sh){work.width=sw;work.height=sh}
    ctx.drawImage(source,0,0,sw,sh);
    lastTime=Math.max(lastTime+1,Math.round(performance.now()));
    const res=model.detectForVideo(work,lastTime);
    // Keep the task labels in the camera's original orientation.
    const sides=res.handedness.map(list=>list[0]?.categoryName==='Left'?'left':'right');
    return analyze(res.landmarks,sides,w,h);
  }
  function render(canvas,result){
    const c=canvas.getContext('2d');
    const w=canvas.width,h=canvas.height;
    c.clearRect(0,0,w,h);
    if(!result)return;
    c.lineCap='round';c.lineJoin='round';
    result.hands.forEach((hand,i)=>{
      const color=result.sides[i]==='left'?'#49baff':'#ff9339';
      c.strokeStyle=color;c.lineWidth=Math.max(2,w/400);
      c.beginPath();
      for(const chain of edges){
        chain.forEach((id,j)=>{
          const {x,y}=hand[id];
          if(!j)c.moveTo(x*w,y*h);else c.lineTo(x*w,y*h);
        });
      }
      c.stroke();
      c.fillStyle=color;c.strokeStyle='#191919';c.lineWidth=1.2;
      for(const p of hand){
        c.beginPath();c.arc(p.x*w,p.y*h,Math.max(3,w/260),0,Math.PI*2);c.fill();c.stroke();
      }
    });
  }
  return {load,detect,render,analyze,colors};
})();
