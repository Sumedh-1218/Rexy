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
  vec3 surface = p * (1. + wave*(.047 + .035*energy));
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
  vec3 blue=vec3(.04,.84,1.);
  vec3 dark=vec3(.014,.035,.10)+vec3(.02,.23,.42)*l*(.6+.4*a);
  dark+=blue*(veins*.58+pow(l,4.)*.42)*(.5+.5*f);
  dark+=vec3(1.,.36,.065)*band(a+.63,.09)*smoothstep(-.65,.4,q.x);
  float grid=band(sin(24.*q.y),.048)+band(sin(18.*atan(q.x,q.z)),.046);
  dark+=blue*(grid*.16+top*.08+rim*.95);
  dark*=.28+.72*smoothstep(0.,.53,length(q.xy));
  dark+=blue*band(length(q.xy)-.14,.034)*.48;
  vec3 col=mix(pink,dark,night);
  col+=vec3(.9,.98,1.)*(shine*.95+glint*.7+rim*.56+band(f-.22,.045)*.32);
  col+=energy*.08;
  gl_FragColor=vec4(col,1.);
}
`)
