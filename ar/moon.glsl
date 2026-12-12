// The moon and cloud banks live behind the person's matte. All geometry is
// measured in screen heights so the iris stays circular on non-16:9 cameras.
uniform sampler2D matteTex;
uniform int haveMatte;
uniform float moonSide;
uniform vec4 iris0,iris1,lid0,lid1;
uniform vec2 eyeAngles;
const vec3 crimson=vec3(1.0,.045,.027);

float triangleEdge(vec2 p){
    return max(-p.y,abs(p.x)*.8660254+p.y*.5);
}
vec3 irisEffect(vec3 c,vec2 p,vec4 eye,vec4 lid,float tilt){
    if(eye.w<=0. || eye.z<=0.) return c;
    vec2 z=turn(p-eye.xy,-tilt)/eye.z;
    float r=length(z);
    if(r>5.) return c;
    vec2 local=turn(p-lid.xy,-tilt)*2./lid.zw;
    float opening=fall(.81,1.13,local.x*local.x+abs(local.y));
    float glow=eye.w*(.145+.09*sin(5.*t));
    c+=crimson*glow*exp(-r*.84);
    if(r>1.1||opening<=.001) return c;
    float a=atan(z.y,z.x);
    float filaments=.5+.5*sin(81.*a+cos(r*4.+a*12.)*4.);
    vec3 red=vec3(1.,.034,.02)*(.92+.28*filaments-.32*r);
    red+=vec3(.22,.102,.026)*ring(r,.79,.16);
    float theta=t*.7+min(t,3.)*1.55;
    vec2 q=turn(z,theta);
    float d=max(triangleEdge(q),triangleEdge(-q));
    float star=min(triangleEdge(q),triangleEdge(-q));
    float pattern=max(fall(.40,.48,star),ring(d,.47,.052));
    // Six tapered points enclosing a fine red ring and a dark pupil.
    pattern*=smoothstep(.20,.33,r);
    pattern=max(pattern,ring(r,.924,.083));
    pattern=max(pattern,fall(.18,.261,r));
    vec3 pigment=mix(red,vec3(.027,.007,.014),pattern);
    pigment+=vec3(.93,.64,.48)*fall(.032,.138,length(z-vec2(-.31,-.35)));
    pigment+=vec3(.48,.16,.09)*fall(.0,.062,length(z-vec2(-.12,-.41)));
    float glint=smoothstep(.63,.93,max(c.r,c.g));
    float alpha=opening*fall(.89,1.055,r)*eye.w;
    return mix(c,pigment+vec3(glint*.53),alpha);
}

float tomoe(vec2 p,float phase,float radius){
    float rad=length(p);
    float a=atan(p.y,p.x)+phase;
    a=mod(a+TAU/6.,TAU/3.)-TAU/6.;
    vec2 q=(vec2(cos(a),sin(a))*rad-vec2(radius,0.))/.061;
    float lobe=length(q);
    // Taper a curved horn out of the circular head, tangent to its ring.
    vec2 z=q-vec2(.24,1.24);
    float arc=clamp(atan(z.x,-z.y),0.,1.52);
    vec2 spine=vec2(sin(arc),-cos(arc))*1.24;
    float hook=length(z-spine)-.88*pow(max(0.,1.-arc/1.52),1.18);
    return max(fall(.9,1.,lobe),fall(-.094,.035,hook));
}
vec3 redMoon(vec2 p,vec2 center){
    vec2 v=p-center;
    float radius=min(.297,aspect*.249);
    vec2 z=turn(v,-.018*t)/radius;
    float r=length(z);
    float corona=exp(-2.65*abs(r-1.));
    float sky=clouds(p*vec2(2.2,4.)+vec2(.023*t,0.));
    vec3 light=vec3(.42,.033,.037)+vec3(.53,.057,.037)*sky;
    vec3 c=vec3(.049,.012,.04)+light*(.13+.52*exp(-r*.69)+.49*corona);
    if(r<1.01){
        float depth=sqrt(max(0.,1.-r*r));
        vec2 coord=z/(1.+.57*depth);
        float marbling=clouds(coord*8.+.82*clouds(coord*3.7));
        float grit=clouds(coord*73.+18.);
        float craters=noiseAt(coord*280.);
        float basalt=smoothstep(.25,.74,marbling+.125*(grit-.5));
        vec3 surface=mix(vec3(.63,.034,.019),vec3(1.29,.38,.12),basalt);
        surface*=.8+.25*depth+.21*(grit-.5)+.086*(craters-.5);
        surface+=vec3(.5,.26,.11)*pow(r,14.);
        float etch=ring(r,.218,.014)+ring(r,.46,.012)+ring(r,.708,.011)+ring(r,.934,.009);
        float marks=tomoe(z,-.5,.218)+tomoe(z,.62,.46)+tomoe(z,-.32,.708);
        float pupil=fall(.069,.086,r);
        surface=mix(surface,vec3(.056,.006,.017),sat(.89*etch+marks+pupil));
        surface+=vec3(.61,.28,.12)*ring(r,.986,.017);
        c=mix(c,surface,fall(.994,1.,r));
    }
    c+=vec3(1.,.23,.085)*.28*exp(-54.*abs(r-.994));
    c+=vec3(.52,.042,.023)*exp(-7.*abs(v.y))*exp(-2.7*abs(v.x))*.13;
    return c;
}

