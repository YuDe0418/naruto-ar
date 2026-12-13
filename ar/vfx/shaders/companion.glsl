uniform sampler2D motion;
uniform vec4 companion; // skull centre, head radius, roll
uniform float leap,heading;

// All frames are separately drawn poses. The eyes, wings, paws, spine and
// tail have different motion; the trajectory only places them in the scene.
vec4 travelling(vec2 pos,bool flip){
    if(max(abs(pos.x-.5),abs(pos.y-.5))>.499) return vec4(0.);
    int pose=int(mod(floor(max(0.,leap)*(variant==0?20.:13.)),4.));
    if(variant==0 && leap>.44) pose=leap<.82?1:2;
    if(flip) pos.x=1.-pos.x;
    float l=pose==0?0.:(pose==1?.242:(pose==2?.505:.755));
    float r=pose==0?.242:(pose==1?.505:(pose==2?.755:1.));
    vec4 sampleColor=texture(motion,vec2(mix(l,r,pos.x),(.5*pos.y+.5*float(variant))));
    sampleColor.a=smoothstep(.847,.956,sampleColor.a);
    return sampleColor;
}

vec3 spirit(vec3 c,vec2 p,vec2 feet,float size,float k){
    float u=sat(leap);
    bool feline=variant==0;
    float jump=feline?smoothstep(.39,1.,u):smoothstep(.0,1.,u);
    float stride=feline?smoothstep(.0,.48,u):u;
    vec2 base=feet-vec2(0.,size*.457);
    vec2 destination=companion.xy;
    float travel=feline?.39*stride+.61*jump:jump;
    float scale=mix(size,companion.z*1.42,smoothstep(0.,1.,u));
    vec2 location=mix(base,destination,vec2(travel,jump));
    // Run along the seal before taking off, then follow a ballistic arc.
    if(feline){
        location.y+=u<1.?.112*sin(3.14159*stride*.61)*(1.-jump):0.;
        location.y-=.178*sin(3.14159*jump);
        location.y-=.016*abs(sin(u*31.416))*fall(.30,.43,u);
        location.x+=heading*.09*sin(3.14159*u);
    }else{
        location.x+=heading*.226*sin(3.14159*u)*sin(3.14159*u);
        location.y-=.126*sin(3.14159*u)+.027*sin(20.42*u)*sin(3.14159*u);
    }
    float settle=max(leap-1.,0.);
    location.y+=scale*.074*exp(-9.*settle)*sin(settle*21.);
    float land=smoothstep(.89,1.,u);
    float tilt=companion.w*land;
    float alpha=k*mix(1.,strength,smoothstep(0.,.7,u))*fall(.77,.96,u);
    vec2 d=turn(p-location,-tilt);
    vec2 pos=d/scale+.5;
    vec2 shadow=(p-vec2(location.x,mix(feet.y,location.y+.39*scale,land)))/scale;
    c*=1.-.62*exp(-dot(shadow*vec2(2.8,10.),shadow*vec2(2.8,10.)))*alpha*(1.-.86*sin(jump*3.14159));
    float flight=smoothstep(0.,.09,u)*fall(.91,1.,u);
    if(max(abs(pos.x-.5),abs(pos.y-.5))<.499){
        vec4 still=spriteCell(pos,0.);
        vec4 moving=travelling(pos,heading<0.&&feline);
        vec3 tint=mix(vec3(1.),vec3(1.24,1.09,.81),smoothstep(.68,1.,pos.y)*.8);
        c=mix(c,still.rgb*tint,(1.-flight)*alpha*still.a);
        c=mix(c,moving.rgb*tint,flight*alpha*moving.a);
        visibility*=(1.-(1.-flight)*alpha*still.a)*(1.-flight*alpha*moving.a);
    }
    // A short glint marks contact with the head, after the running sprite fades.
    float contact=exp(-abs(leap-.96)*15.)*strength;
    float radiusFromHead=length(d)/max(.001,scale);
    c+=gold*contact*(.73*exp(-radiusFromHead*2.)+.54*ring(radiusFromHead,.69,.09));
    if(t<1.6){
        c=smoke(c,p-base+vec2(0.,.04),t*1.52,size*.53,1.);
        c=smoke(c,p-feet+vec2(.27,.13),t*1.38-.12,size*.33,2.);
        c=smoke(c,p-feet-vec2(.3,-.1),t*1.07-.07,size*.34,3.);
    }
    if(leap>.62 && strength>0.){
        vec2 delta=p-destination;
        float radius=companion.z*(1.+.07*exp(-abs(leap-1.)*17.));
        vec2 q=turn(delta,-companion.w)/radius;
        float cover=k*strength*smoothstep(.80,1.,u);
        c*=1.-.39*cover*fall(.99,1.145,length(q-vec2(.03,.086)));
        visibility*=1.-cover*fall(.95,1.14,length(q));
        c=mix(c,guardian(c,q,feline,leap),cover);
        c=smoke(c,delta,(leap-.65)*1.95,radius*1.21,4.);
        if(t>=8.92) c=smoke(c,delta,t-8.92,radius*1.26,5.);
    }
    return c;
}
