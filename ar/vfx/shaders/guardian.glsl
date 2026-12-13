// A round head in camera space, with features shaded in the animal's local
// frame. Positive Y points down, positive Z towards the camera.
uniform vec2 poseAngles;
uniform vec3 expression; // screen-left eyelid, screen-right eyelid, jaw
const vec3 ink=vec3(.070,.049,.092);
const vec3 ivory=vec3(1.,.957,.828);
const vec3 umber=vec3(.293,.135,.115);
const vec3 lacquer=vec3(.776,.113,.077);

float cut(float d){return fall(-.003,.003,d);}
float oval(vec2 p, vec2 extent){return length(p/extent)-1.;}
float blade(vec2 p,vec2 a,vec2 b,float w){
    vec2 v=b-a;
    float h=sat(dot(p-a,v)/dot(v,v));
    return cut(length(p-a-v*h)-w*(1.-h*h));
}
vec3 gemEye(vec3 c,vec2 e,bool cat,float blink,float side){
    // e is mirrored across the nose. Draw the lids over a fixed iris.
    float k=1.-smoothstep(.0,.99,blink);
    float x=e.x;
    float y=e.y+(cat?.205:.115)*x;
    float arc=sqrt(max(0.,1.-x*x));
    float lower=(cat?.51:.91)*arc;
    float upper=(cat?-.48:-.91)*arc;
    float crease=arc*.16;
    float a=mix(crease,upper,k);
    float b=mix(crease,lower,k);
    float eye=max(max(a-y,y-b),abs(x)-1.);
    vec3 irisColor=cat?vec3(.086,.82,.94):vec3(1.,.622,.078);
    vec2 r=vec2(e.x*side,e.y)/(cat?.535:.92);
    float v=length(r);
    float fibers=sin(55.*atan(r.y,r.x)+7.*v);
    vec3 jewel=irisColor*(.67+.45*r.y+.094*fibers);
    jewel+=vec3(.67,.47,.125)*smoothstep(.15,.9,r.y)*fall(.7,.99,v);
    jewel=mix(jewel,ink,smoothstep(.81,.97,v));
    if(cat) jewel=mix(jewel,ivory,smoothstep(1.,1.07,v));
    float pupil=length(r*vec2(cat?1.78:1.,1.));
    jewel=mix(jewel,ink*.55,fall(.59,.63,pupil));
    jewel*=mix(.49,1.,smoothstep(.02,.28,y-a));
    jewel+=vec3(.96,1.,1.)*fall(.136,.16,length(r+vec2(.275,.34)));
    jewel+=vec3(.82,.88,1.)*fall(.037,.07,length(r-vec2(.28,.35)));
    float rim=(y<crease?.175:.084)+.034*x;
    c=mix(c,ink,fall(rim-.014,rim+.014,eye));
    c=mix(c,jewel,fall(-.02,.007,eye)*smoothstep(.015,.12,k));
    return c;
}

vec3 snowFur(vec2 uv){
    vec3 light=vec3(.905,.938,.995);
    vec3 cool=vec3(.485,.57,.746);
    vec3 c=mix(cool,light,fall(.44,.88,length(uv*vec2(1.,.87))));
    vec2 q=vec2(uv.x,uv.y+.19)*vec2(5.9,6.9);
    q+=.14*sin(q.yx*3.4)+.105*sin(q.yx*1.9);
    vec2 id=floor(q), f=fract(q)-.5;
    float seed=noiseAt(id*14.+58.);
    float r=length(f*vec2(1.,1.23));
    float edge=.18+seed*.148;
    float rosette=fall(edge-.016,edge+.017,r);
    rosette*=sat(.32+smoothstep(edge*.32,edge*.60,r)+step(.51,seed));
    float mask=smoothstep(.40,.57,length(vec2(uv.x,uv.y-.02)))*fall(.43,.66,uv.y);
    return mix(c,vec3(.137,.16,.248),rosette*mask);
}

