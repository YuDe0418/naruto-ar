vec3 halo(vec3 base, vec2 p, vec3 anchor, float intensity){
    vec2 v=(p-anchor.xy)/max(anchor.z,.001);
    return base+vec3(.1,.4,1.)*intensity*exp(-dot(v,v));
}
