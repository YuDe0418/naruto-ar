#version 330
in vec2 uv;
out vec4 frag;
uniform sampler2D camera, emptyRoom, sprites, field, seals;
uniform sampler2D nowBody, echoA, echoB, echoC, echoD;
uniform vec2 crop, wrist;
uniform vec3 target;
uniform int spell, variant;
uniform float t, aspect, strength;

const float TAU=6.2831853;
const vec3 cyan=vec3(.075,.52,1.1);
const vec3 gold=vec3(1.,.46,.087);
vec2 turn(vec2 p,float a){
    float c=cos(a),s=sin(a);
    return vec2(c*p.x-s*p.y,s*p.x+c*p.y);
}
float sat(float x){return clamp(x,0.,1.);}
float fall(float a,float b,float x){return 1.-smoothstep(a,b,x);}
float noiseAt(vec2 p){return texture(field,(p+.5)/256.).r;}
float clouds(vec2 p){
    float n=0.,a=.52;
    for(int i=0;i<5;i++){
        n+=a*noiseAt(p);
        p=turn(p,.64)*2.08+8.1;
        a*=.49;
    }
    return n;
}
float ring(float r,float radius,float width){
    return fall(0.,width,abs(r-radius));
}
vec3 source(sampler2D tex,vec2 q){return texture(tex,(q-.5)*crop+.5).bgr;}
vec4 layer(sampler2D tex,vec2 p){
    if(max(abs(p.x-.5),abs(p.y-.5))>.5) return vec4(0.);
    return texture(tex,p);
}
vec3 smoke(vec3 c,vec2 p,float time,float scale){
    if(time<0. || time>1.55) return c;
    vec2 z=p/scale+vec2(0.,.24*time);
    float r=length(z*vec2(1.,.72));
    if(r>1.6) return c;
    vec2 q=z*(4.8-1.4*time);
    float swirl=clouds(q+vec2(2.,1.65*time));
    float n=clouds(q+swirl*2.2-vec2(.5*time,-time));
    float d=r+.85*(n-.45)+.27*(swirl-.5);
    float alpha=fall(.42,.94,d-min(time,.52)*.7)*smoothstep(0.,.19,time)*fall(.55,1.53,time+.27*n);
    vec3 cream=mix(vec3(.35,.36,.42),vec3(1.13,1.08,.96),sat(1.28-.95*swirl-.6*z.y-.4*n));
    return mix(c,cream,alpha);
}
vec3 echo(vec3 c,sampler2D tex,vec2 p,vec2 foot,float offset,float scale,float k){
    vec2 dst=foot+vec2(offset,.0);
    // Move copies out of the centre and stagger their apparent distance.
    vec2 xy=(p-dst)/scale+foot;
    vec2 coord=(xy/vec2(aspect,1.)-.5)*crop+.5;
    vec4 body=layer(tex,coord);
    float shadow=length((p-dst)*vec2(3.8,27.));
    c*=1.-.47*exp(-shadow*shadow)*k;
    vec3 toned=body.rgb*vec3(.90,.92,1.)*(.52+.52*scale);
    return mix(c,toned,k*smoothstep(.05,.95,body.a));
}
vec3 cloneScene(vec3 c,vec2 p){
    vec2 foot=target.xy;
    foot.x=clamp(foot.x,.08*aspect,.92*aspect);
    float k=smoothstep(.09,.46,t)*fall(9.34,9.74,t)*strength;
    float stepSize=min(.223*aspect,.36);
    float base=clamp(foot.x,stepSize*2.24,aspect-stepSize*2.24)-foot.x;
    // Keep the centre live feed in front of all copies.
    c=echo(c,echoD,p,foot,base-stepSize*2.,.79,k);
    c=echo(c,echoC,p,foot,base+stepSize*2.,.79,k);
    c=echo(c,echoB,p,foot,base-stepSize,.925,k);
    c=echo(c,echoA,p,foot,base+stepSize,.925,k);
    float a=texture(nowBody,(uv-.5)*crop+.5).a;
    c=mix(c,source(camera,uv),a);
    float time=t>8.9?t-8.9:t;
    for (int i=0;i<4;i++){
        float dx=float(i<2?i-2:i-1);
        vec2 q=p-foot-vec2(base+stepSize*dx,-.36*target.z);
        c=smoke(c,q,time-float(i%2)*.09,.35);
    }
    return c;
}
#include "guardian.glsl"
#include "companion.glsl"
#include "moon.glsl"
vec3 creature(vec3 c,vec2 p,bool change){
    float time=t>=8.92?t-8.92:t;
    float k=smoothstep(.14,.48,t)*fall(9.27,9.64,t);
    vec2 feet=change?vec2(target.x,clamp(target.y,.6,.975)):vec2(.5*aspect,.867);
    float size=change?clamp(.87*target.z,.39,.73):.72;
    size=min(size,.93*aspect);
    feet.x=clamp(feet.x,size*.48,aspect-size*.48);
    if(change) c=mix(c,source(emptyRoom,uv),k);
    vec2 d=p-feet;
    vec2 ground=d*vec2(1.,3.7);
    float g=length(ground)/size;
    if(!change){
        float pulse=smoothstep(0.,.34,t)*fall(0.,.98,leap)*fall(9.,10.,t);
        vec2 mark=turn(ground/size,t*.125)*.73+.5;
        float line=layer(seals,mark).a;
        float glow=ring(g,.628,.062)+.56*ring(g,.424,.025);
        c*=1.-.34*fall(.45,.77,g)*pulse;
        c=mix(c,vec3(.039,.022,.026),line*pulse);
        c+=gold*pulse*(glow*(.86+.18*sin(5.*t))+.24*fall(.1,.75,g));
        c+=gold*.69*ring(g,fract(t*.55)*.8,.012)*pulse*(1.-fract(t*.55));
        return spirit(c,p,feet,size,k);
    }
    c*=1.-.75*exp(-g*g*13.)*k;
    vec2 pos=d/size+vec2(.5,.957);
    if(max(abs(pos.x-.5),abs(pos.y-.5))<.499){
        vec2 top=vec2(variant==1?.488:0.,change?.5:0.);
        vec2 tc=top+pos*vec2(variant==1?.512:.488,.5);
        vec4 animal=texture(sprites,tc);
        vec3 tint=mix(vec3(1.),vec3(1.25,1.10,.82),smoothstep(.68,1.,pos.y)*(change?.12:.78));
        c=mix(c,animal.rgb*tint,k*animal.a);
    }
    vec2 q=d+vec2(0.,size*.47);
    c=smoke(c,q,time,size*.8);
    c=smoke(c,q+vec2(.25,.04),time-.14,size*.51);
    return smoke(c,q-vec2(.22,.07),time-.07,size*.49);
}
float fork(vec2 z,float seed,float arms){
    float angle=atan(z.y,z.x)*arms/TAU+seed;
    float beam=floor(angle+.5);
    float radius=length(z);
    float id=seed+beam*4.84+floor(17.*t)*2.12;
    float dist=(angle-beam)*TAU/arms*radius;
    float jag=.24*(noiseAt(vec2(radius*6.,id))-.5)+.08*(noiseAt(vec2(radius*21.,id))-.5)+.036*(noiseAt(vec2(radius*62.,id))-.5);
    float maxR=.83+1.8*noiseAt(vec2(id,3.));
    float y=abs(dist+jag);
    float branch=abs(dist+jag*.6+(.4+noiseAt(vec2(id,12.))*.45)*(radius-.91));
    y=min(y,branch+max(.88-radius,0.));
    return fall(.48,maxR,radius)*(2.8*fall(.004,.02,y)+.63*exp(-27.*y));
}
vec3 lightning(vec3 c,vec2 p,vec2 offset){
    float s=target.z;
    vec2 z=offset/s;
    float r=length(z);
    vec2 w=(wrist-target.xy)/s;
    vec2 axis=(w+.00001)/max(.001,length(w));
    float along=dot(z,axis);
    if(r>4.5) return c;
    float glow=.73*exp(-r*1.77);
    float arc=0.;
    if(r<2.8) arc=fork(z,1.,10.)+.53*fork(turn(z,.67),9.,7.);
    if(along>0. && along<3.8){
        float y=dot(z,vec2(-axis.y,axis.x));
        for(int i=0;i<3;i++){
            float id=float(i)*13.+floor(16.*t);
            float line=y+.36*sin(along*6.+id)+.4*(noiseAt(vec2(id,along*10.))-.5);
            arc+=fall(.7,3.8,along)*(.34*exp(-abs(line)*11.)+1.9*fall(.004,.026,abs(line)));
        }
    }
    float n=clouds(z*4.+t*7.);
    float hot=fall(.06,.52,r+.45*(n-.5));
    return c+strength*((glow+arc)*vec3(.18,.48,1.)+vec3(.96,1.3,1.6)*hot);
}
vec3 sphere(vec3 c,vec2 offset){
    float charge=smoothstep(.0,2.,t);
    vec2 z=offset/(projectile(target,t,aspect).z*(.16+.76*charge));
    float r=length(z);
    if (r>3.7) return c;
    float flare=exp(-abs(r-1.)*3.5);
    vec3 light=cyan*(.67*flare+1.6*exp(-r*r*1.45));
    if(r<1.5){
        // Rotate bands on a hemisphere, so their foreshortening changes at the rim.
        vec3 n=vec3(z,sqrt(max(0.,1.-r*r)));
        float streaks=0.;
        for(int i=0;i<6;i++){
            float f=float(i);
            vec2 a=turn(n.xy,.52*f+t*(.71+.14*f));
            vec2 v=turn(vec2(a.x,n.z),f+t*(2.7+.16*f));
            float b=abs(v.x+.19*sin(4.*a.y+f+t*3.)-.22*sin(f));
            streaks+=.105*exp(-10.*b)+.94*exp(-70.*b);
        }
        float mist=clouds(turn(z,t*3.)*4.+t);
        vec3 body=vec3(.004,.04,.32)+cyan*(mist*.78+.20*n.z)+vec3(.69,.9,1.)*(streaks+.75*ring(r,.986,.037));
        float weight=fall(.98,1.01,r);
        light*=1.-.93*weight;
        c=mix(c,body,strength*weight);
        light+=vec3(.5,.85,1.)*ring(r,1.1+.032*sin(atan(z.y,z.x)*6.+t*8.),.013);
    }
    light+=cyan*exp(-abs(t-2.)*6.)*ring(r,1.+max(0.,t-2.)*6.,.14);
    return c+light*strength;
}
vec3 throwSphere(vec3 c,vec2 p){
    vec3 ball=projectile(target,t,aspect);
    vec2 off=p-ball.xy;
    float r=length(off);
    float dt=t-HIT_TIME;
    vec2 ray=ball.xy-target.xy;
    float trail=sat(dot(p-target.xy,ray)/max(dot(ray,ray),.00001));
    vec2 tail=p-(target.xy+ray*trail);
    float gather=smoothstep(2.,LAUNCH_TIME,t);
    if(t>=LAUNCH_TIME && dt<.12){
        float swirl=clouds(tail*19.+t*7.);
        float wake=length(tail)/(ball.z*(.25+.67*trail));
        c+=cyan*exp(-wake*wake*2.)*(.17+.56*swirl)*smoothstep(0.,.22,t-LAUNCH_TIME)*fall(0.,.12,dt);
    }
    if(dt<.07){
        c=mix(c,sphere(c,off),fall(-.01,.07,dt));
        c+=vec3(.21,.46,.78)*gather*exp(-r/ball.z*2.1)*(.64+.27*sin(31.*t))*strength;
    }
    if(dt>-.095){
        float pulse=max(0.,dt);
        float angle=atan(off.y,off.x);
        float ripples=abs(sin(32.*angle+2.4*sin(53.*angle+t*4.)+r*5.));
        float radial=fall(.2,1.4,r)*fall(.07,.92,pulse);
        float burst=exp(-max(0.,dt)*5.6)*smoothstep(-.095,.0,dt);
        float front=.14+1.87*pulse;
        float shell=ring(r,front,.065)+.44*ring(r,front*.81,.012);
        c+=cyan*radial*shell*.82;
        c+=vec3(.36,.73,1.)*burst*(1.13*exp(-r*r*7.2)+(.11+.46*pow(ripples,8.))*radial);
        c+=cyan*ring(r,.14+pulse,.22)*radial*.51;
    }
    return c;
}

