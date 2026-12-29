// two-layer maze router, 0.1 mm grid, per-net clearances, rip-up and reroute
#include <bits/stdc++.h>
using namespace std; typedef vector<pair<double,double>> Poly;
const double G=0.1; int NX,NY; int N;
struct Ob{int net,mask;double x1,y1,x2,y2,r;int hole;}; // segment/rect: rect if r<0 (axis aligned), else capsule radius r
struct Zn{int net,l;Poly p;};
vector<string> nn; vector<vector<double>> C; vector<Ob> fixedO; vector<Zn> zn; vector<Poly> reg; vector<int> regOf;
struct Pin{double x1,y1,x2,y2;int mask;}; struct Net{int id;double w,via,drill;int plane;vector<Pin> pins;double pr;}; vector<Net> nets;
struct Seg{int l;double x1,y1,x2,y2;}; struct Rt{vector<Seg> s;vector<pair<double,double>> v;bool ok=false;}; vector<Rt> rt;
double dseg(double px,double py,double x1,double y1,double x2,double y2){double dx=x2-x1,dy=y2-y1,L=dx*dx+dy*dy,t=L>0?((px-x1)*dx+(py-y1)*dy)/L:0;t=max(0.,min(1.,t));return hypot(px-x1-t*dx,py-y1-t*dy);}
double drect(double px,double py,const Ob&o){double dx=max({o.x1-px,0.,px-o.x2}),dy=max({o.y1-py,0.,py-o.y2});return hypot(dx,dy);}
bool inP(const Poly&p,double x,double y){bool c=false;for(size_t i=0,j=p.size()-1;i<p.size();j=i++)if((p[i].second>y)!=(p[j].second>y)&&x<(p[j].first-p[i].first)*(y-p[i].second)/(p[j].second-p[i].second)+p[i].first)c=!c;return c;}
double dP(const Poly&p,double x,double y){double d=1e9;for(size_t i=0,j=p.size()-1;i<p.size();j=i++)d=min(d,dseg(x,y,p[j].first,p[j].second,p[i].first,p[i].second));return d;}
inline int id(int l,int x,int y){return (l*NY+y)*NX+x;}
vector<float> hist;
template<class F> void mark(const Ob&o,double R,F f){double ex=o.r<0?0:o.r;double x1=min(o.x1,o.x2)-R-ex,x2=max(o.x1,o.x2)+R+ex,y1=min(o.y1,o.y2)-R-ex,y2=max(o.y1,o.y2)+R+ex;
 for(int y=max(0,(int)ceil(y1/G));y<=min(NY-1,(int)floor(y2/G));y++)for(int x=max(0,(int)ceil(x1/G));x<=min(NX-1,(int)floor(x2/G));x++){double d=o.r<0?drect(x*G,y*G,o):dseg(x*G,y*G,o.x1,o.y1,o.x2,o.y2)-o.r;if(d<R-1e-6)f(x,y);}}
