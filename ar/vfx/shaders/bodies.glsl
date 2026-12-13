// Only blend similar, uncertain edge pixels. A moving boundary keeps its own
// frame's alpha, and RGB is never averaged between poses.
float feather(float alpha,sampler2D adjacent,vec2 at){
    if(alpha<.035 || alpha>.965) return alpha;
    float other=texture(adjacent,at).a;
    return mix(alpha,other,.35*fall(.06,.19,abs(alpha-other)));
}
vec3 echo(vec3 c,sampler2D tex,sampler2D adjacent,vec2 p,vec2 foot,float offset,float scale,float k){
    float delay=scale<.85?.067:0.;
    scale*=effectScale;
    float enter=1.-smoothstep(.03,.50,t-delay);
    k*=smoothstep(.09,.38,t-delay)*fall(9.31,9.69,t+delay);
    vec2 dst=foot+vec2(offset*(1.-.19*enter),-.033*(1.-scale));
    // Move copies out of the centre and stagger their apparent distance.
    vec2 xy=(p-dst)/scale+foot;
    vec2 coord=(xy/vec2(aspect,1.)-.5)*crop+.5;
    vec4 body=layer(tex,coord);
    body.a=feather(body.a,adjacent,coord);
    float shadow=length((p-dst)*vec2(3.8,27.));
    float occlusion=exp(-shadow*shadow*1.8)+.76*exp(-shadow*shadow*.57);
    c*=1.-.35*occlusion*k;
    vec3 toned=body.rgb*vec3(.96,.965,1.)*(.6+.4*min(scale,1.));
    float haze=.16*smoothstep(.04,.27,1.-scale);
    toned=mix(toned,vec3(.38,.5,.7),haze);
    float a=k*smoothstep(.035,.965,body.a);
    float rim=body.a*(1.-body.a);
    visibility*=1.-a;
    return mix(c,toned+vec3(.19,.16,.12)*rim,a);
}
vec3 cloneScene(vec3 c,vec2 p){
    vec2 foot=target.xy;
    foot.x=clamp(foot.x,.08*aspect,.92*aspect);
    float k=strength;
    float stepSize=min(.223*aspect,.36);
    float base=clamp(foot.x,stepSize*2.24,aspect-stepSize*2.24)-foot.x;
    // Keep the centre live feed in front of all copies.
    c=echo(c,echoD,echoC,p,foot,base-stepSize*2.,.79,k);
    c=echo(c,echoC,echoB,p,foot,base+stepSize*2.,.79,k);
    c=echo(c,echoB,echoA,p,foot,base-stepSize,.925,k);
    c=echo(c,echoA,nowBody,p,foot,base+stepSize,.925,k);
    vec2 at=(uv-.5)*crop+.5;
    float a=feather(texture(nowBody,at).a,echoA,at);

    float time=t>8.9?t-8.9:t;
    for (int i=0;i<4;i++){
        float dx=float(i<2?i-2:i-1);
        vec2 q=p-foot-vec2(base+stepSize*dx,-.45*target.z);
        float delay=abs(dx)>1.5?.071:0.;
        q.x-=sign(dx)*.087*smoothstep(.14,.64,time);
        c=smoke(c,q,(time-delay)*1.13,.346*effectScale,dx*4.65);
    }
    a=smoothstep(.04,.92,a);
    visibility=mix(visibility,1.,a);
    return mix(c,source(camera,uv),a);
}
vec3 creature(vec3 c,vec2 p,bool change){
    float time=t>=8.92?t-8.92:t;
    float k=smoothstep(.14,.48,t)*fall(9.27,9.64,t);
    if(change) k=smoothstep(.26,.43,t)*fall(9.23,9.49,t);
    vec2 feet=change?vec2(target.x,clamp(target.y,.6,.975)):vec2(.5*aspect,.867);
    float size=change?clamp(.87*target.z,.39,.73):.72;
    size=min(size*effectScale,.93*aspect);
    feet.x=clamp(feet.x,size*.48,aspect-size*.48);
    if(change){
        visibility*=1.-k;
        c=mix(c,source(emptyRoom,uv),k);
    }
    vec2 d=p-feet;
    vec2 ground=d*vec2(1.,3.7);
    float g=length(ground)/size;
    if(!change){
        float pulse=smoothstep(0.,.34,t)*fall(0.,.98,leap)*fall(9.,10.,t);
        vec2 plane=ground/(size*max(.6,1.+ground.y*.42));
        float grain=noiseAt(plane*124.);
        float reveal=fall(t*1.46,t*1.46+.08,length(plane)+.075*grain);
        float angle=atan(plane.y,plane.x);
        float radius=length(plane);
        vec2 mark=turn(plane,.24*(1.-exp(-2.5*t)))*.73+.5;
        float line=layer(seals,mark+vec2(.002*grain)).a*reveal;
        c*=1.-.55*line*pulse;
        c+=gold*ring(length(plane),t*1.46,.042)*pulse*grain*fall(.46,.64,t);
        float glow=ring(g,.628,.062)+.56*ring(g,.424,.025);
        c*=1.-.34*fall(.45,.77,g)*pulse;
        c=mix(c,vec3(.039,.022,.026),line*pulse);
        float runes=smoothstep(.18,.65,t)*(.52+.48*cos(angle*3.-t*6.));
        float ignite=line*(.36+1.44*runes)*smoothstep(.11,.53,radius);
        float spokes=pow(.5+.5*cos(12.*angle),14.)*ring(radius,.51,.19);
        c+=gold*pulse*(glow*(.82+.18*sin(5.*t))+.24*fall(.1,.75,g)
            +ignite+.53*spokes*runes);
        c+=vec3(.98,.62,.24)*pulse*ring(radius,.632,.009)*(.84+.48*runes);
        c+=gold*.69*ring(g,fract(t*.55)*.8,.012)*pulse*(1.-fract(t*.55));
        return spirit(c,p,feet,size,k);
    }
    float land=max(0.,t-.83);
    float bounce=abs(sin(land*13.))*exp(-land*4.6);
    float lift=.24*fall(.37,.83,t)+.14*bounce;
    float squash=.14*exp(-land*7.)*sin(land*22.);
    float contact=exp(-lift*8.);
    c*=1.-k*(.35*exp(-g*g*8.)+.55*contact*exp(-g*g*26.));
    vec2 pos=(d/size+vec2(0.,lift))*vec2(1.-squash,1.+squash);
    pos=turn(pos,.13*sin(t*12.)*(lift+exp(-land*6.))*smoothstep(.33,.79,t));
    pos+=vec2(.5,.957);
    if(max(abs(pos.x-.5),abs(pos.y-.5))<.499){
        vec4 item=spriteCell(pos,1.);
        vec3 tint=mix(vec3(1.),vec3(1.25,1.10,.82),smoothstep(.68,1.,pos.y)*.12);
        c=mix(c,item.rgb*tint,k*item.a);
    }
    // Two short dust fans at ground contact. Keep the middle clear of the prop.
    if(land>0. && land<.58){
        vec2 dust=vec2(abs(d.x)/size-.23-.47*(1.-exp(-land*6.)),d.y/size+.068);
        c=smoke(c,dust*vec2(1.,2.65),land*2.15,.255,sign(d.x)*4.);
    }
    vec2 q=d+vec2(0.,size*.47);
    float clock=time*1.18;
    c=smoke(c,q,clock,size*.76,0.);
    float spread=size*(.22+.49*smoothstep(.17,.96,clock));
    c=smoke(c,q+vec2(spread,.04),clock-.14,size*.48,4.);
    return smoke(c,q-vec2(spread,.07),clock-.07,size*.46,8.);
}
