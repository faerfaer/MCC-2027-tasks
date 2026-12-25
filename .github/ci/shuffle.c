// shuffle.c — перемешивание формулы DIMACS для стенда (Сборщик, 25.12; основа — math_obdd/shuffle.py Математика).
// shuffle IN OUT SEED [--signs]
// Перенумерация переменных, перестановка литералов в клаузе и порядка клауз. Знаки — только с --signs
// (для обычного счёта число не меняется и так, но по умолчанию выключено, слово Главкома 25.12 00:55).
// Строки "c t ..." сохраняются; "c p show ... 0" — с перенумерованными переменными; прочие комментарии отбрасываются.
// Число решений (и проекция) сохраняется: перестановка — биекция моделей.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
static uint64_t S;
static uint64_t rnd(void){ uint64_t z=(S+=0x9E3779B97F4A7C15ULL); z=(z^(z>>30))*0xBF58476D1CE4E5B9ULL; z=(z^(z>>27))*0x94D049BB133111EBULL; return z^(z>>31); }
static uint64_t below(uint64_t n){ return rnd()%n; }
typedef struct { int *a; size_t n, cap; } V;
static void push(V*v,int x){ if(v->n==v->cap){ v->cap=v->cap?v->cap*2:1024; v->a=realloc(v->a,v->cap*sizeof(int)); if(!v->a){fprintf(stderr,"память\n");exit(2);} } v->a[v->n++]=x; }
int main(int argc,char**argv){
  if(argc<4){ fprintf(stderr,"usage: shuffle IN OUT SEED [--signs]\n"); return 1; }
  int signs = argc>4 && !strcmp(argv[4],"--signs");
  S = strtoull(argv[3],0,10) ^ 0x5DEECE66DULL;
  FILE*f=fopen(argv[1],"r"); if(!f){perror("in");return 1;}
  long nv=-1, nc=-1; V lit={0}, off={0}, show={0}; char *ct=NULL; int has_show=0;
  push(&off,0);
  char *line=NULL; size_t cap=0; ssize_t len;
  while((len=getline(&line,&cap,f))>0){
    char*p=line; while(*p==' '||*p=='\t')p++;
    if(*p=='c'){
      if(p[1]==' '&&p[2]=='t'&&(p[3]==' '||p[3]=='\n')){ free(ct); ct=strdup(p); }
      else if(!strncmp(p,"c p show",8)){ has_show=1; char*q=p+8; for(;;){ char*e; long x=strtol(q,&e,10); if(e==q)break; q=e; if(x==0)break; push(&show,(int)x);} }
      continue;
    }
    if(*p=='p'){ sscanf(p,"p cnf %ld %ld",&nv,&nc); continue; }
    if(*p=='%') break;
    char*q=p; for(;;){ char*e; long x=strtol(q,&e,10); if(e==q)break; q=e; if(x==0){ push(&off,(int)lit.n); } else { if(labs(x)>nv){fprintf(stderr,"переменная вне заголовка\n");return 3;} push(&lit,(int)x);} }
  }
  fclose(f);
  if(off.a[off.n-1]!=(int)lit.n){ fprintf(stderr,"последняя клауза без 0\n"); return 3; }
  size_t m=off.n-1;
  int *perm=malloc((nv+1)*sizeof(int)); for(long i=1;i<=nv;i++)perm[i]=i;
  for(long i=nv;i>1;i--){ long j=1+below(i); int t=perm[i];perm[i]=perm[j];perm[j]=t; }
  signed char *sg=malloc(nv+1); for(long i=0;i<=nv;i++) sg[i]= signs ? ((rnd()&1)?1:-1) : 1;
  for(size_t i=0;i<lit.n;i++){ int x=lit.a[i]; int v=abs(x); lit.a[i]=(x>0?1:-1)*sg[v]*perm[v]; }
  size_t *ord=malloc(m*sizeof(size_t)); for(size_t i=0;i<m;i++)ord[i]=i;
  for(size_t i=m;i>1;i--){ size_t j=below(i); size_t t=ord[i-1];ord[i-1]=ord[j];ord[j]=t; }
  for(size_t c=0;c<m;c++){ int*a=lit.a+off.a[c]; size_t k=off.a[c+1]-off.a[c]; for(size_t i=k;i>1;i--){ size_t j=below(i); int t=a[i-1];a[i-1]=a[j];a[j]=t; } }
  FILE*o=fopen(argv[2],"w"); if(!o){perror("out");return 1;}
  setvbuf(o,NULL,_IOFBF,1<<22);
  if(ct) fputs(ct,o);
  fprintf(o,"p cnf %ld %zu\n",nv,m);
  if(has_show){ // переменные проекции перенумеровать, порядок перемешать
    for(size_t i=show.n;i>1;i--){ size_t j=below(i); int t=show.a[i-1];show.a[i-1]=show.a[j];show.a[j]=t; }
    fputs("c p show",o); for(size_t i=0;i<show.n;i++) fprintf(o," %d",perm[abs(show.a[i])]); fputs(" 0\n",o);
  }
  for(size_t c=0;c<m;c++){ size_t i=ord[c]; for(int k=off.a[i];k<off.a[i+1];k++) fprintf(o,"%d ",lit.a[k]); fputs("0\n",o); }
  fclose(o); return 0;
}
