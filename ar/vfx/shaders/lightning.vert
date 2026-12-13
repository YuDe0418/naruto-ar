#version 330
// Each instance is one short section of a tapered, round-ended channel.
in vec4 segment, span, pulse;
uniform vec2 anchors[6];
uniform vec3 target;
uniform float aspect, height, age, strength, palmSize;
out vec2 local;
flat out vec4 profile; // length, widths at the two ends, intensity

// On the second strike the same junctions jump together, never drift apart.
vec2 restrike(vec2 p){
    vec2 bends=sin(mat2(18.,-11.,9.,17.)*p);
    return p+.041*bends*min(1.,length(p)*length(p-vec2(1.,0.))*5.);
}

void main(){
    float t=age-pulse.y;
    float front=clamp((t-span.x)/(span.y-span.x),0.,1.);
    float decay=1.-smoothstep(.202+pulse.z,.309+pulse.z,t);
    if(front<=0. || decay<=0. || strength<=0.){
        gl_Position=vec4(2.,2.,0.,1.);
        return;
    }
    int anchor=int(pulse.x);
    vec2 axis=anchors[anchor]-target.xy;
    if(anchor==5){
        axis=length(axis)<.001 ? vec2(0.,1.) : normalize(axis);
    }else{
        axis/=max(palmSize,.001);
        axis/=max(1.,length(axis)/2.05);
    }
    mat2 basis=mat2(axis,vec2(-axis.y,axis.x));
    vec2 a=basis*(t<.15 ? segment.xy : restrike(segment.xy));
    vec2 b=basis*(t<.15 ? segment.zw : restrike(segment.zw));
    vec2 d=(b-a)*front;
    float reach=target.z*height;
    float len=length(d)*reach;
    if(len<.001){
        gl_Position=vec4(2.,2.,0.,1.);
        return;
    }
    // The dim leader opens the path. The hot return travels back toward the hand.
    float strike=smoothstep(.066,.084,t+span.x*.20);
    float first=1.-smoothstep(.105,.15,t);
    float echo=pulse.w*smoothstep(.143,.158,t)*(1.-smoothstep(.176,.222,t));
    // Keep close-up discharges local even when the hand fills the view.
    float radius=length(a+.5*d)*max(1.,target.z/.123);
    float falloff=1.-smoothstep(2.,4.25,radius);
    // Soften only distant forks near the upper centre of a portrait composition.
    vec2 offset=(a+.5*d)*target.z;
    vec2 headroom=target.xy+offset-vec2(.5*aspect,.30);
    float centre=1.-smoothstep(.10,.26,length(headroom*vec2(1.,.79)));
    falloff*=1.-.92*centre*smoothstep(.14,.31,length(offset));
    float power=(.26+strike*(.33+.54*first+.68*echo))*decay*strength*falloff;
    float scale=clamp(reach*.026,.86,max(.86,height*.005))*(.75+.25*power);
    vec2 widths=vec2(span.z,mix(span.z,span.w,front))*scale;
    profile=vec4(len,widths,power);

    float pad=max(widths.x,widths.y)*11.+2.2;
    vec2 corner=vec2(gl_VertexID%2,gl_VertexID/2);
    local=mix(vec2(-pad),vec2(len+pad,pad),corner);
    vec2 dir=d*reach/len;
    vec2 p=target.xy+a*target.z+mat2(dir,vec2(-dir.y,dir.x))*local/height;
    gl_Position=vec4(p.x*2./aspect-1.,1.-p.y*2.,0.,1.);
}
