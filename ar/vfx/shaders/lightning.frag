#version 330
in vec2 local;
flat in vec4 profile;
out vec4 frag;

void main(){
    float foot=clamp(local.x,0.,profile.x);
    float d=length(local-vec2(foot,0.));
    float w=mix(profile.y,profile.z,foot/profile.x);
    float power=profile.w;
    float r=d/(w+.19);
    if(r>11.) discard;
    // A thin incandescent filament inside a blue sheath. Keep subpixel tips soft.
    float core=1.-smoothstep(w-.65,w+.65,d);
    float sheath=exp(-.41*r*r);
    float halo=exp(-.074*r*r);
    float spill=exp(-.027*r*r);
    float heat=power*smoothstep(.0,.46,w);
    vec3 rgb=vec3(.02,.10,.51)*spill+vec3(.015,.23,.55)*halo+vec3(.06,.91,1.64)*sheath;
    rgb+=vec3(1.68,1.95,2.1)*core*smoothstep(.15,.78,power);
    // Max emission / min visibility blending prevents white blobs at joints.
    frag=vec4(rgb*heat,1.-min(1.,(.43*spill+.46*halo+.54*sheath)*heat));
}
