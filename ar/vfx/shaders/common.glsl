const float TAU=6.2831853;
const vec3 cyan=vec3(.075,.52,1.1);
const vec3 gold=vec3(1.,.46,.087);
float noiseAt(vec2 p){return texture(field,(p+.5)/256.).r;}
float clouds(vec2 p){
    float n=0.,a=.52;
    for(int i=0;i<5;i++){
        if(detail==0 && i==3) break;
        n+=a*noiseAt(p);
        p=turn(p,.64)*2.08+8.1;
        a*=.49;
    }
    return detail==0?n*1.105:n;
}
vec3 source(sampler2D tex,vec2 q){return texture(tex,(q-.5)*crop+.5).bgr;}
vec4 layer(sampler2D tex,vec2 p){
    if(max(abs(p.x-.5),abs(p.y-.5))>.5) return vec4(0.);
    return texture(tex,p);
}
// Fade out the outer texels of each sprite to prevent mipmap bleed from
// adjacent atlas cells when the effect is drawn at a reduced resolution.
vec4 spriteCell(vec2 pos,float row){
    vec2 start=vec2(variant==1?.488:0.,row*.5);
    vec4 art=texture(sprites,start+pos*vec2(variant==1?.512:.488,.5));
    vec2 edge=abs(pos-.5);
    art.a*=fall(.481,.493,max(edge.x,edge.y));
    return art;
}
// A pressure front rolls the outer lobes away from a dense centre.
// The centre breaks open first, leaving a buoyant rim of separated curls.
vec3 smoke(vec3 c,vec2 p,float time,float scale,float seed){
    if(time<=0. || time>=1.25) return c;
    float spread=1.-exp(-time*7.);
    vec2 z=p/scale+vec2(.061*time,.32*time*time);
    float r=length(z*vec2(1.,.79));
    if(r>1.6) return c;
    float angle=atan(z.y,z.x);
    vec2 q=z/(.51+.55*spread)+vec2(seed,seed*.41);
    float roll=clouds(q*2.44+vec2(1.82,.85*time));
    float cloud=clouds(q*4.1+vec2(roll*2.65,-1.32*time));
    float lobes=sin(5.*angle+seed+.75*sin(angle*3.)+roll*2.5)*smoothstep(.5,.96,r);
    float dist=r+.52*(cloud-.5)+.39*(roll-.5)+.054*lobes;
    float edge=dist-.22-.74*spread;
    float cover=fall(-.13,.14,edge)*smoothstep(0.,.12,time);
    if(cover<.001) return c;
    float lift=smoothstep(.35,1.08,time);
    float pocket=smoothstep(.0,.22,lift*1.58-r*.69+.82*(roll-.52));
    float alpha=cover*(1.-pocket*lift*1.25)*fall(.34,1.19,time);
    float lit=.77-.32*z.y-.83*(cloud-.38)+.26*(roll-.5);
    vec3 ash=mix(vec3(.29,.31,.39),vec3(.78,.75,.70),smoothstep(.14,.67,lit));
    ash=mix(ash,vec3(1.08,1.03,.91),smoothstep(.71,.81,lit));
    ash+=vec3(.19,.16,.11)*ring(edge,-.071,.12);
    ash+=vec3(.46,.29,.14)*exp(-r*r*3.3)*fall(.08,.36,time);
    alpha=sat(alpha);
    visibility*=1.-alpha;
    return mix(c,ash,alpha);
}
