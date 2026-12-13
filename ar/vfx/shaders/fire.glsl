// Roll the outer plume backwards along the tangent of each arc.
vec3 fire(vec3 c,vec2 p,bool multi){
    vec2 origin=target.xy;
    vec2 src=p-origin;
    float heat=smoothstep(0.,.5,t)*fall(multi?2.15:.54,multi?2.46:.87,t);
    float duration=flightTime(multi);
    float breath=multi?.62+.38*cos(TAU*max(t-FIRE_AT,0.)/SHOT_INTERVAL):1.;
    c+=vec3(1.,.43,.092)*heat*breath*exposure*(.71+c)*exp(-length(src)*10.);
    for(int i=0;i<7;i++){
        if(!multi && i>0) break;
        float j=float(i);
        float age=shotAge(t,j);
        if(age<0. || age>duration+1.18) continue;
        float u=min(age/duration,1.);
        float hit=max(0.,age-duration);
        vec3 ball=fireball(origin,aspect,j,u,multi);
        float grow=1.-exp(-hit*7.);
        float size=effectScale*ball.z*(.038+.217*u*u+.031*u+.23*grow);
        vec2 z=(p-ball.xy)/size;
        float r=length(z);
        float flash=smoothstep(.938,1.,u)*exp(-hit*9.);
        float fade=fall(.12,1.16,hit)*smoothstep(0.,.041,age);
        vec2 prev=fireball(origin,aspect,j,max(0.,u-.38),multi).xy;
        vec2 ray=ball.xy-prev;
        float along=sat(dot(p-prev,ray)/max(.00001,dot(ray,ray)));
        vec2 tail=(p-prev-ray*along)/size;
        float width=length(tail);
        if(width<1.46 && hit<.24){
            float plume=clouds(tail*2.6+vec2(age*5.,j+along*5.));
            float shape=width+(1.-along)*.52-plume*.6;
            float trail=fall(.2,.92,shape)*smoothstep(0.,.5,along)*fall(.0,.24,hit);
            c+=mix(vec3(.96,.091,.013),vec3(1.55,.68,.074),fall(-.2,.31,shape))*trail;
        }
        if(r>3.4) continue;
        float shock=ring(r,1.+hit*3.8,.038)*flash;
        vec3 shine=vec3(1.,.26,.042)*((.48+.81*flash)*exp(-.94*r)+shock)*fade;
        if(r<2.12){
            vec2 forward=ray/max(length(ray),.066);
            vec2 q=z+forward*max(-dot(z,forward),0.)*.22;
            // Expand hot pockets away from the core, then let the cooler smoke rise.
            float angle=atan(q.y,q.x);
            vec2 flow=turn(q,.31*sin(age*3.+j)-.57*r)/(1.+.48*grow);
            flow+=vec2(j*4.17,age*2.64);
            float flame=clouds(flow*1.89);
            float folds=clouds(q*4.8+flame*2.7+vec2(j,age*3.1));
            float tongues=sin(6.*angle+r*4.-age*7.+folds*3.);
            float edge=length(q*vec2(1.,q.y<0.?.84:1.))+.84*(folds-.5)+.56*(flame-.5);
            edge+=.081*tongues*smoothstep(.28,1.,r);
            float core=1.-edge+.32*flash-.99*hit;
            float hot=core+.39*(flame-.5);
            vec3 col=mix(vec3(.39,.019,.006),vec3(1.39,.128,.012),smoothstep(-.16,.09,hot));
            col=mix(col,vec3(1.75,.59,.032),smoothstep(.09,.31,hot));
            col=mix(col,vec3(1.88,1.42,.28),smoothstep(.31,.61,hot));
            col+=vec3(1.,1.,1.62)*smoothstep(.63,.97,hot);
            col+=vec3(.74,.39,.048)*ring(core,.18,.058)*smoothstep(.35,.67,folds);
            if(!multi && r>.78 && r<1.79){
                vec2 warp=vec2(flame-.5,folds-.5)*.047*fade;
                float haze=smoothstep(.78,1.04,r)*fall(1.19,1.79,r);
                c+=haze*(source(camera,uv+warp)-source(camera,uv));
            }
            float soot=fall(.89,1.39,edge)*fade*smoothstep(.05,.43,hit);
            float ash=soot*(.85-.36*folds);
            c=mix(c,vec3(.06,.028,.025)+vec3(.42,.21,.15)*folds,ash);
            float opacity=smoothstep(-.17,.065,core)*fade;
            visibility*=(1.-opacity)*(1.-ash);
            c=mix(c,col,opacity);
            if(hit>.12){
                float smoke=clouds(z*3.+vec2(j*9.,hit*3.2));
                float veil=fall(.19,1.26,length(z+vec2(0.,hit*.59))+.74*(smoke-.5));
                float alpha=veil*.72*smoothstep(.12,.55,hit)*fade;
                vec3 haze=vec3(.054,.043,.062)+.29*smoke+vec3(.43,.072,.01)*fall(.18,.71,hit);
                visibility*=1.-alpha;
                c=mix(c,haze,alpha);
            }
        }
        c+=shine*(.62+.4*exposure)*fall(2.18,3.4,r);
    }
    return c;
}
