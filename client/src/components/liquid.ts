import {shaderMaterial} from '@react-three/drei/core/shaderMaterial'

// Position-dependent displacement keeps the silhouette continuous at the sphere seam.
export const Liquid = shaderMaterial({time:0, night:0, energy:0},
`
uniform float time, energy;
varying vec3 p, eye;
void main() {
  p = normalize(position);
  float t = time * .55;
  float wave = sin(3.*p.x+t)*sin(3.8*p.y-t)*cos(3.4*p.z+t)
             + .38*sin(5.*p.z+4.*p.x+2.*t)*cos(4.*p.y-t);
  vec3 surface = p * (1. + wave*(.035 + .035*energy));
  vec4 v = modelViewMatrix * vec4(surface,1.);
  eye = -v.xyz;
  gl_Position = projectionMatrix * v;
}
`,
`
uniform float time, night, energy;
varying vec3 p, eye;
float band(float x,float w){return exp(-abs(x)/w);}
void main(){
  vec3 n=normalize(cross(dFdx(-eye),dFdy(-eye)));
  vec3 v=normalize(eye);
  float f=clamp(dot(n,v),0.,1.);
  vec3 r=reflect(-v,n);
  vec3 q=normalize(p);
  float t=time*.37;
  // Nested domain warps form caustic ribbons at several depths.
  vec3 u=q*2.;
  for(int i=1;i<=4;i++){
    float k=float(i);
    u += (.62/k)*sin(k*u.yzx+t+vec3(1.3,2.1,0.)) +
         (.41/k)*cos(k*u.zxy-t*.84);
  }
  float a = sin(u.x*2.1+u.y*1.6+t)+cos(u.y*2.15-u.z*1.7-t);
  float b = sin(2.6*u.y-1.4*u.x+u.z+t);
  float l = .5+.5*sin(2.7*u.z+u.x+1.5*q.y-t);
  float veins = band(a,.085)+.6*band(a-.23,.022)+.62*band(b+.27,.05);
  float rim = pow(1.-f,2.3);
  float top = smoothstep(.18,.93,r.y);
  float shine = pow(max(0.,dot(r,normalize(vec3(-.52,.82,.14)))),15.);
  float glint = band(r.y-.63,.065)*smoothstep(.15,.8,-r.x);
  vec3 pink=mix(vec3(.37,.055,.98),vec3(1.,.12,.67),l);
  pink=mix(pink,vec3(1.,.68,.92),.5+.42*b);
  pink+=vec3(.26,.38,.41)*veins+vec3(.19,.08,.08)*a;
  pink=mix(pink,vec3(.64,.86,1.),.53*top);
  pink+=vec3(.27,.36,.5)*pow(abs(r.y),5.)+vec3(.08,.14,.2)*cos(4.*a);
  // Sample nested luminous sheets inside the glass. Cool filaments and
  // warm currents use different spatial frequencies and drift rates.
  vec3 blue=vec3(.025,.91,1.);
  vec3 amber=vec3(1.,.42,.065);
  vec3 dark=vec3(.006,.029,.070)+vec3(0.,.115,.19)*l;
  float radial=length(q.xy);
  float polar=atan(q.y,q.x);
  vec3 w=q*2.5;
  for(int i=0;i<5;i++){
    float k=float(i)+1.;
    w+=sin(w.yzx*k*.91+t*.54+vec3(.4,1.5,-.5))*.55/k;
    w+=cos(w.zxy*k*1.08-t*.38+vec3(0.,.7,1.8))*.34/k;
  }
  float stream=w.y+.38*w.x-.25*w.z;
  float hot=sin(1.2*w.x-.8*w.z+t*.36)*.46+w.y-.25*w.x;
  float glow=band(sin(stream*2.3-t*.4),.38);
  float strands=band(sin(stream*21.+2.*w.z),.11)+band(sin(stream*35.-2.*w.z),.09);
  float gold=band(sin(hot*1.4+t*.21+.2),.20)*smoothstep(-.76,.38,-q.y+q.x*.44);
  dark+=blue*(glow*(.48+.76*strands)+.5*veins+.09*strands)*(.45+.62*l);
  dark+=vec3(0.,.14,.36)*(.5+.5*sin(6.*w.x+w.z));
  dark=mix(dark,dark*vec3(.21,.25,.33),min(1.,gold*1.7));
  dark+=amber*gold*(1.5+1.1*band(sin(hot*24.+w.z),.25));
  dark+=vec3(1.,.85,.48)*pow(gold,4.);
  float grid=band(sin(34.*q.y),.048)+band(sin(27.*atan(q.x,q.z)),.046);
  float dust=pow(max(0.,sin(w.x*90.)*cos(w.y*108.)),14.);
  dark+=blue*(grid*.19+top*.08+rim*.8+dust*.72);
  dark+=blue*band(radial-.94,.022)*(.46+.26*sin(7.*polar+t));
  dark+=amber*band(radial-.97,.021)*smoothstep(-.28,.97,q.x);
  dark+=blue*band(q.y+.36*q.x+.14*sin(w.x+t),.014)*.27;
  dark*=.94+.06*sin(gl_FragCoord.y*1.95);
  vec3 col=mix(pink,dark,night);
  col+=vec3(.9,.98,1.)*(shine*.95+glint*.7+rim*.56+band(f-.22,.045)*.32);
  col+=energy*.08;
  gl_FragColor=vec4(col,1.);
}
`)