vec3 fire(vec3 c,vec2 p,bool multi){
    float start=t-.55;
    vec2 origin=target.xy;
    vec2 src=p-origin;
    float heat=smoothstep(0.,.5,t)*fall(multi?2.15:.54,multi?2.46:.87,t);
    c+=gold*heat*.65*exp(-length(src)*16.);
    for(int i=0;i<7;i++){
        if(!multi && i>0) break;
        float j=float(i);
        float duration=multi?1.04:1.48;
        float age=start-j*.275;
        if(age<0. || age>duration+1.18) continue;
        float u=min(age/duration,1.);
        float hit=max(0.,age-duration);
        float k=multi?.50:1.;
        vec2 dst=multi?vec2(aspect*(.18+.32*mod(j*2.,3.)),.26+.22*mod(j,3.)+.13*sin(j*9.)):vec2(aspect*.5,.47);
        vec2 center=mix(origin,dst,u)+vec2(.064*sin(7.*j),-.13)*sin(u*3.14159);
        float size=k*(.038+.224*u*u+.029*u+.235*(1.-exp(-hit*6.)));
        vec2 z=(p-center)/size;
        float r=length(z);
        if(r>3.9) continue;
        float flash=exp(-hit*6.)*smoothstep(.88,1.,u);
        float fade=fall(.15,1.17,hit);
        float shock=ring(r,1.+hit*4.,.049)*flash;
        vec3 shining=gold*((.53+.6*flash)*exp(-.83*r)+shock)*fade;
        if(r<2.18){
            vec2 q=z+vec2(0.,.21);
            float flame=clouds(q*3.+vec2(j*7.,age*4.1));
            float wisps=clouds(z*6.+flame*3.+vec2(j,-age*3.));
            float v=length(z*vec2(1.,z.y<0.?.77:1.));
            float edge=v+.89*(wisps-.5)+.6*(flame-.5);
            float core=1.-edge+.65*flash-.92*hit;
            vec3 hot=mix(vec3(.42,.027,.006),vec3(1.3,.25,.008),smoothstep(-.13,.18,core));
            hot=mix(hot,vec3(1.38,1.12,.33),smoothstep(.13,.69,core));
            hot+=vec3(1.,1.,1.)*smoothstep(.68,1.,core);
            if(!multi && r>1. && r<1.67){
                vec2 warp=vec2(flame-.5,wisps-.5)*.035*fade;
                c=mix(c,source(camera,uv+warp),.68*fall(1.1,1.67,r));
            }
            float soot=fall(1.,1.42,edge)*fade*smoothstep(.03,.46,hit);
            c=mix(c,vec3(.06,.028,.025)+.32*wisps,soot*.83);
            c=mix(c,hot,smoothstep(-.22,.09,core)*fade);
        }
        c+=shining;
    }
    return c;
}
void main(){
    vec2 p=uv*vec2(aspect,1.);
    vec2 off=p-target.xy;
    vec2 shake=vec2(0.);
    if(spell==5||spell==6){
        float dt=t-(spell==5?2.03:1.59);
        if(dt>0.){
            float k=spell==6?.004*fall(1.62,2.,dt):.012*exp(-dt*6.);
            shake=k*vec2(sin(t*131.),cos(t*106.));
        }
    }
    if(spell==7 && t>=HIT_TIME){
        float dt=t-HIT_TIME;
        vec2 d=p-vec2(.5*aspect,.485);
        shake=.014*exp(-dt*6.)*vec2(sin(dt*118.),cos(dt*92.));
        shake+=d*.068*ring(length(d),.14+dt*1.87,.147);
    }
    vec3 c=source(camera,uv+shake);
    if(spell==1) c=cloneScene(c,p);
    if(spell==2||spell==4) c=creature(c,p,spell==2);
    if(spell==3) c=lightning(c,p,off);
    if(spell==5||spell==6) c=fire(c,p,spell==6);
    if(spell==7) c=throwSphere(c,p);
    if(spell==8) c=lunarScene(c,p);
    if(spell!=0) c*=1.-.29*smoothstep(.31,.75,length(uv-.5))*smoothstep(.0,.31,t);
    frag=vec4(c,1.);
}
