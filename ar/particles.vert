#version 330
uniform vec3 target;
uniform vec4 companion;
uniform float leap;
uniform vec2 viewportSize, drift[3];
uniform float t,strength,effectScale;
uniform int spell;
in vec4 seed;
out vec4 tint;
out vec2 streak;
const float TAU=6.2831853;
void main(){
    streak=vec2(0.);
    float a=seed.x*TAU;
    float life=fract(seed.y+t*(.62+seed.w));
    float amp=sin(life*3.14159);
    float width=.002+.005*seed.w;
    float aspect=viewportSize.x/viewportSize.y;
    vec2 p=target.xy;
    vec3 color=vec3(.18,.64,1.);
    if(spell==7){
        float spin=a+t*(1.5+seed.z*2.)+life*5.;
        vec2 v=vec2(cos(spin),sin(spin));
        float scale=mix(2.5,.99,smoothstep(0.,2.,t));
        vec3 ball=projectile(target,t,aspect);
        v.y*=.45+.55*seed.z;
        float tilt=floor(seed.z*3.)*1.047+t*.64;
        v=mat2(cos(tilt),sin(tilt),-sin(tilt),cos(tilt))*v;
        streak=vec2(-v.y,v.x)/max(length(v),.001);
        width*=1.55+seed.w*1.1;
        p=ball.xy+v*ball.z*(.75+scale*(1.-life)*seed.w);
        if(t>LAUNCH_TIME){
            float dt=max(0.,t-HIT_TIME);
            p=mix(p,target.xy+v*target.z*seed.w,.7*seed.z*seed.z*smoothstep(0.,.18,t-LAUNCH_TIME));
            width*=1.+.36*smoothstep(LAUNCH_TIME,HIT_TIME,t);
            if(t>HIT_TIME){
                streak=vec2(cos(a),sin(a));
                p=ball.xy+streak*waveRadius(dt)*(.41+seed.w*.77);
                width*=1.+2.*exp(-dt*6.);
                p.y+=dt*dt*.32;
                amp=(1.-smoothstep(.06,1.09,dt))*(.54+.46*seed.z);
            }
        }
    }else if(spell==8){
        color=vec3(1.,.10+.28*seed.w,.026);
        if(t<3.){
            float rad=(1.-life)*(.29+.31*seed.z);
            p+=vec2(cos(a+t*.6),sin(a+t*.6))*rad;
            amp*=.34+.45*t/3.;
            width*=.64;
        }else{
            float when=t-3.;
            float y=fract(seed.y-when*(.037+.125*seed.w));
            p=vec2(seed.x*aspect+.053*sin(when*.93+seed.y*53.+y*5.),y);
            amp=sin(3.14159*y)*(.31+.62*pow(seed.w,2.))*smoothstep(0.,.55,when);
            width*=1.26;
        }
    }else if(spell==3){
        // Short-lived sparks ejected by a burst, slowing and dropping as they cool.
        float clock=seed.y+t*(2.7+seed.w*2.1);
        life=fract(clock);
        a+=floor(clock)*2.40;
        vec2 dir=vec2(cos(a),sin(a));
        float speed=.92+3.1*seed.z*seed.z;
        float drag=1.+life*.78;
        vec2 velocity=dir*(speed/(drag*drag))+vec2(0.,1.16*life);
        vec2 past=mix(p,drift[0],min(1.,life*3.));
        past=mix(past,drift[1],clamp(3.*life-1.,0.,1.));
        past=mix(past,drift[2],clamp(3.*life-2.,0.,1.));
        p=mix(p,past,strength*(.42+.52*seed.w));
        streak=velocity/max(.001,length(velocity));
        p+=target.z*(dir*(.18+life*speed/drag)+vec2(0.,.58*life*life));
        color=mix(vec3(.69,.96,1.16),vec3(.015,.28,1.),smoothstep(.04,.57,life));
        width=target.z*(.036+.059*length(velocity));
        amp=(1.-smoothstep(.12,.88,life))*smoothstep(.0,.08,life)*(.55+.45*seed.w);
    }else if(spell==4){
        p=vec2(.5*aspect,.88)+vec2(.44*cos(a),sin(a)*.124)*effectScale;
        p+=vec2(.032*sin(seed.y*TAU+4.*life),-life*life*.85*seed.w);
        float u=clamp(leap,0.,1.);
        p=mix(p,companion.xy+vec2(cos(a+t),sin(a+t))*companion.z*(.74+seed.z*.48),u);
        amp*=(1.-smoothstep(9.,10.,t))*(1.-.89*smoothstep(.84,1.25,leap));
        width*=1.-.5*u;
        color=vec3(1.,.59,.19);
    }else{
        bool multi=spell==6;
        float i=multi?floor(seed.z*7.):0.;
        float elapsed=shotAge(t,i);
        float travel=flightTime(multi);
        float hit=max(0.,elapsed-travel);
        float lag=.36*seed.y*seed.y*(1.-smoothstep(.0,.12,hit));
        float u=clamp((elapsed-lag)/travel,0.,1.);
        vec3 ball=fireball(p,aspect,i,u,multi);
        vec2 dir=vec2(cos(a),sin(a));
        float speed=(.81+1.87*seed.w);
        float driftTime=hit/(1.+1.32*hit);
        float radius=effectScale*ball.z*(.035+.255*u*u+speed*driftTime);
        p=ball.xy+radius*dir*(.64+.76*seed.w);
        p.y+=hit*hit*.51-.115*seed.y*u;
        vec2 v=dir*speed+vec2(0.,hit*1.42-.41*seed.y);
        streak=v/max(length(v),.001);
        color=mix(vec3(1.6,.85,.28),vec3(1.,.14,.018),clamp(hit+seed.y*.68,0.,1.));
        amp=(.52+.48*amp)*smoothstep(0.,.17,elapsed)*(1.-smoothstep(.11,1.15,hit));
        width*=1.42+4.2*exp(-hit*5.)*smoothstep(.95,1.,u);
    }
    gl_Position=vec4(p.x*2./aspect-1.,1.-p.y*2.,0.,1.);
    gl_PointSize=max(1.,width*viewportSize.y*amp);
    tint=vec4(color,amp*strength*min(1.,t*4.));
}