vec3 leopard(vec2 p,vec3 fur){
    float side=sign(p.x);
    vec2 q=vec2(abs(p.x),p.y);
    float x=q.x,y=q.y;
    vec3 c=fur;
    vec3 pearl=vec3(.973,.98,1.);
    vec3 blue=vec3(.429,.544,.711);
    // Temple flashes, cheek tufts, a pale central blaze and a dark tear line.
    float bib=y-.22-.12*cos(x*5.)+.09*sin(x*21.);
    c=mix(c,pearl,smoothstep(-.01,.0,bib));
    c=mix(c,blue,blade(q,vec2(.54,.51),vec2(.89,.245),.065));
    c=mix(c,ink,blade(q,vec2(.68,.375),vec2(.94,.085),.043));
    c=mix(c,pearl,cut(oval(q-vec2(.365,.02),vec2(.325,.239))));
    c=mix(c,pearl,cut(x-.109-.206*y+.057*sin(7.*y)));
    c=mix(c,ink,blade(q,vec2(.211,.082),vec2(.265,.311),.034));
    c=mix(c,ink,blade(q,vec2(.19,-.159),vec2(.698,-.331),.045));
    c=mix(c,ink,blade(q,vec2(.647,-.095),vec2(.845,-.247),.047));
    c=mix(c,lacquer,blade(q,vec2(.53,.154),vec2(.786,.021),.039));
    c=mix(c,lacquer,blade(q,vec2(.607,.204),vec2(.784,.103),.02));
    c=gemEye(c,(q-vec2(.399,-.017))/.245,true,side<0.?expression.x:expression.y,side);
    // Open jaw behind the projecting muzzle and upper canines.
    float j=expression.z;
    vec2 m=q-vec2(0.,.474+.105*j);
    float mouth=oval(m,vec2(.243,.041+.157*j));
    c=mix(c,ink,cut(mouth));
    if(mouth<0.){
        c=mix(c,vec3(.36,.063,.108),cut(mouth+.18));
        c=mix(c,vec3(.934,.352,.434),cut(oval(m-vec2(0.,.14),vec2(.159,.098))));
        float fang=max(abs(x-.174)-.033+.26*(y-.476),y-.589);
        c=mix(c,ivory,cut(fang));
    }
    float pad=oval(q-vec2(.143,.343),vec2(.211,.151));
    c=mix(c,ink,cut(pad-.053));
    c=mix(c,mix(vec3(.739,.793,.875),pearl,fall(.4,.48,y)),cut(pad));
    for(int i=0;i<3;i++){
        float f=float(i);
        vec2 base=vec2(.16+.042*mod(f,2.),.353+.038*f);
        c=mix(c,ink,cut(length(q-base)-.011));
        vec2 a=vec2(.251,.345+.03*f);
        vec2 b=vec2(.705-.046*f,.30+.128*f);
        c=mix(c,ink,blade(q,a,b,.008));
    }
    float nose=max(abs(x)-.094+.72*(y-.27),abs(y-.299)-.077);
    c=mix(c,ink,cut(nose-.033));
    c=mix(c,vec3(.695,.344,.366),cut(nose+.003));
    c=mix(c,vec3(1.,.70,.593),cut(oval(q-vec2(.039,.247),vec2(.049,.016))));
    c=mix(c,ink,cut(oval(q-vec2(.078,.309),vec2(.041,.026))));
    c=mix(c,ink,blade(q,vec2(0.,.36),vec2(0.,.488),.012));
    return c;
}

