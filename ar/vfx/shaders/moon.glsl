// The moon and cloud banks live behind the person's matte. All geometry is
// measured in screen heights so the iris stays circular on non-16:9 cameras.
uniform sampler2D matteTex;
uniform int haveMatte;
uniform float moonSide;
const vec3 crimson=vec3(1.0,.045,.027);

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
    float radius=min(.297*effectScale,aspect*.249);
    vec2 z=turn(v,-.018*t)/radius;
    float r=length(z);
    float corona=exp(-2.65*abs(r-1.));
    float sky=clouds(p*vec2(2.2,4.)+vec2(.023*t,0.));
    vec3 light=vec3(.42,.033,.037)+vec3(.53,.057,.037)*sky;
    vec3 c=vec3(.034,.009,.045)+light*(.12+.52*exp(-r*.69)+.49*corona);
    if(r>.98){
        float atmosphere=clouds(z*3.2+vec2(0.,-.14*t));
        float drape=smoothstep(.24,.75,atmosphere);
        c+=vec3(.9,.143,.064)*drape*exp(-3.7*(r-1.));
    }
    if(r<1.01){
        float depth=sqrt(max(0.,1.-r*r));
        vec2 coord=z/(1.+.57*depth);
        float marbling=clouds(coord*8.+.82*clouds(coord*3.7));
        float grit=clouds(coord*73.+18.);
        float craters=noiseAt(coord*280.);
        float basalt=smoothstep(.25,.74,marbling+.125*(grit-.5));
        vec3 surface=mix(vec3(.46,.011,.028),vec3(1.35,.33,.082),basalt);
        surface*=.8+.25*depth+.21*(grit-.5)+.086*(craters-.5);
        surface+=vec3(.5,.26,.11)*pow(r,14.);
        float etch=ring(r,.218,.014)+ring(r,.46,.012)+ring(r,.708,.011)+ring(r,.934,.009);
        float marks=tomoe(z,-.5,.218)+tomoe(z,.62,.46)+tomoe(z,-.32,.708);
        float pupil=fall(.069,.086,r);
        surface=mix(surface,vec3(.056,.006,.017),sat(.89*etch+marks+pupil));
        float flare=exp(-abs(t-3.54)*4.);
        surface+=vec3(.61,.28,.12)*ring(r,.986,.017);
        surface+=vec3(.75,.22,.067)*flare*ring(r,.13+(t-3.12)*1.12,.052);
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
    // The uncomputed strand octave contributes at most .12 to density.
    float coarse=low*.60+noise*.28+(p.y-band)*.83+.089*sin(p.x*4.8+band*8.);
    if(coarse<.31) return sky;
    float strands=clouds(z*vec2(4.8,6.4)+2.7*noise+low);
    float distanceToMoon=length(p-center);
    float edge=coarse+strands*.12;
    float cover=smoothstep(.435,.59,edge);
    float lining=exp(-21.*abs(edge-.494));
    float scattered=exp(-distanceToMoon*1.6)*(.57+noise);
    float folds=smoothstep(.28,.72,.38*strands+.47*noise+.15*low);
    vec3 darkness=vec3(.018,.008,.034)+vec3(.19,.041,.068)*folds;
    darkness+=vec3(.33,.075,.041)*lining*scattered*smoothstep(.29,.69,strands);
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
        float wave=length(p-center);
        float reveal=smoothstep(0.,.35,onset)*fall(onset*4.,onset*4.+.27,wave);
        float alpha=1.,rim=0.;
        if(haveMatte!=0){
            vec2 at=(uv-.5)*crop+.5;
            vec2 texel=1./vec2(textureSize(matteTex,0));
            float raw=texture(matteTex,at).r;
            // Sample along the light direction. Keep small, isolated wisps of hair.
            vec2 toward=(center-p)/max(wave,.01);
            vec2 stepToMoon=toward*crop/vec2(aspect,1.);
            vec2 tangent=vec2(-toward.y,toward.x)*texel;
            float fine=texture(matteTex,at+stepToMoon*.003).r;
            float farSide=texture(matteTex,at+stepToMoon*.011).r;
            float average=.5*(texture(matteTex,at+tangent).r+texture(matteTex,at-tangent).r);
            alpha=smoothstep(.062,.93,mix(raw,average,.16));
            rim=sat(.57*(raw-fine)+.63*(raw-farSide))+.59*alpha*(1.-alpha);
        }
        float facing=sat(1.-wave*1.15);
        vec3 person=toned*vec3(.98,.84,.86)+vec3(.16,.024,.027)*facing;
        person+=vec3(1.22,.184,.061)*rim*(.61+facing*.9);
        vec3 scene=person;
        if(alpha<.999 && reveal>.0){
            vec3 sky=redMoon(p,center);
            sky=cloudBank(sky,p,center,.61,1.92,.055);
            sky=cloudBank(sky,p,center,.82,3.55,-.112);
            sky=cloudBank(sky,vec2(p.x,1.-p.y),vec2(center.x,1.-center.y),1.08,2.46,-.035);
            scene=mix(sky,person,alpha);
        }
        visibility*=mix(1.,alpha,reveal);
        toned=mix(toned,scene,reveal);
        float pulse=exp(-onset*4.)*smoothstep(0.,.086,onset);
        toned+=vec3(.95,.19,.072)*ring(wave,onset*3.9,.063)*pulse*(1.-.83*alpha);
        toned+=vec3(1.,.24,.16)*.33*pulse*exp(-wave*2.)*exposure;
    }
    return toned;
}
