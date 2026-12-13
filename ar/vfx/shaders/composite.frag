#version 330
in vec2 uv;
out vec4 frag;
uniform sampler2D camera, fx;
uniform vec2 crop, stepUV;
uniform int spell;
uniform float bloom, gain,t,aspect;

#include "geometry.glsl"
#include "iris.glsl"

vec3 bright(vec2 at){
    vec3 energy=texture(fx,at).rgb;
    return max(vec3(0.),energy-.72);
}
void main(){
    vec2 p=uv*vec2(aspect,1.);
    vec2 shake=vec2(0.);
    if(spell==5||spell==6){
        float dt=shotAge(t,0.)-flightTime(spell==6);
        if(dt>0.){
            float since=dt-(spell==6?min(6.,floor(dt/SHOT_INTERVAL))*SHOT_INTERVAL:0.);
            float k=(spell==6?.004:.012)*exp(-since*(spell==6?17.:7.));
            shake=k*vec2(sin(t*131.),cos(t*106.));
        }
    }
    if(spell==4){
        float kick=.006*exp(-abs(t-.36)*13.);
        shake=kick*vec2(sin(94.*t),cos(121.*t));
    }
    if(spell==7 && t>=HIT_TIME){
        float dt=t-HIT_TIME;
        vec2 d=p-vec2(.5*aspect,.485);
        shake=.014*exp(-dt*6.)*vec2(sin(dt*118.),cos(dt*92.));
        float dist=length(d);
        float x=(dist-waveRadius(dt))/.062;
        float lens=.050*x*exp(-x*x)*(1.-smoothstep(.05,.71,dt));
        shake+=lens*d/max(.001,dist)/vec2(aspect,1.);
    }
    vec3 base=texture(camera,(uv+shake-.5)*crop+.5).bgr;
    if(spell==0){ frag=vec4(base,1.); return; }
    // RGB is the signed lighting contribution. A carries original camera visibility.
    vec2 st=vec2(uv.x,1.-uv.y);
    vec4 layer=texture(fx,st);
    vec3 light=layer.rgb;
    if(bloom>0.){
        vec2 d=stepUV*2.3;
        vec3 glow=bright(st+d)+bright(st-d)+bright(st+vec2(-d.x,d.y))+bright(st+vec2(d.x,-d.y));
        light+=min(glow,vec3(3.))*(.048*bloom);
    }
    vec3 c=base*layer.a+light*gain;
    // Soft shoulder for highlights. Leave unlit whites and fine camera detail intact.
    vec3 knee=min(vec3(.995),max(base*layer.a,vec3(.76)));
    vec3 excess=max(c-knee,vec3(0.));
    c=min(c,knee)+excess/(1.+excess/(1.-knee));
    if(spell==8){
        c=irisEffect(c,p,iris0,lid0,eyeAngles.x);
        c=irisEffect(c,p,iris1,lid1,eyeAngles.y);
    }
    frag=vec4(c,1.);
}
