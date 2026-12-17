// Отпечаток формулы: h1 — по набору клауз (литералы в клаузе и клаузы отсортированы, дубли убраны),
// h2 — то же после распространения единиц. DIMACS на stdin. Печатает: h1 h2 nvars nclauses status
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
typedef struct { int *l; int n; } Cl;
static uint64_t fnv(uint64_t h, uint64_t x){ h^=x; h*=1099511628211ull; return h; }
static int cmpi(const void*a,const void*b){ int x=*(const int*)a,y=*(const int*)b; return x<y?-1:x>y; }
static int cmpcl(const void*a,const void*b){
  const Cl*x=a,*y=b; if(x->n!=y->n) return x->n-y->n;
  for(int i=0;i<x->n;i++) if(x->l[i]!=y->l[i]) return x->l[i]<y->l[i]?-1:1;
  return 0;
}
static uint64_t hash_set(Cl*c, long n){
  qsort(c,n,sizeof(Cl),cmpcl);
  uint64_t h=1469598103934665603ull; long kept=0;
  for(long i=0;i<n;i++){
    if(i && cmpcl(&c[i],&c[i-1])==0) continue;   // дубли клауз не считаем
    kept++;
    for(int j=0;j<c[i].n;j++) h=fnv(h,(uint64_t)(int64_t)c[i].l[j]);
    h=fnv(h,0xffffffffull);
  }
  return fnv(h,(uint64_t)kept);
}
int main(void){
  int n=0; long m=0; Cl*c=NULL; long nc=0,cap=0;
  char*line=NULL; size_t ln=0;
  while(getline(&line,&ln,stdin)>0){
    if(line[0]=='c'||line[0]=='\n'||line[0]=='\r') continue;
    if(line[0]=='p'){ sscanf(line,"p cnf %d %ld",&n,&m); continue; }
    int cp=0,ccap=8; int*lit=malloc(4*ccap); char*s=line;
    for(;;){ while(*s==' '||*s=='\t'||*s=='\n'||*s=='\r') s++; if(!*s) break;
      long x=strtol(s,&s,10); if(x==0) break;
      if(cp==ccap){ccap*=2; lit=realloc(lit,4*(size_t)ccap);} lit[cp++]=(int)x; }
    if(cp==0){ free(lit); continue; }
    qsort(lit,cp,4,cmpi); int w=1; for(int i=1;i<cp;i++) if(lit[i]!=lit[w-1]) lit[w++]=lit[i]; cp=w;
    if(nc==cap){cap=cap?cap*2:4096; c=realloc(c,sizeof(Cl)*(size_t)cap);}
    c[nc].l=lit; c[nc].n=cp; nc++;
  }
  uint64_t h1=hash_set(c,nc);
  // распространение единиц
  signed char*val=calloc((size_t)n+2,1); int conflict=0;
  for(;;){
    int ch=0;
    for(long i=0;i<nc;i++){
      if(!c[i].l) continue;
      int unassigned=0, sat=0, u=0;
      for(int j=0;j<c[i].n;j++){ int L=c[i].l[j]; int v=abs(L); if(v>n) continue;
        signed char a=val[v]; int want=L>0?1:-1;
        if(a==0){ unassigned++; u=L; } else if(a==want){ sat=1; break; } }
      if(sat) continue;
      if(unassigned==0){ conflict=1; break; }
      if(unassigned==1){ int v=abs(u); signed char want=u>0?1:-1;
        if(val[v]==0){ val[v]=want; ch=1; } }
    }
    if(conflict||!ch) break;
  }
  uint64_t h2;
  if(conflict) h2=0;
  else {
    Cl*d=malloc(sizeof(Cl)*(size_t)(nc?nc:1)); long nd=0;
    for(long i=0;i<nc;i++){
      int sat=0,cp2=0; int*lit=malloc(4*(size_t)(c[i].n?c[i].n:1));
      for(int j=0;j<c[i].n;j++){ int L=c[i].l[j]; int v=abs(L); if(v>n){lit[cp2++]=L;continue;}
        signed char a=val[v]; int want=L>0?1:-1;
        if(a==0) lit[cp2++]=L; else if(a==want){ sat=1; break; } }
      if(sat||cp2==0){ free(lit); continue; }
      d[nd].l=lit; d[nd].n=cp2; nd++;
    }
    h2=hash_set(d,nd);
  }
  printf("%016llx %016llx %d %ld %s\n",(unsigned long long)h1,(unsigned long long)h2,n,nc,conflict?"unsat_by_up":"ok");
  return 0;
}