vec3 owl(vec2 p){
    float side=sign(p.x);
    vec2 q=vec2(abs(p.x),p.y);
    float x=q.x,y=q.y;
    vec2 disk=q-vec2(.393,.006);
    float angle=atan(disk.y,disk.x);
    float r=length(disk*vec2(1.,.916));
    vec3 c=mix(umber,vec3(.681,.313,.117),fall(-.82,.0,y));
    // Overlapping flecks on the breast and crown.
    vec2 tiling=q*vec2(8.,8.);
    tiling.x+=.5*mod(floor(tiling.y),2.);
    vec2 f=fract(tiling)-.5;
    float fleck=abs(f.x)+.47*abs(f.y+.15)-.178;
    c=mix(c,vec3(.984,.659,.275),cut(fleck*.1)*.77);
    if(y>.45){
        float b=.55+.074*cos(x*8.);
        c=mix(c,ivory,cut(b-y)*.85);
        c=mix(c,umber,cut(fleck*.08));
    }
    float rays=.034*cos(24.*angle)+.022*cos(42.*angle);
    float rim=r+rays+.051*max(0.,y);
    c=mix(c,ink,cut(rim-.513));
    c=mix(c,ivory,cut(rim-.461));
    c=mix(c,vec3(.75,.399,.167),cut(r+.024*sin(angle*17.)-.351));
    c=mix(c,ink,cut(r-.325));
    float shut=side<0.?expression.x:expression.y;
    c=mix(c,vec3(.66,.287,.113),cut(r-.287)*smoothstep(.12,.99,shut));
    c=gemEye(c,disk/.286,false,shut,side);
    // Swept brow plumes and crimson cheek crescents.
    float brow=y+.133+x*.48;
    c=mix(c,ink,cut(brow)*cut(x-.891));
    c=mix(c,vec3(.61,.259,.104),cut(brow+.066));
    c=mix(c,umber,cut(brow+.083)*cut(fleck*.13));
    c=mix(c,ivory,blade(q,vec2(.128,-.212),vec2(.825,-.675),.092));
    c=mix(c,ivory,blade(q,vec2(.277,-.315),vec2(.788,-.501),.067));
    c=mix(c,ink,blade(q,vec2(.154,-.352),vec2(.646,-.782),.04));
    c=mix(c,lacquer,blade(q,vec2(.369,.349),vec2(.785,.214),.035));
    c=mix(c,lacquer,blade(q,vec2(.421,.414),vec2(.68,.343),.021));
    // The lower bill pivots down independently from its sharp hooked tip.
    float j=expression.z;
    float lower=max(x-.116+.275*(y-.232),abs(y-.311-.076*j)-.11-.093*j);
    c=mix(c,ink,cut(lower-.023));
    c=mix(c,vec3(.72,.341,.078),cut(lower));
    c=mix(c,ink,cut(oval(q-vec2(0.,.326+.053*j),vec2(.102,.024+.082*j))));
    c=mix(c,vec3(.88,.246,.266),cut(oval(q-vec2(0.,.344+.093*j),vec2(.064,.036*j+.001))));
    float bill=max(x-.134+.461*(y-.136),abs(y-.249)-.153);
    c=mix(c,ink,cut(bill-.026));
    c=mix(c,vec3(.986,.598,.08),cut(bill));
    c=mix(c,vec3(1.,.845,.302),cut(bill)*cut(x-.058+.235*(y-.147)));
    c=mix(c,ink,cut(length(q-vec2(.082,.156))-.016));
    return c;
}

