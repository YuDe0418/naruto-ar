// Perspective of a projectile travelling along the camera ray. Both the
// luminous core and particle pass use the same projected position and radius.
vec3 projectile(vec3 start,float elapsed,float aspect){
    float u=clamp((elapsed-LAUNCH_TIME)/(HIT_TIME-LAUNCH_TIME),0.,1.);
    float depth=1.-u*.84;
    float s=clamp((1./depth-1.)/5.25,0.,1.);
    vec2 center=mix(start.xy,vec2(.5*aspect,.485),s*.58+u*.42);
    float radius=mix(start.z,.55,s);
    return vec3(center,radius);
}

// The expanding light and the camera distortion must travel together.
float waveRadius(float dt){
    return .105+2.82*dt/(1.+1.64*dt);
}

const float FIRE_AT=.55, SHOT_INTERVAL=.275;
float flightTime(bool multi){return multi?1.04:1.48;}
float shotAge(float elapsed,float i){return elapsed-FIRE_AT-i*SHOT_INTERVAL;}

// Seven alternating lanes. Progress changes speed but never shifts an audio cue.
vec3 fireball(vec2 origin,float aspect,float i,float u,bool multi){
    vec2 dst=vec2(.5*aspect,.47);
    if(multi){
        const vec2 lanes[7]=vec2[7](vec2(.16,.31),vec2(.83,.34),vec2(.36,.72),
            vec2(.64,.18),vec2(.17,.67),vec2(.81,.68),vec2(.50,.52));
        dst=lanes[int(i)]*vec2(aspect,1.);
    }
    float progress=multi?u+sin(i*4.)*.33*u*(1.-u):u;
    vec2 bend=vec2(.073*sin(7.*i),-.13+(multi?.082*cos(i*8.):0.));
    vec2 center=mix(origin,dst,progress)+bend*(4.*progress*(1.-progress));
    return vec3(center,multi?.45+.078*sin(i*3.7):1.);
}
