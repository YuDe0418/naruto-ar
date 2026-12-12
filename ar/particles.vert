#version 330
uniform vec3 target;
uniform vec4 companion;
uniform float leap;
uniform vec2 viewportSize;
uniform float t,strength;
uniform int spell;
in vec4 seed;
out vec4 tint;
const float TAU=6.2831853;
void main(){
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
        p=ball.xy+v*ball.z*(.75+scale*(1.-life)*seed.w);
        if(t>LAUNCH_TIME){
            float dt=max(0.,t-HIT_TIME);
            p=mix(p,target.xy+v*target.z*seed.w,.7*seed.z*seed.z);
            width*=1.+2.*smoothstep(LAUNCH_TIME,HIT_TIME,t);
            if(t>HIT_TIME){
                p=ball.xy+vec2(cos(a),sin(a))*(.07+(.54+seed.w*1.47)*dt);
                p.y+=dt*dt*.32;
                amp=(1.-smoothstep(.06,1.09,dt))*(.62+.38*seed.x);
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
        p+=vec2(cos(a),sin(a))*target.z*(.38+life*(1.+seed.z*1.65));
        p.y+=target.z*life*life*.68;
    }else if(spell==4){
        p=vec2(.5*aspect+.44*cos(a),.88+sin(a)*.124);
        p+=vec2(.032*sin(seed.y*TAU+4.*life),-life*life*.85*seed.w);
        float u=clamp(leap,0.,1.);
        p=mix(p,companion.xy+vec2(cos(a+t),sin(a+t))*companion.z*(.74+seed.z*.48),u);
        amp*=(1.-smoothstep(9.,10.,t))*(1.-.89*smoothstep(.84,1.25,leap));
        width*=1.-.5*u;
        color=vec3(1.,.59,.19);
    }else{
        bool multi=spell==6;
        float i=multi?floor(seed.z*7.):0.;
        float elapsed=t-.55-i*.275;
        float travel=multi?1.04:1.48;
        float u=clamp((elapsed-.42*seed.y)/travel,0.,1.);
        float hit=max(0.,elapsed-travel);
        vec2 dest=multi?vec2(aspect*(.18+.32*mod(i*2.,3.)),.26+.22*mod(i,3.)+.13*sin(i*9.)):vec2(.5*aspect,.47);
        p=mix(p,dest,u)+vec2(.064*sin(7.*i),-.13)*sin(u*3.14159);
        float radius=(multi?.5:1.)*(.035+.26*u*u+hit*(.96+seed.w));
        p+=radius*vec2(cos(a),sin(a))*(.67+.88*seed.w);
        p.y+=hit*hit*.59-.15*seed.y*u;
        color=vec3(1.,.24+.5*seed.w,.05);
        amp=(.6+.4*amp)*smoothstep(0.,.23,elapsed)*(1.-smoothstep(.15,1.18,hit));
        width*=1.5;
    }
    gl_Position=vec4(p.x*2./aspect-1.,1.-p.y*2.,0.,1.);
    gl_PointSize=max(1.,width*viewportSize.y*amp);
    tint=vec4(color,amp*strength*min(1.,t*4.));
}