int main(int c,char**v){ifstream f(v[1]);double W,H;f>>W>>H;NX=W/G+1;NY=H/G+1;N=NX*NY;int k;f>>k;nn.resize(k);for(auto&s:nn)f>>s;C.assign(k,vector<double>(k));for(auto&r:C)for(auto&x:r)f>>x;
 regOf.resize(k);for(auto&x:regOf)f>>x;int nr;f>>nr;reg.resize(nr);for(auto&p:reg){int m;f>>m;p.resize(m);for(auto&q:p)f>>q.first>>q.second;}
 f>>k;fixedO.resize(k);for(auto&o:fixedO)f>>o.net>>o.mask>>o.x1>>o.y1>>o.x2>>o.y2>>o.r>>o.hole;
 f>>k;zn.resize(k);for(auto&z:zn){int m;f>>z.net>>z.l>>m;z.p.resize(m);for(auto&q:z.p)f>>q.first>>q.second;}
 f>>k;nets.resize(k);for(auto&n:nets){int m;f>>n.id>>n.w>>n.via>>n.drill>>n.plane>>m;n.pins.resize(m);for(auto&p:n.pins)f>>p.x1>>p.y1>>p.x2>>p.y2>>p.mask;double a=1e9,b=-1e9,c2=1e9,d=-1e9;for(auto&p:n.pins){a=min(a,p.x1);b=max(b,p.x2);c2=min(c2,p.y1);d=max(d,p.y2);}n.pr=(b-a)+(d-c2)-(n.plane>=0?500:0);}
 rt.resize(k);hist.assign(2*N,0);deque<int> q;vector<int> od(k);iota(od.begin(),od.end(),0);sort(od.begin(),od.end(),[&](int a,int b){return nets[a].pr<nets[b].pr;});for(int i:od)q.push_back(i);
 vector<uint8_t> hard(2*N),vh(N),ins(2*N);vector<int> soft(2*N),vs(N);vector<float> g(2*N);vector<int> par(2*N);int it=0;map<int,int> tries;
 while(!q.empty()&&it<6000){it++;int ni=q.front();q.pop_front();Net&n=nets[ni];rt[ni]=Rt();tries[ni]++;
  fill(hard.begin(),hard.end(),0);fill(vh.begin(),vh.end(),0);fill(soft.begin(),soft.end(),-1);fill(vs.begin(),vs.end(),-1);
  const Poly&rg=reg[regOf[n.id]];double hw=n.w/2,vr=n.via/2;
  static map<pair<int,int>,vector<uint8_t>> rc;auto key=make_pair(regOf[n.id],(int)(max(hw,vr)*100));auto&rm=rc[key];if(rm.empty()){rm.assign(N,1);for(int y=0;y<NY;y++)for(int x=0;x<NX;x++)if(inP(rg,x*G,y*G)&&dP(rg,x*G,y*G)>=hw)rm[y*NX+x]=0;}
  for(int l=0;l<2;l++)for(int i=0;i<N;i++)hard[l*N+i]=rm[i];
  auto put=[&](const Ob&o,int own){double cl=C[n.id][o.net];bool same=o.net==n.id;
    if(!same)for(int l=0;l<2;l++)if(o.mask>>l&1)mark(o,cl+hw,[&](int x,int y){int a=id(l,x,y);if(own<0)hard[a]=1;else soft[a]=own;});
    double rv=same?(o.hole?0.3+vr-0:0.0):cl+vr; if(same&&o.hole)rv=o.r<0?0.05+vr:0.25+n.drill/2; if(same&&!o.hole&&o.r<0&&n.plane<0)rv=vr*0.6; if(same&&!o.hole&&o.r<0&&n.plane>=0)rv=vr+0.05;
    if(rv>0)mark(o,rv,[&](int x,int y){int a=y*NX+x;if(own<0)vh[a]=1;else vs[a]=own;});};
  for(auto&o:fixedO)put(o,-1);
  for(auto&z:zn)if(z.net!=n.id){double cl=C[n.id][z.net];double a=1e9,b=-1e9,c2=1e9,d=-1e9;for(auto&p:z.p){a=min(a,p.first);b=max(b,p.first);c2=min(c2,p.second);d=max(d,p.second);}double R=cl+max(hw,vr);
    for(int y=max(0,(int)((c2-R)/G));y<=min(NY-1,(int)((d+R)/G));y++)for(int x=max(0,(int)((a-R)/G));x<=min(NX-1,(int)((b+R)/G));x++){double X=x*G,Y=y*G;double D=inP(z.p,X,Y)?0:dP(z.p,X,Y);if(D<cl+hw)hard[id(z.l,x,y)]=1;if(D<cl+vr)vh[y*NX+x]=1;}}
  for(size_t j=0;j<nets.size();j++)if((int)j!=ni&&rt[j].ok){for(auto&s:rt[j].s)put({nets[j].id,1<<s.l,s.x1,s.y1,s.x2,s.y2,nets[j].w/2,0},j);for(auto&p:rt[j].v)put({nets[j].id,3,p.first,p.second,p.first,p.second,nets[j].via/2,nets[j].id==n.id},j);}
  // pins
  int P=n.pins.size();vector<int> comp(P,0);fill(ins.begin(),ins.end(),0);
  auto cells=[&](const Pin&p,auto fn){for(int l=0;l<2;l++)if(p.mask>>l&1){int X1=ceil((p.x1+min(hw*0.6,(p.x2-p.x1)*0.35))/G),X2=floor((p.x2-min(hw*0.6,(p.x2-p.x1)*0.35))/G),Y1=ceil((p.y1+min(hw*0.6,(p.y2-p.y1)*0.35))/G),Y2=floor((p.y2-min(hw*0.6,(p.y2-p.y1)*0.35))/G);for(int y=Y1;y<=Y2;y++)for(int x=X1;x<=X2;x++)if(x>=0&&y>=0&&x<NX&&y<NY)fn(l,x,y);}};
  vector<int> tree;auto addc=[&](int a){if(!ins[a]){ins[a]=1;tree.push_back(a);}};cells(n.pins[0],[&](int l,int x,int y){addc(id(l,x,y));});comp[0]=1;bool ok=true;set<int> rip;
  double pen=3+0.8*min(tries[ni],60);
  int need=n.plane>=0?1:P-1;
  while(need-->0){vector<uint8_t> &T=*new vector<uint8_t>(2*N,0);
    if(n.plane>=0){const Zn*z=nullptr;for(auto&q2:zn)(void)q2;const Poly&pl=reg[regOf[n.id]];int L=n.plane;for(int y=0;y<NY;y++)for(int x=0;x<NX;x++)if(!hard[id(L,x,y)]&&soft[id(L,x,y)]<0&&!ins[id(L,x,y)]&&inP(pl,x*G,y*G))T[id(L,x,y)]=1;(void)z;}
    else for(int i=1;i<P;i++)if(!comp[i])cells(n.pins[i],[&](int l,int x,int y){T[id(l,x,y)]=1;});
    fill(g.begin(),g.end(),1e18f);priority_queue<pair<float,int>,vector<pair<float,int>>,greater<>> pq;for(int a:tree){g[a]=0;par[a]=-1;pq.push({0,a});}
    int end=-1;while(!pq.empty()){auto [d,a]=pq.top();pq.pop();if(d>g[a])continue;if(T[a]){end=a;break;}int l=a/N,y=(a%N)/NX,x=a%NX;
      for(int dy=-1;dy<=1;dy++)for(int dx=-1;dx<=1;dx++)if(dx||dy){int X=x+dx,Y=y+dy;if(X<0||Y<0||X>=NX||Y>=NY)continue;int b=id(l,X,Y);if(hard[b]&&!T[b])continue;if(hard[b]){/*inside own pad*/}
        float cst=(dx&&dy?1.4142f:1.f);if(l==1)cst*=1.35f;cst*=1+hist[b];if(soft[b]>=0)cst+=pen;
        if(par[a]>=0){int pa=par[a];if(pa/N==l){int px=pa%NX,py=(pa%N)/NX;if(x-px!=dx||y-py!=dy)cst+=0.35f;}}
        if(g[a]+cst<g[b]){g[b]=g[a]+cst;par[b]=a;pq.push({g[b],b});}}
      int o=id(1-l,x,y);if(!vh[y*NX+x]&&(!hard[o])){float cst=n.plane>=0?12:28;if(vs[y*NX+x]>=0)cst+=pen*6;if(g[a]+cst<g[o]){g[o]=g[a]+cst;par[o]=a;pq.push({g[o],o});}}}
    delete &T;
    if(end<0){ok=false;break;}
    vector<int> path;for(int a=end;a>=0;a=par[a])path.push_back(a);
    for(size_t i=0;i+1<path.size();i++){int a=path[i],b=path[i+1];if(a/N!=b/N)rt[ni].v.push_back({(a%NX)*G,((a%N)/NX)*G});}
    // compress
    size_t i=0;while(i+1<path.size()){if(path[i]/N!=path[i+1]/N){i++;continue;}size_t j=i+1;int dx=path[j]%NX-path[i]%NX,dy=(path[j]%N)/NX-(path[i]%N)/NX;while(j+1<path.size()&&path[j+1]/N==path[j]/N&&path[j+1]%NX-path[j]%NX==dx&&(path[j+1]%N)/NX-(path[j]%N)/NX==dy)j++;
      rt[ni].s.push_back({path[i]/N,(path[i]%NX)*G,((path[i]%N)/NX)*G,(path[j]%NX)*G,((path[j]%N)/NX)*G});i=j;}
    for(int a:path){if(soft[a]>=0){rip.insert(soft[a]);}addc(a);}for(auto&p:rt[ni].v){int xy=lround(p.second/G)*NX+lround(p.first/G);if(vs[xy]>=0)rip.insert(vs[xy]);}
    if(n.plane<0)for(int i2=1;i2<P;i2++)if(!comp[i2]){bool h=false;cells(n.pins[i2],[&](int l,int x,int y){if(id(l,x,y)==end)h=true;});if(h){comp[i2]=1;cells(n.pins[i2],[&](int l,int x,int y){addc(id(l,x,y));});}}
  }
  if(!ok){rt[ni].ok=false;cerr<<"NO PATH "<<nn[n.id]<<" pins "<<P<<" at "<<n.pins[0].x1<<","<<n.pins[0].y1<<"\n";if(tries[ni]<4)q.push_back(ni);continue;}
  rt[ni].ok=true;
  {auto ss=[&](double ax,double ay,double bx,double by,double cx,double cy,double dx,double dy){double d=min({dseg(ax,ay,cx,cy,dx,dy),dseg(bx,by,cx,cy,dx,dy),dseg(cx,cy,ax,ay,bx,by),dseg(dx,dy,ax,ay,bx,by)});
     auto cr=[](double ox,double oy,double px,double py,double qx,double qy){return (px-ox)*(qy-oy)-(py-oy)*(qx-ox);};double a=cr(ax,ay,bx,by,cx,cy),b=cr(ax,ay,bx,by,dx,dy),e=cr(cx,cy,dx,dy,ax,ay),f2=cr(cx,cy,dx,dy,bx,by);if(a*b<0&&e*f2<0)return 0.;return d;};
   for(size_t j=0;j<nets.size();j++)if((int)j!=ni&&rt[j].ok){double cl=C[n.id][nets[j].id];bool same=nets[j].id==n.id;double hj=nets[j].w/2,vj=nets[j].via/2;bool bad=false;const double e=1e-3;
     if(!same){for(auto&a:rt[ni].s){for(auto&b2:rt[j].s)if(a.l==b2.l&&ss(a.x1,a.y1,a.x2,a.y2,b2.x1,b2.y1,b2.x2,b2.y2)<cl+hw+hj-e)bad=true;for(auto&p:rt[j].v)if(dseg(p.first,p.second,a.x1,a.y1,a.x2,a.y2)<cl+hw+vj-e)bad=true;}
       for(auto&p:rt[ni].v){for(auto&b2:rt[j].s)if(dseg(p.first,p.second,b2.x1,b2.y1,b2.x2,b2.y2)<cl+vr+hj-e)bad=true;for(auto&p2:rt[j].v)if(hypot(p.first-p2.first,p.second-p2.second)<cl+vr+vj-e)bad=true;}}
     else for(auto&p:rt[ni].v)for(auto&p2:rt[j].v)if(hypot(p.first-p2.first,p.second-p2.second)<0.25+n.drill-e)bad=true;
     if(bad)rip.insert(j);}}
  for(int j:rip)if(rt[j].ok){for(auto&s:rt[j].s){int m=max(1.0,max(fabs(s.x2-s.x1),fabs(s.y2-s.y1))/G);for(int t=0;t<=m;t++){int x=lround((s.x1+(s.x2-s.x1)*t/m)/G),y=lround((s.y1+(s.y2-s.y1)*t/m)/G);if(soft[id(s.l,x,y)]>=-9)hist[id(s.l,x,y)]+=0.04f;}}rt[j].ok=false;q.push_back(j);}
 }
 int bad=0;for(size_t i=0;i<nets.size();i++)if(!rt[i].ok){bad++;cerr<<"UNROUTED "<<nn[nets[i].id]<<"\n";}
 cerr<<"iterations "<<it<<" unrouted "<<bad<<"\n";
 for(size_t i=0;i<nets.size();i++)if(rt[i].ok){for(auto&s:rt[i].s)printf("T %s %d %.3f %.2f %.2f %.2f %.2f\n",nn[nets[i].id].c_str(),s.l,nets[i].w,s.x1,s.y1,s.x2,s.y2);for(auto&p:rt[i].v)printf("V %s %.2f %.2f %.2f %.2f\n",nn[nets[i].id].c_str(),p.first,p.second,nets[i].via,nets[i].drill);}
}
