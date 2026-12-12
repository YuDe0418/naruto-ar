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
