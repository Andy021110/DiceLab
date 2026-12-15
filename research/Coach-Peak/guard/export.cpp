// Extract a playable policy while preserving the original search and its proved upper bound.
#define TABLE_D 4294967296ULL
#include "solver.hpp"   // Generated verbatim from Ceiling/guard/bound.cpp before its main().
#include <map>

// A node holds one selected move and the list of possible opposing bids.
// The second player's root has pseudo-move -1. A challenge (0) terminates a path.
struct Tree {
    using Def=vector<int>;
    map<Def,int> index;
    vector<Def> nodes;
    N visits=0;
    int intern(const Def &def) {
        auto result=index.emplace(def, int(nodes.size()));
        if(result.second) nodes.push_back(def);
        return result.first->second;
    }
    // Retain only decision points encountered under our own extracted strategy.
    int play(Solver &s, int w, int last, const Next &p, int lev, bool second=false) {
        ++visits;
        const int a=second?0:s.hero(w,last,p,lev).action;
        if(!a&&!second) return intern({0});
        const int x=w&&(a%6!=1);
        // Keep each branch separate from the solver's own scratch space.
        map<int,Next> children;
        for(int k=0;k<p.size;++k) {
            const auto r=p.rows[k];
            for(auto d:db.dist[x][a][r.j]) if(d.a) {
                N mass=Big(r.mass)*d.m/D;
                if(mass) {
                    auto &child=children[d.a];
                    child.rows[child.size++]={r.j,mass};
                }
            }
        }
        Def def{second?-1:a};
        for(auto &entry:children) {
            const int b=entry.first;
            def.push_back(b);
            def.push_back(play(s,x&&(b%6!=1),b,entry.second,lev+!second));
        }
        return intern(def);
    }
};
int main(int argc,char**argv){
 assert(argc==5);
 ifstream data(argv[1],ios::binary);
 auto read=[&](){N x;data.read((char*)&x,8);assert(data);return x;};
 Next p;
 for(int j=0;j<H;++j){
   int c[7]={};for(int f=1;f<=6;++f)c[f]=read();
   db.ways[j]=read();p.rows[p.size++]={j,UNIT*db.ways[j]};
   for(int w=0;w<=1;++w)for(int a=13;a<F;++a){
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
 sol->depth=24;sol->tolerance=stoull(argv[4]);
 Tree tree;
 for(int i=atoi(argv[2]);i<atoi(argv[3]);++i){
    sol->setup(i);
    int first=tree.play(*sol,1,0,p,0), second=tree.play(*sol,1,0,p,0,true);
    cout<<"r "<<i<<' '<<first<<' '<<second<<' '<<tree.visits<<endl;
 }
 for(auto &def:tree.nodes) {
    cout<<"d";
    for(auto a:def)cout<<' '<<a;
    cout<<'\n';
 }
}
