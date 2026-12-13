uniform vec4 iris0,iris1,lid0,lid1;
uniform vec2 eyeAngles;
const vec3 crimson=vec3(1.0,.045,.027);

float triangleEdge(vec2 p){
    return max(-p.y,abs(p.x)*.8660254+p.y*.5);
}
vec3 irisSample(vec3 c,vec2 p,vec4 eye,vec4 lid,float tilt){
    if(eye.w<=0. || eye.z<=0.) return c;
    vec2 z=turn(p-eye.xy,-tilt)/eye.z;
    float r=length(z);
    if(r>5.) return c;
    vec2 local=turn(p-lid.xy,-tilt)*2./lid.zw;
    float opening=fall(.81,1.13,local.x*local.x+abs(local.y));
    float glow=eye.w*(.145+.09*sin(5.*t));
    c+=crimson*glow*exp(-r*.84);
    if(r>1.1||opening<=.001) return c;
    float a=atan(z.y,z.x);
    float filaments=.5+.5*sin(81.*a+cos(r*4.+a*12.)*4.);
    vec3 red=vec3(1.,.034,.02)*(.92+.19*filaments-.32*r);
    red+=vec3(.22,.102,.026)*ring(r,.79,.16);
    // Accelerate as the eye opens, then settle into a slow rotation at reveal.
    float wind=min(t/3.,1.);
    float theta=t*.46+5.55*wind*wind*(3.-2.*wind);
    vec2 q=turn(z,theta);
    float d=max(triangleEdge(q),triangleEdge(-q));
    float star=min(triangleEdge(q),triangleEdge(-q));
    float pattern=max(fall(.40,.48,star),ring(d,.47,.052));
    // Six tapered points enclosing a fine red ring and a dark pupil.
    pattern*=smoothstep(.20,.33,r);
    pattern=max(pattern,ring(r,.924,.083));
    pattern=max(pattern,fall(.18,.261,r));
    vec3 pigment=mix(red,vec3(.027,.007,.014),pattern);
    pigment+=vec3(.93,.64,.48)*fall(.032,.138,length(z-vec2(-.31,-.35)));
    pigment+=vec3(.48,.16,.09)*fall(.0,.062,length(z-vec2(-.12,-.41)));
    float flare=exp(-abs(t-2.92)*6.);
    pigment+=vec3(.76,.17,.038)*flare*ring(r,.72,.16)*(1.-pattern);
    float glint=smoothstep(.63,.93,max(c.r,c.g));
    float alpha=opening*fall(.89,1.055,r)*eye.w;
    return mix(c,pigment+vec3(glint*.53),alpha);
}


// Preserve lid registration and fine markings at the actual display resolution.
// Only pixels touching the iris need subpixel coverage.
vec3 irisEffect(vec3 c,vec2 p,vec4 eye,vec4 lid,float angle){
    if(eye.w<=0. || eye.z<=0.) return c;
    if(length(p-eye.xy)>1.1*eye.z+stepUV.y)
        return irisSample(c,p,eye,lid,angle);
    vec2 d=vec2(.375,.125)*stepUV.y;
    vec2 e=vec2(-d.y,d.x);
    return .25*(irisSample(c,p+d,eye,lid,angle)+irisSample(c,p-d,eye,lid,angle)
               +irisSample(c,p+e,eye,lid,angle)+irisSample(c,p-e,eye,lid,angle));
}
