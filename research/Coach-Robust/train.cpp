// Bid-DAG training. Private hands are enumerated, never observed by the acting player.
// Reach is merged and regularized, not a perfect-recall counterfactual CFR certificate.
#include <algorithm>
#include <cmath>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
using namespace std;

constexpr int H=252, A=61, N=2*A;
using Row=float[H];
using Matrix=Row[H];
using Moves=float[A];
using Actors=Moves[H];
static Matrix reach[N], value[N], callwin[N];
static Actors regrets[N], avg[N], base[N], sigma[N];
static float prior[H];
static int dice[H][6],nextnode[N][A],limit=60;
static vector<int> states, options[N];
int face(int a){return (a-1)%6;}
int qty(int a){return (a+5)/6;}
int credit(int i,int a,bool wild){return dice[i][face(a)]+((wild&&face(a))?dice[i][0]:0);}
float odds(int i,int a,bool w){
  int missing=qty(a)-credit(i,a,w); if(missing<=0)return 1;
  float p=w&&face(a)?1.f/3:1.f/6;
  static const int coeff[]={1,5,10,10,5,1};
  float res=0;for(int k=missing;k<=5;k++)res+=coeff[k]*pow(p,k)*pow(1-p,5-k);return res;
}
void init(){
 int ix=0;
 for(int a=0;a<6;a++)for(int b=a;b<6;b++)for(int c=b;c<6;c++)for(int d=c;d<6;d++)for(int e=d;e<6;e++){
   for(int x:{a,b,c,d,e})dice[ix][x]++;
   int fact[]={1,1,2,6,24,120},mass=120;
   for(int x:dice[ix])mass/=fact[x];
   prior[ix++]=mass/7776.f;
 }
 states.push_back(61);
 for(int a=13;a<=limit;a++){states.push_back(a);if(face(a))states.push_back(a+A);}
 for(int n:states){
   int l=n%A;bool w=n>=A;
   if(l)options[n].push_back(0);
   for(int a=max(13,l+1);a<=limit;a++){
      options[n].push_back(a); nextnode[n][a]=a+((w&&face(a))?A:0);
   }
   for(int i=0;i<H;i++){
     if(l)for(int j=0;j<H;j++)callwin[n][i][j]=(credit(i,l,w)+credit(j,l,w)<qty(l));
     int best=0;float peak=-1;
     for(int a:options[n])if(a){
       float p=odds(i,a,w);
       if(p>peak){peak=p;best=a;}
     }
     for(float t:{.15f,.5f,.69f}){
       int b=(l&&odds(i,l,w)<t)?0:best;
       base[n][i][b]+=1.f/3;
     }
     for(int a:options[n])regrets[n][i][a]=base[n][i][a]*.2f;
   }
 }
}
void transpose(Matrix& a){
 for(int i=0;i<H;i++)for(int j=0;j<i;j++)swap(a[i][j],a[j][i]);
}
float iteration(int step,float beta,float alpha,float recall){
 for(int n:states)memset(reach[n],0,sizeof(Matrix));
 for(int i=0;i<H;i++)for(int j=0;j<H;j++)reach[61][i][j]=prior[i]*prior[j];
 for(int n:states){
   transpose(reach[n]);
   for(int i=0;i<H;i++){
     Moves &r=regrets[n][i];
     float sum=0;for(int a:options[n])sum+=r[a];
     for(int a:options[n]){
       float s=sum>0?r[a]/sum:base[n][i][a];
       sigma[n][i][a]=s;
       float p=(1-beta)*s+beta*base[n][i][a];
       if(a==0||p<=0)continue;
       auto dest=reach[nextnode[n][a]][i];
       auto source=reach[n][i];
       for(int j=0;j<H;j++)dest[j]+=source[j]*p;
     }
   }
 }
 double regret=0;
 float gamma=pow(step/float(step+1),recall);
 for(auto it=states.rbegin();it!=states.rend();it++){
   int n=*it;
   for(int i=0;i<H;i++){
     float total=0,reg=alpha*prior[i];Row post;
     for(int j=0;j<H;j++){post[j]=reach[n][i][j]+reg*prior[j];total+=post[j];}
     Row &v=value[n][i];
     memset(v,0,sizeof(Row));
     Moves q;float maxq=0,mean=0;
     for(int a:options[n]){
       float s=sigma[n][i][a],mix=(1-beta)*s+beta*base[n][i][a],mass=0;
       if(a==0){
         auto pay=callwin[n][i];
         for(int j=0;j<H;j++){mass+=post[j]*pay[j];v[j]+=mix*pay[j];}
       }else{
         auto pay=value[nextnode[n][a]][i];
         if(mix>0)for(int j=0;j<H;j++){mass+=post[j]*pay[j];v[j]+=mix*(1-pay[j]);}
         else for(int j=0;j<H;j++)mass+=post[j]*pay[j];
         mass=total-mass;
       }
       q[a]=mass/total;
       maxq=max(maxq,q[a]);mean+=s*q[a];
       avg[n][i][a]=avg[n][i][a]*gamma+s*total;
     }
     regret+=(maxq-mean)*(total-reg);
     for(int a:options[n])regrets[n][i][a]=max(0.f,regrets[n][i][a]*gamma+(q[a]-mean));
   }
   transpose(value[n]);
 }
 return regret;
}
int main(int argc,char**argv){
 if(argc<6){fprintf(stderr,"usage: train PREFIX STEPS BASE_MIX REACH_PRIOR DISCOUNT [limit]\n");return 1;}
 int steps=atoi(argv[2]);float beta=atof(argv[3]),alpha=atof(argv[4]),recall=atof(argv[5]);
 if(argc>6)limit=atoi(argv[6]);
 if(steps<1||limit<18||limit>60||alpha<=0||beta<0||beta>1||recall<0)return 2;
 init();
 int done=0;
 string checkpoint=string(argv[1])+".state";
 float settings[]={beta,alpha,recall,float(limit)};
 if(FILE* f=fopen(checkpoint.c_str(),"rb")){
   float saved[4]={};
   if(fread(saved,sizeof(saved),1,f)!=1||memcmp(saved,settings,sizeof(saved))
      ||fread(&done,sizeof(done),1,f)!=1||done<1||done>=steps
      ||fread(regrets,sizeof(regrets),1,f)!=1||fread(avg,sizeof(avg),1,f)!=1||fgetc(f)!=EOF){
      fprintf(stderr,"incompatible checkpoint or already completed. Use a fresh prefix.\n");return 5;
   }
   fclose(f);
 }
 auto start=chrono::steady_clock::now();
 puts("step,seconds,local_gap");
 for(int t=done+1;t<=steps;t++){
   float gap=iteration(t,beta,alpha,recall);
   if(t==1||t==steps||t==5||t==10||t==20||t==50||t==100||t%250==0){
     printf("%d,%.4f,%.8f\n",t,chrono::duration<double>(chrono::steady_clock::now()-start).count(),gap);fflush(stdout);
     auto name=string(argv[1])+"-"+to_string(t)+".raw";
     FILE *out=fopen(name.c_str(),"wb");if(!out)return 3;
     if(fwrite(avg,1,sizeof(avg),out)!=sizeof(avg))return 4;
     if(fclose(out))return 6;
     string tmp=checkpoint+".part";
     FILE *snap=fopen(tmp.c_str(),"wb");
     if(!snap||fwrite(settings,sizeof(settings),1,snap)!=1||fwrite(&t,sizeof(t),1,snap)!=1
        ||fwrite(regrets,sizeof(regrets),1,snap)!=1||fwrite(avg,sizeof(avg),1,snap)!=1
        ||fclose(snap)||rename(tmp.c_str(),checkpoint.c_str()))return 7;
   }
 }
}
