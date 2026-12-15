// Best response to Guard. All win bounds use integers rounded outwards.
// w reflects status of wildcard *after* the last announced bid.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <fstream>
#include <memory>
#include <vector>
using namespace std;
using N=uint64_t;
using Big=__uint128_t;
constexpr int H=252,F=61,S=40;
constexpr N Q=N(1)<<S,D=TABLE_D,UNIT=N(1)<<48;
struct Row{int j; N mass;};
struct Deal{int a; N m;};
struct Val{N lo=0,hi=0; int action=0;};
struct Next{int size=0; Row rows[H];};
struct Table{vector<Deal> dist[2][F][H]; int credit[2][F][H],ways[H];};
static Table db;
struct Option{N upper; int bid;};
struct Solver{
 bool hit[2][F][H];
 N top[2][F][H], forced[2][F][H], floorOpt[2][F][H];
 Next live[26][F];
 int depth; N tolerance;
 N nodes=0,branches=0;
 // Perfect-information upper bound. forced is the feasible 'raise then call' policy.
 // floorOpt is used only when the posterior has a single possible hand.
 void setup(int i){
    for(int w=0;w<2;++w)for(int a=13;a<F;++a)for(int j=0;j<H;++j)
       hit[w][a][j]=db.credit[w][a][i]+db.credit[w][a][j]>=(a+5)/6;
    for(int j=0;j<H;++j){
       N lo[2][F]={},hi[2][F]={};
       for(int a=60;a>=13;--a){
          for(int w=0;w<=1;++w){
             int x=w&&(a%6!=1);
             Big low=0,high=0,plain=0;
             for(auto d:db.dist[x][a][j]){
                int z=x&&(d.a%6!=1);
                N call=(d.a?!hit[z][d.a][j]:hit[x][a][j])*Q;
                plain+=Big(call)*d.m;
                low+=Big(d.m)*(d.a?lo[z][d.a]:call);
                high+=Big(d.m)*(d.a?hi[z][d.a]:call);
             }
             forced[w][a][j]=plain/D;
             floorOpt[w][a][j]=low/D;
             top[w][a][j]=(high+D-1)/D;
          }
          for(int w=0;w<=1;++w){
             hi[w][a]=lo[w][a]=(!hit[w][a][j])*Q;
             for(int b=a+1;b<F;++b){
                lo[w][a]=max(lo[w][a],floorOpt[w][b][j]);
                hi[w][a]=max(hi[w][a],top[w][b][j]);
             }
          }
       }
    }
 }
 // Hero observes last bid and its own hand. One action for the entire belief.
 Val hero(int w,int last,const Next &p,int lev){
    nodes++;
    int begin=last?last+1:13;
    Val best;
    N total=0;
    for(int k=0;k<p.size;k++){
       auto r=p.rows[k];total+=r.mass;
       if(last && !hit[w][last][r.j])best.lo+=r.mass;
    }
    if(best.lo==total)return {total,total,0};
    Option opts[F];int n=0;
    bool stop=lev>=depth||p.size==1;
    for(int a=begin;a<=60;++a){
       Big upper=0,lower=0;
       const auto *l=(p.size==1&&lev<depth)?floorOpt[w][a]:forced[w][a];
       for(int k=0;k<p.size;++k){
          auto r=p.rows[k];
          upper+=Big(r.mass)*top[w][a][r.j];
          lower+=Big(r.mass)*l[r.j];
       }
       N x=(upper+Q-1)>>S,y=lower>>S;
       if(y>best.lo)best.lo=y,best.action=a;
       assert(x>=y);
       if(x>best.lo)opts[n++]={x,a};
    }
    if(stop){
       for(int k=0;k<n;++k)best.hi=max(best.hi,opts[k].upper);
    }else{
       sort(opts,opts+n,[](Option a,Option b){return a.upper==b.upper?a.bid<b.bid:a.upper>b.upper;});
       for(int k=0;k<n && opts[k].upper>best.lo;++k){
          if(opts[k].upper-best.lo<=tolerance){best.hi=max(best.hi,opts[k].upper);break;}
          int a=opts[k].bid;
          Val v=other(w&&(a%6!=1),a,p,lev+1);
          if(v.lo>best.lo)best.lo=v.lo,best.action=a;
          best.hi=max(best.hi,min(opts[k].upper,v.hi));
       }
    }
    best.hi=max(best.hi,best.lo);
    assert(best.hi<=total);
    return best;
 }
 Val other(int w,int last,const Next &p,int lev){
    branches++;
    auto &children=live[lev]; int list[F],len=0;
    N losePrecision=0,win=0;
    for(int k=0;k<p.size;++k){
       auto r=p.rows[k];N left=r.mass;
       for(auto d:db.dist[w][last][r.j]){
          N val=d.m==D?r.mass:N((Big(r.mass)*d.m)/D);
          if(!val)continue;
          left-=val;
          if(!d.a){
             assert(last!=0);if(hit[w][last][r.j])win+=val;
          }else{
             Next &target=children[d.a];
             if(!target.size)list[len++]=d.a;
             target.rows[target.size++]={r.j,val};
          }
       }
       losePrecision+=left;
    }
    Val out{win,win+losePrecision};
    for(int k=0;k<len;++k){
       int b=list[k];Next &next=children[b];
       auto v=hero(w&&(b%6!=1),b,next,lev);
       out.lo+=v.lo;out.hi+=v.hi;
       next.size=0;
    }
    return out;
 }
};
int main(int argc,char**argv){
 assert(argc==6);
 ifstream data(argv[1],ios::binary);
 auto read=[&](){N x;data.read((char*)&x,8);assert(data);return x;};
 Next p;
 for(int j=0;j<H;++j){
   int c[7]={};for(int f=1;f<=6;++f)c[f]=read();
   db.ways[j]=read();p.rows[p.size++]={j,UNIT*db.ways[j]};
   for(int w=0;w<2;++w)for(int a=13;a<F;++a){
     int f=(a-1)%6+1;
     db.credit[w][a][j]=c[f]+((w&&f!=1)?c[1]:0);
   }
 }
 for(int w=0;w<=1;++w)for(int a=0;a<=60;++a)for(int j=0;j<H;++j){
    N count=0;
    for(int b=0;b<=60;++b){
       N m=read();if(!m)continue;
       db.dist[w][a][j].push_back({b,m});count+=m;
    }
    assert(count==((a==0?w==1:a>=13&&(!w||a%6!=1))?D:0));
 }
 auto sol=make_unique<Solver>();
 sol->depth=atoi(argv[2]);sol->tolerance=stoull(argv[5]);
 assert(0<=sol->depth && sol->depth<=24 && atoi(argv[3])>=0 && atoi(argv[4])<=H);
 for(int i=atoi(argv[3]);i<atoi(argv[4]);++i){
    sol->setup(i);sol->nodes=sol->branches=0;
    Val a=sol->hero(1,0,p,0), b=sol->other(1,0,p,0);
    cout<<i<<" "<<db.ways[i]<<" "<<a.lo<<" "<<a.hi<<" "<<b.lo<<" "<<b.hi<<" "<<a.action<<" "<<sol->nodes<<" "<<sol->branches<<endl;
 }
}