vec3 cloudBank(vec3 sky,vec2 p,vec2 center,float band,float freq,float speed){
    vec2 z=vec2(p.x*freq+speed*t,p.y*freq*2.05);
    float low=clouds(z*.73+vec2(4.*freq,-.022*t));
    float noise=clouds(z*1.8+1.92*low);
    float strands=clouds(z*vec2(4.8,6.4)+2.7*noise+low);
    float density=low*.60+noise*.28+strands*.12;
    float distanceToMoon=length(p-center);
    float edge=density+(p.y-band)*.83+.089*sin(p.x*4.8+band*8.);
    float cover=smoothstep(.435,.59,edge);
    float lining=exp(-21.*abs(edge-.494));
    float scattered=exp(-distanceToMoon*1.6)*(.57+noise);
    float folds=smoothstep(.28,.72,.38*strands+.47*noise+.15*low);
    vec3 darkness=vec3(.023,.011,.035)+vec3(.158,.036,.061)*folds;
    darkness+=vec3(.42,.055,.038)*scattered*pow(1.-folds,2.);
    darkness+=vec3(1.,.108,.048)*scattered*(lining*1.21+.48*pow(1.-cover,2.));
    return mix(sky,darkness,cover);
}

vec3 lunarScene(vec3 c,vec2 p){
    float charge=smoothstep(.12,3.,t);
    float onset=t-3.;
    vec2 center=vec2(aspect*(.5+moonSide*.225),.351);
    float vignette=smoothstep(.09,.69,length(uv-.5));
    vec3 toned=c*mix(vec3(1.),vec3(1.05,.63,.65),charge*(.47+vignette*.45));
    toned+=crimson*charge*(.016+.137*vignette);
    if(onset>=0.){
        vec3 sky=redMoon(p,center);
        sky=cloudBank(sky,p,center,.64,1.92,.060);
        sky=cloudBank(sky,p,center,.81,3.04,-.092);
        // A thinner advancing veil across the upper edge of the frame.
        sky=cloudBank(sky,vec2(p.x,1.-p.y),vec2(center.x,1.-center.y),1.08,2.46,-.035);
        float alpha=1.,rim=0.;
        if(haveMatte!=0){
            vec2 at=(uv-.5)*crop+.5;
            float raw=texture(matteTex,at).r;
            alpha=smoothstep(.18,.82,raw);
            float edge=texture(matteTex,at+vec2(moonSide*.005,-.006)*crop).r;
            rim=sat(raw-edge)+.52*alpha*(1.-alpha);
        }
        float facing=sat(1.-length(p-center)*1.15);
        vec3 person=toned*vec3(.97,.80,.83)+vec3(.22,.027,.017)*facing;
        person+=vec3(1.,.12,.048)*rim*(.58+facing*.58);
        vec3 scene=mix(sky,person,alpha);
        float wave=length(p-center);
        float reveal=smoothstep(0.,.35,onset)*fall(onset*4.,onset*4.+.27,wave);
        toned=mix(toned,scene,reveal);
        toned+=vec3(.9,.11,.056)*ring(wave,onset*3.9,.095)*exp(-onset*4.);
        toned+=vec3(1.,.36,.19)*.83*exp(-8.*onset);
    }
    toned=irisEffect(toned,p,iris0,lid0,eyeAngles.x);
    return irisEffect(toned,p,iris1,lid1,eyeAngles.y);
}
