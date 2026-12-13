vec3 motionWake(vec3 c,vec2 p){
    vec2 a=target.xy;
    float energy=0.;
    for(int i=0;i<3;i++){
        vec2 d=trail[i]-a;
        float u=sat(dot(p-a,d)/max(.000001,dot(d,d)));
        float age=(float(i)+u)/3.;
        float r=length(p-a-d*u)/max(target.z*(.84-.6*age),.001);
        float v=smoothstep(.001,.072,length(d));
        energy=max(energy,v*(1.-age)*(.38*exp(-r*r*1.8)+.21*ring(r,.78,.17)));
        a=trail[i];
    }
    return c+cyan*strength*energy*exposure;
}
// Only fast hand travel leaves an ionized wake. Follow the last three samples.
vec3 electricWake(vec3 c,vec2 p){
    vec2 a=target.xy;
    float halo=0., trace=0.;
    for(int i=0;i<3;i++){
        vec2 v=trail[i]-a;
        float speed=length(v);
        if(speed>.009){
            float u=sat(dot(p-a,v)/dot(v,v));
            float age=(float(i)+u)/3.;
            float weight=smoothstep(.009,.10,speed)*(1.-age);
            vec2 q=(p-a-u*v)/target.z;
            float r=length(q);
            if(r<1.25){
                float h=age*17.;
                float frame=floor(t*19.);
                float jag=noiseAt(vec2(h,frame))+.38*noiseAt(vec2(h*3.,frame))-.69;
                vec2 shift=vec2(-v.y,v.x)/speed*jag;
                float d=length(q+shift);
                halo=max(halo,weight*exp(-r*r*3.)*.59);
                trace=max(trace,weight*(.72*exp(-d*25.)+.33*exp(-length(q-shift*.72)*19.)));
            }
        }
        a=trail[i];
    }
    return c+strength*(cyan*halo*exposure+vec3(.34,.76,1.76)*trace);
}
vec3 lightning(vec3 c,vec2 p,vec2 offset){
    vec2 z=offset/target.z;
    float r=length(z);
    c=electricWake(c,p);
    if(r>3.9) return c;

    // Small pulses follow the leader and return stroke without flashing the room.
    float phase=mod(t,BOLT_PERIOD);
    float beat=exp(-abs(phase-.08)*38.)+.64*exp(-abs(phase-.165)*51.);
    float charge=strength*smoothstep(0.,.069,t);
    float power=charge*(.78+.24*beat);
    vec2 arm=(wrist-target.xy)/target.z;
    vec2 axis=length(arm)<.001 ? vec2(0.,1.) : normalize(arm);
    float along=clamp(dot(z,axis),0.,2.5);
    float cuff=length(z-axis*along);
    float reflected=.47*exp(-cuff*cuff*3.-along*.76);
    for(int i=0;i<fingerCount;i++){
        vec2 tip=(tips[i]-target.xy)*strength/target.z;
        float u=sat(dot(z,tip)/max(.001,dot(tip,tip)));
        float d=length(z-tip*u);
        reflected=max(reflected,.65*exp(-d*d*21.));
    }
    float fieldLight=exp(-r*r*.88);
    float shade=charge*(.41*fieldLight+.13*reflected)*(1.12-exposure);
    visibility*=1.-shade;
    c*=1.-shade;
    c+=power*exposure*(.45+c)*vec3(.028,.39,.92)*(fieldLight+.68*reflected);

    // Jagged blue corona around a compact white knot. Keep the gaps transparent.
    if(r<1.25){
        vec2 v=turn(z,t*1.74);
        float n=clouds(v*4.6+vec2(-3.,5.)*t);
        float folds=clouds(z*10.-t*8.);
        float edge=r+.57*(n-.5)+.21*(folds-.5)-.047*beat;
        float core=fall(.08,.36,edge);
        float plasma=fall(.15,.72,edge);
        float filament=ring(edge,.32,.048)*smoothstep(.35,.67,folds);
        c+=power*(vec3(1.78,2.,2.23)*core+vec3(.055,.54,1.23)*plasma
            +vec3(.65,1.,1.48)*filament);
    }
    return c;
}
// Thin streams at different depths on a spinning sphere. The facing surface
// occludes the rear hemisphere and refracts ambient cyan into the rim.
vec3 sphere(vec3 c,vec2 offset){
    float charge=smoothstep(0.,2.,t);
    float surge=smoothstep(2.,LAUNCH_TIME,t);
    float radius=projectile(target,t,aspect).z*(.16+.76*charge);
    vec2 z=offset/radius;
    float r=length(z);
    if(r>3.6) return c;
    float angle=atan(z.y,z.x);
    float edge=exp(-abs(r-1.)*4.3);
    vec3 light=vec3(.032,.34,1.21)*(.88*edge+.68*exp(-r*r*.81));
    if(r<1.04){
        vec3 n=vec3(z,sqrt(max(0.,1.-r*r)));
        float fresnel=pow(1.-n.z,2.);
        vec2 flow=turn(z,t*2.54-3.2*n.z);
        float mist=clouds(flow*4.4+vec2(n.z*4.,-1.55*t));
        float veins=0.,band=0.;
        for(int i=0;i<4+detail;i++){
            float f=float(i);
            vec2 axis=turn(z,f*1.256+t*(.72+.21*f));
            vec2 plane=turn(vec2(axis.x,n.z),f*2.3+t*(2.1+.35*f));
            float d=abs(plane.x+.18*sin(axis.y*4.4+t*3.8+f)-.26*cos(f*4.));
            float lit=.32+.68*smoothstep(-.9,.65,plane.y);
            veins+=lit*exp(-d*82.);
            band+=lit*exp(-d*13.);
        }
        float spiral=angle*3.+n.z*12.+t*10.+mist*2.6;
        float ribbon=pow(.5+.5*cos(spiral),7.)*fall(.66,.99,r);
        float core=exp(-r*r*16.)*(.72+surge*.76);
        vec3 body=vec3(.008,.047,.34)+cyan*(.15+.27*band+.62*mist);
        body+=vec3(.13,.59,.96)*(ribbon+fresnel*.96);
        body+=vec3(1.03,1.38,1.63)*(veins+core+.83*ring(r,.975,.041));
        float alpha=strength*fall(.976,1.014,r)*(.79+.2*fresnel);
        visibility*=1.-alpha;
        c=mix(c,body,alpha);
        light*=1.-.94*alpha;
    }
    if(r>.99 && r<1.79){
        // A pair of tapered wind crescents becomes tighter just before launch.
        for(int i=0;i<2;i++){
            float f=float(i);
            float a=angle*(1.-2.*f)+t*(4.3+f)+f*3.1;
            float lane=1.18+.11*sin(a)+(.12-.09*surge)*sin(a*2.+f);
            float d=abs(r-lane);
            float taper=smoothstep(-.43,.81,cos(a-.4));
            light+=vec3(.56,.96,1.38)*taper*(exp(-d*56.)+.25*exp(-d*11.));
        }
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
    float progress=sat(dot(p-target.xy,ray)/max(dot(ray,ray),.00001));
    vec2 tail=p-(target.xy+ray*progress);
    float gather=smoothstep(2.,LAUNCH_TIME,t);
    if(t>=LAUNCH_TIME && dt<.12){
        float wake=length(tail)/(ball.z*(.25+.67*progress));
        if(wake<2.){
            float swirl=clouds(tail*19.+t*7.);
            float helix=.62+.26*sin(progress*24.-t*19.+swirl*4.);
            float wakeLight=exp(-wake*wake*2.)*(.13+.51*swirl)+.23*ring(wake,helix,.15);
            c+=cyan*wakeLight*smoothstep(0.,.22,t-LAUNCH_TIME)*fall(-.02,.09,dt)*exposure;
        }
    }
    if(t<LAUNCH_TIME){
        c=motionWake(c,p);
        vec2 palm=(p-target.xy)/target.z-vec2(0.,.74);
        float reflection=exp(-dot(palm,palm)*1.48);
        c+=vec3(.045,.24,.48)*(1.+c)*reflection*strength*exposure*smoothstep(.1,2.,t);
    }
    if(dt<.07){
        float bodyAlpha=fall(-.01,.07,dt);
        float before=visibility;
        c=mix(c,sphere(c,off),bodyAlpha);
        visibility=mix(before,visibility,bodyAlpha);
        c+=vec3(.21,.46,.78)*gather*bodyAlpha*exp(-r/ball.z*2.1)*(.64+.27*sin(31.*t))*strength;
    }
    if(dt>-.095){
        float pulse=max(0.,dt);
        float angle=atan(off.y,off.x);
        float burst=exposure*exp(-pulse*11.)*smoothstep(-.095,.0,dt);
        float front=waveRadius(pulse);
        float fade=fall(.04,.72,pulse);
        float d=r-front;
        float curl=sin(5.*angle-9.*pulse)+.53*sin(11.*angle+7.*pulse);
        float broken=smoothstep(-.94,.54,curl);
        float rim=ring(d,0.,.024)+.49*ring(d,-.061,.009);
        float vapor=ring(d,.027*curl,.119)*(.26+.45*broken);
        c+=vec3(.39,.82,1.54)*fade*(vapor+rim*(.33+.78*broken));
        c+=vec3(.65,1.07,1.58)*burst*exp(-r*r*13.);
    }
    return c;
}
