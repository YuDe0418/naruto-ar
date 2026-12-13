vec2 turn(vec2 p,float a){
    float c=cos(a),s=sin(a);
    return vec2(c*p.x-s*p.y,s*p.x+c*p.y);
}
float sat(float x){return clamp(x,0.,1.);}
float fall(float a,float b,float x){return 1.-smoothstep(a,b,x);}
float ring(float r,float radius,float width){
    return fall(0.,width,abs(r-radius));
}