vec3 earTip(vec3 bg, vec2 q, bool cat,float side, float yaw, float pitch){
    // Ears attach behind the temples. The far ear recedes in profile.
    vec2 base=vec2(side*.70*cos(yaw)-.24*sin(yaw),-.616-.21*sin(pitch));
    vec2 u=q-base;
    u.x*=side;
    u/=1.-.18*sin(yaw)*side;
    if(cat){
        float r=length(u*vec2(1.,.891));
        if(r>.327) return bg;
        vec3 ear=mix(ink,vec3(.764,.838,.968),fall(.29,.312,r));
        ear=mix(ear,vec3(.17,.155,.232),fall(.217,.244,r));
        ear=mix(ear,vec3(.773,.41,.456),fall(.134,.165,length(u+vec2(.004,-.026))));
        ear=mix(ear,ivory,blade(u,vec2(-.067,.094),vec2(.112,-.194),.049));
        ear=mix(ear,ivory,blade(u,vec2(-.052,.121),vec2(.199,-.051),.065));
        return ear;
    }
    // Swept layers of stiff feathers, with staggered tips.
    if(length(u)>.72) return bg;
    vec3 ear=bg;
    for(int i=0;i<3;i++){
        float f=float(i);
        vec2 a=vec2(-.135,.13-f*.106);
        vec2 b=vec2(.349+.063*f,-.008-.188*f);
        vec2 v=b-a;
        float t0=sat(dot(u-a,v)/dot(v,v));
        vec2 spine=a+t0*v+vec2(.016,.067)*sin(t0*3.14159);
        float d=length(u-spine)-(.124+.021*f)*(1.-t0*t0);
        ear=mix(ear,ink,cut(d-.009));
        ear=mix(ear,i==2?ivory:vec3(.765,.386,.107),cut(d+.018));
        ear=mix(ear,umber,cut(d+.068));
    }
    return ear;
}

vec3 guardian(vec3 bg,vec2 q,bool cat,float arrival){
    float yaw=poseAngles.x, pitch=poseAngles.y;
    if(max(abs(q.x),abs(q.y))>1.52) return bg;
    vec3 c=earTip(bg,q,cat,-1.,yaw,pitch);
    c=earTip(c,q,cat,1.,yaw,pitch);
    float az=atan(q.y,abs(q.x));
    float r=length(q);
    float tuft=smoothstep(-.53,-.06,az)*fall(.59,1.41,az);
    float fringe=tuft*(.092*fract(az*6.+.27)+.026*sin(az*39.))+.009*sin(48.*az);
    float edge=r-fringe;
    if(edge>1.01) return c;
    // Orthographic intersection with the round cranium. Rotate the
    // surface point back to head space to attach features in three axes.
    vec2 xy=q/max(1.,r+.002);
    vec3 normal=vec3(xy,sqrt(max(.0,1.-dot(xy,xy))));
    vec3 v=normal;
    v.xz=turn(v.xz,yaw);
    v.yz=turn(v.yz,pitch);
    vec2 at=v.xy;
    vec3 fur=cat?snowFur(at):umber;
    vec3 col=cat?leopard(at,fur):owl(at);
    // Lacquer crest, small gold inlay and a split brush stroke.
    vec2 z=vec2(abs(at.x),at.y+.479);
    float diamond=z.x+.63*abs(z.y);
    col=mix(col,ink,cut(diamond-.146));
    col=mix(col,vec3(1.,.721,.236),cut(diamond-.124));
    col=mix(col,lacquer,cut(diamond-.096));
    col=mix(col,ivory,cut(diamond-.040));
    col=mix(col,lacquer,blade(z,vec2(.134,-.051),vec2(.268,-.292),.024));
    col=mix(fur,col,smoothstep(-.05,.08,v.z));
    float key=dot(normal,vec3(-.365,-.69,.625));
    col*=mix(vec3(.636,.659,.833),vec3(.993,.974,1.),smoothstep(.013,.055,key));
    col+=vec3(.056,.043,.018)*smoothstep(.76,.79,key);
    float sideLight=smoothstep(.29,.89,dot(normal.xy,vec2(.84,-.54)));
    col+=mix(vec3(.074,.162,.32),vec3(.65,.38,.09),sideLight)*smoothstep(.83,.981,edge);
    float gleam=exp(-abs(arrival-1.12)*7.65);
    col+=vec3(.59,.37,.09)*gleam*ring(diamond,.118,.05);
    col=mix(col,ink,smoothstep(.954,.992,edge));
    return mix(c,col,fall(.999,1.01,edge));
}
