#version 330
in vec2 uv;
out vec4 frag;
uniform sampler2D camera, emptyRoom, sprites, field, seals;
uniform sampler2D nowBody, echoA, echoB, echoC, echoD;
uniform vec2 crop, wrist;
uniform vec3 target;
uniform int spell, variant;
uniform float t, aspect, strength;

uniform int detail, fingerCount;
uniform float effectScale;
uniform vec2 tips[5],trail[3];
float visibility=1., exposure=1.;

#include "geometry.glsl"
#include "common.glsl"
#include "guardian.glsl"
#include "companion.glsl"
#include "moon.glsl"
#include "bodies.glsl"
#include "energy.glsl"
#include "fire.glsl"

void main(){
    vec2 p=uv*vec2(aspect,1.);
    vec2 off=p-target.xy;
    vec3 base=source(camera,uv);
    vec3 c=base;
    exposure=1.15-.69*dot(base,vec3(.2126,.7152,.0722));
    if(spell==1) c=cloneScene(c,p);
    if(spell==2||spell==4) c=creature(c,p,spell==2);
    if(spell==3) c=lightning(c,p,off);
    if(spell==5||spell==6) c=fire(c,p,spell==6);
    if(spell==7) c=throwSphere(c,p);
    if(spell==8) c=lunarScene(c,p);
    if(spell!=0) c*=1.-.18*smoothstep(.31,.75,length(uv-.5))*smoothstep(.0,.31,t);
    // Retain the high-frequency camera signal through the final full-size pass.
    frag=vec4(c-base*visibility,visibility);
}
