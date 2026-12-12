// Optional geometry checks. Run with node test_tracking.js (not required by the app).
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const code = fs.readFileSync(__dirname + '/ui/tracking.js', 'utf8');
const analyze = vm.runInNewContext(code+'\nHands.analyze', {
  document:{createElement:()=>({getContext:()=>({})})}
});
const hand = x => Array.from({length:21},(_,i)=>({x:x+i*.005,y:.25+i*.02}));
let r=analyze([hand(.15),hand(.65)],['left','right'],1280,720);
assert(r.ok && r.hands.flat().length===42);
assert(r.box[0]<.15 && r.box[2]>.75 && r.box[1]<.25 && r.box[3]>.65);
assert(!analyze([hand(.4)],[],1280,720).ok);
assert(!analyze([],[],1280,720).box);
r=analyze([hand(-.01),hand(.95)],[],1280,720);
assert(!r.ok && r.box[0]===0 && r.box[2]===1);
assert(!analyze([hand(.1).slice(1),hand(.6)],[],640,480).ok);
console.log('Geometry checks passed');
