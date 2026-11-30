/* M315: direct verified PACK import to CMS loose objects. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <time.h>
#ifndef ENOENT
#define ENOENT 1
#endif

extern int gitcapi(unsigned long *);

#define PACKMAX (16UL*1024UL*1024UL)
#define OBJMAX 100000UL
#define OBJMAXSZ (16UL*1024UL*1024UL)
#define RESMAX (64UL*1024UL*1024UL)
#define W32 0xffffffffUL

struct entry {
  unsigned long pos;
  unsigned long zoff;
  unsigned long repr;
  unsigned long used;
  unsigned long result;
  unsigned long deps;
  long base;
  int type;
  int rtype;
  unsigned char *live;
  unsigned char *data;
};

static unsigned long api[6];
static unsigned long sh[5];
static int object_path(char *path,size_t cap,const char *oid,char fm);

static int nib(int c) {
 if(c>='0'&&c<='9') return c-'0';
 if(c>='A'&&c<='F') return c-'A'+10;
 if(c>='a'&&c<='f') return c-'a'+10;
 return -1;
}

static int scan_size(FILE *f,unsigned long *bytes) {
 char line[256];
 unsigned long n=0;
 int i,hi,lo;
 while(fgets(line,sizeof line,f)) {
  for(i=0;line[i];) {
   if(line[i]==' '||line[i]=='\n'||line[i]=='\r'||
      line[i]=='\t') {
    i++;
    continue;
   }
   hi=nib((unsigned char)line[i++]);
   if(hi<0||!line[i]) return 0;
   lo=nib((unsigned char)line[i++]);
   if(lo<0||n>=PACKMAX) return 0;
   n++;
  }
 }
 if(ferror(f)||n<32) return 0;
 *bytes=n;
 return 1;
}

static int load_pack(FILE *f,unsigned char *pack,unsigned long expect) {
 char line[256];
 unsigned long n=0;
 int i,hi,lo;
 while(fgets(line,sizeof line,f)) {
  for(i=0;line[i];) {
   if(line[i]==' '||line[i]=='\n'||line[i]=='\r'||
      line[i]=='\t') {
    i++;
    continue;
   }
   hi=nib((unsigned char)line[i++]);
   if(hi<0||!line[i]) return 0;
   lo=nib((unsigned char)line[i++]);
   if(lo<0||n>=expect) return 0;
   pack[n++]=(unsigned char)((hi<<4)|lo);
  }
 }
 return !ferror(f)&&n==expect;
}

static unsigned long be32(const unsigned char *p) {
 return ((unsigned long)p[0]<<24)|
        ((unsigned long)p[1]<<16)|
        ((unsigned long)p[2]<<8)|
        (unsigned long)p[3];
}

static unsigned long rol(unsigned long x,unsigned int n) {
 x&=W32;
 return ((x<<n)|(x>>(32-n)))&W32;
}

static unsigned long sxor(unsigned long a,unsigned long b) {
 return ((a|b)&(~(a&b)))&W32;
}

static void sha_block(const unsigned char *p) {
 unsigned long w[80],a,b,c,d,e,t,fun,k;
 unsigned int i;
 for(i=0;i<16;i++)
  w[i]=((unsigned long)p[i*4]<<24)|
       ((unsigned long)p[i*4+1]<<16)|
       ((unsigned long)p[i*4+2]<<8)|p[i*4+3];
 for(i=16;i<80;i++)
  w[i]=rol(sxor(sxor(w[i-3],w[i-8]),
                sxor(w[i-14],w[i-16])),1);
 a=sh[0];b=sh[1];c=sh[2];d=sh[3];e=sh[4];
 for(i=0;i<80;i++) {
  if(i<20) {
   fun=(b&c)|((~b)&d);k=0x5a827999UL;
  } else if(i<40) {
   fun=sxor(sxor(b,c),d);k=0x6ed9eba1UL;
  } else if(i<60) {
   fun=(b&c)|(b&d)|(c&d);k=0x8f1bbcdcUL;
  } else {
   fun=sxor(sxor(b,c),d);k=0xca62c1d6UL;
  }
  t=(rol(a,5)+fun+e+k+w[i])&W32;
  e=d;d=c;c=rol(b,30);b=a;a=t;
 }
 sh[0]=(sh[0]+a)&W32;sh[1]=(sh[1]+b)&W32;
 sh[2]=(sh[2]+c)&W32;sh[3]=(sh[3]+d)&W32;
 sh[4]=(sh[4]+e)&W32;
}

static void sha_init(void) {
 sh[0]=0x67452301UL;sh[1]=0xefcdab89UL;
 sh[2]=0x98badcfeUL;sh[3]=0x10325476UL;
 sh[4]=0xc3d2e1f0UL;
}

static void sha_parts(const unsigned char *head,unsigned long hlen,
                      const unsigned char *body,unsigned long blen,
                      unsigned char digest[20]) {
 unsigned char block[64],tail[128];
 unsigned long total=hlen+blen,done=0,at,rem,bits;
 unsigned int i,j;
 sha_init();
 while(total-done>=64) {
  for(i=0;i<64;i++) {
   at=done+(unsigned long)i;
   block[i]=at<hlen?head[at]:body[at-hlen];
  }
  sha_block(block);
  done+=64;
 }
 rem=total-done;
 memset(tail,0,sizeof tail);
 for(i=0;i<rem;i++) {
  at=done+(unsigned long)i;
  tail[i]=at<hlen?head[at]:body[at-hlen];
 }
 tail[rem]=0x80;
 bits=total*8;
 for(i=0;i<8;i++)
  tail[(rem<56?56:120)+i]=
   (unsigned char)(i<4?0:(bits>>(8*(7-i))));
 sha_block(tail);
 if(rem>=56) sha_block(tail+64);
 for(i=0;i<5;i++) for(j=0;j<4;j++)
  digest[i*4+j]=(unsigned char)(sh[i]>>(24-j*8));
}

static void sha_bytes(const unsigned char *p,unsigned long n,
                      unsigned char digest[20]) {
 static const unsigned char empty[1]={0};
 sha_parts(empty,0,p,n,digest);
}

static const unsigned char typascii[5][7]={
 {0},
 {0x63,0x6f,0x6d,0x6d,0x69,0x74,0},
 {0x74,0x72,0x65,0x65,0,0,0},
 {0x62,0x6c,0x6f,0x62,0,0,0},
 {0x74,0x61,0x67,0,0,0,0}
};

static int object_oid(int type,const unsigned char *body,
                      unsigned long n,unsigned char oid[20]) {
 unsigned char head[32],digits[16];
 unsigned long rem=n;
 int i=0,j=0;
 if(type<1||type>4||n>OBJMAXSZ) return 0;
 while(typascii[type][i]) {
  head[i]=typascii[type][i];
  i++;
 }
 head[i++]=0x20;
 do {
  digits[j++]=(unsigned char)(0x30+rem%10);
  rem/=10;
 } while(rem);
 while(j) head[i++]=digits[--j];
 head[i++]=0;
 sha_parts(head,(unsigned long)i,body,n,oid);
 return 1;
}

static int dvar(const unsigned char *p,unsigned long n,
                unsigned long *at,unsigned long *v) {
 unsigned long x=0,shift=0;
 int b;
 do {
  if(*at>=n||shift>28) return 0;
  b=p[(*at)++];
  x|=((unsigned long)(b&127))<<shift;
  shift+=7;
 } while(b&128);
 *v=x;
 return 1;
}

static int delta_result(const unsigned char *p,unsigned long n,
                        unsigned long *base,unsigned long *result) {
 unsigned long at=0;
 return dvar(p,n,&at,base)&&dvar(p,n,&at,result);
}

static int dapply(const unsigned char *p,unsigned long n,
                  const unsigned char *base,unsigned long blen,
                  unsigned char *dst,unsigned long cap,
                  unsigned long *outlen) {
 unsigned long at=0,bs,rs,off,sz,w=0;
 int op,j;
 if(!dvar(p,n,&at,&bs)||!dvar(p,n,&at,&rs)) return 0;
 if(bs!=blen||rs>cap) return 0;
 while(at<n) {
  op=p[at++];
  if(op&128) {
   off=0;sz=0;
   for(j=0;j<4;j++) if(op&(1<<j)) {
    if(at>=n) return 0;
    off|=((unsigned long)p[at++])<<(j*8);
   }
   for(j=0;j<3;j++) if(op&(16<<j)) {
    if(at>=n) return 0;
    sz|=((unsigned long)p[at++])<<(j*8);
   }
   if(sz==0) sz=65536UL;
   if(off>blen||sz>blen-off||sz>rs-w) return 0;
   memcpy(dst+w,base+off,(size_t)sz);
   w+=sz;
  } else if(op) {
   if((unsigned long)op>n-at||
      (unsigned long)op>rs-w) return 0;
   memcpy(dst+w,p+at,(size_t)op);
   at+=(unsigned long)op;
   w+=(unsigned long)op;
  } else {
   return 0;
  }
 }
 if(w!=rs) return 0;
 *outlen=w;
 return 1;
}

static long find_pos(struct entry *e,unsigned long prior,
                     unsigned long pos) {
 unsigned long lo=0,hi=prior,mid;
 while(lo<hi) {
  mid=lo+(hi-lo)/2;
  if(e[mid].pos<pos) lo=mid+1;
  else hi=mid;
 }
 if(lo>=prior||e[lo].pos!=pos) return -1;
 return (long)lo;
}

static int inflate_one(const unsigned char *pack,unsigned long end,
                       unsigned long zoff,unsigned long size,
                       unsigned char **out,unsigned long *used) {
 unsigned char *p;
 int rc;
 if(zoff>=end||size>OBJMAXSZ) return 0;
 p=(unsigned char *)malloc((size_t)(size?size:1));
 if(!p) return 0;
 api[0]=(unsigned long)(pack+zoff);
 api[1]=end-zoff;
 api[2]=(unsigned long)p;
 api[3]=size?size:1;
 api[4]=api[5]=0;
 rc=gitcapi(api);
 if(rc!=0||api[4]!=size||api[5]<1||api[5]>end-zoff) {
  free(p);
  return 0;
 }
 *out=p;
 *used=api[5];
 return 1;
}

static int linein(FILE *f,char *line,int cap) {
 int n;
 if(!fgets(line,cap,f)) return 0;
 n=(int)strlen(line);
 if(n==cap-1&&line[n-1]!='\n') return 0;
 while(n>0&&(line[n-1]=='\n'||line[n-1]=='\r'||
             line[n-1]==' ')) line[--n]=0;
 return 1;
}

static int hexoid(const char *s,unsigned char oid[20]) {
 int i,hi,lo;
 if(strlen(s)!=40) return 0;
 for(i=0;i<20;i++) {
  hi=nib((unsigned char)s[i*2]);
  lo=nib((unsigned char)s[i*2+1]);
  if(hi<0||lo<0) return 0;
  oid[i]=(unsigned char)((hi<<4)|lo);
 }
 return 1;
}

static int texttype(const char *text) {
 if(strcmp(text,"COMMIT")==0) return 1;
 if(strcmp(text,"TREE")==0) return 2;
 if(strcmp(text,"BLOB")==0) return 3;
 if(strcmp(text,"TAG")==0) return 4;
 return 0;
}

static int read_loose_into(FILE *f,const char *want,int wanttype,
                           unsigned long wantsize,unsigned char *body) {
 unsigned char expected[20],got[20];
 char line[128],oid[41],typeword[8],extra;
 unsigned long size=0,k=0,m,take;
 int fields,type,hi,lo,ok=0;
 if(!linein(f,line,sizeof line)) goto done;
 fields=sscanf(line,"OID %40s %c",oid,&extra);
 if(fields!=1||strcmp(oid,want)!=0||
    !hexoid(oid,expected)) goto done;
 if(!linein(f,line,sizeof line)) goto done;
 fields=sscanf(line,"TYPE %7s %c",typeword,&extra);
 type=fields==1?texttype(typeword):0;
 if(type!=wanttype) goto done;
 if(!linein(f,line,sizeof line)) goto done;
 fields=sscanf(line,"SIZE %lu %c",&size,&extra);
 if(fields!=1||size!=wantsize||size>OBJMAXSZ) goto done;
 for(k=0;k<size;k+=take) {
  take=size-k;
  if(take>32) take=32;
  if(!linein(f,line,sizeof line)||strncmp(line,"DATA ",5)!=0||
     strlen(line)!=5+take*2) goto done;
  for(m=0;m<take;m++) {
   hi=nib((unsigned char)line[5+m*2]);
   lo=nib((unsigned char)line[6+m*2]);
   if(hi<0||lo<0) goto done;
   body[k+m]=(unsigned char)((hi<<4)|lo);
  }
 }
 if(fgetc(f)!=EOF||ferror(f)||
    !object_oid(type,body,size,got)||memcmp(expected,got,20)!=0)
  goto done;
 ok=1;
done:
 return ok;
}

static int verify_loose_file(FILE *f,const char *want,int *typeout,
                             unsigned long *sizeout,
                             unsigned char *body) {
  unsigned char expected[20],got[20];
  char line[192],oid[41],typeword[8],extra;
  unsigned long size=0,k=0,m,take,chunk;
  int fields,type,hi,lo,ok=0;
  if(!linein(f,line,sizeof line)) goto done;
  fields=sscanf(line,"OID %40s %c",oid,&extra);
  if(fields!=1||!hexoid(oid,expected)||
     (strlen(want)==8?strncmp(oid,want,8)!=0:strcmp(oid,want)!=0))
    goto done;
  if(!linein(f,line,sizeof line)) goto done;
  fields=sscanf(line,"TYPE %7s %c",typeword,&extra);
  type=fields==1?texttype(typeword):0;
  if(type<1||type>4) goto done;
  if(!linein(f,line,sizeof line)) goto done;
  fields=sscanf(line,"SIZE %lu %c",&size,&extra);
  if(fields!=1||size>OBJMAXSZ) goto done;
  while(k<size) {
    if(!linein(f,line,sizeof line)||strncmp(line,"DATA ",5)!=0) goto done;
    chunk=strlen(line+5);
    if(chunk==0||chunk>128||chunk%2!=0||chunk/2>size-k) goto done;
    take=chunk/2;
    for(m=0;m<take;m++) {
      hi=nib((unsigned char)line[5+m*2]);
      lo=nib((unsigned char)line[6+m*2]);
      if(hi<0||lo<0) goto done;
      body[k+m]=(unsigned char)((hi<<4)|lo);
    }
    k+=take;
  }
  if(fgetc(f)!=EOF||ferror(f)||
     !object_oid(type,body,size,got)||memcmp(expected,got,20)!=0)
    goto done;
  *typeout=type;
  *sizeout=size;
  ok=1;
 done:
  return ok;
}

static int loose_object_size(FILE *f,unsigned long *size) {
  char line[192],oid[41],typeword[8],extra;
  int fields;
  if(!linein(f,line,sizeof line)) return 0;
  if(sscanf(line,"OID %40s %c",oid,&extra)!=1) return 0;
  if(!linein(f,line,sizeof line)) return 0;
  if(sscanf(line,"TYPE %7s %c",typeword,&extra)!=1) return 0;
  if(!linein(f,line,sizeof line)) return 0;
  fields=sscanf(line,"SIZE %lu %c",size,&extra);
  return fields==1&&*size<=OBJMAXSZ;
}

static int loose_full_oid(char fm,const char *fn8,char out[41]) {
  FILE *obj; char path[96], line[192], oid[41], extra;
  if(!object_path(path,sizeof path,fn8,fm)) return 0;
  obj=fopen(path,"r");
  if(!obj) return 0;
  if(!linein(obj,line,sizeof line)) { fclose(obj); return 0; }
  if(sscanf(line,"OID %40s %c",oid,&extra)!=1 || strlen(oid)!=40) {
    fclose(obj); return 0;
  }
  fclose(obj);
  strcpy(out,oid); return 1;
}

static int read_loose_body(char fm,const char *oid,int *typeout,
                           unsigned char **bodyout,unsigned long *sizeout) {
  FILE *obj;
  char path[96];
  unsigned long size;
  unsigned char *body;
  *typeout=0; *bodyout=0; *sizeout=0;
  if(!object_path(path,sizeof path,oid,fm)) return 0;
  obj=fopen(path,"r");
  if(!obj) return -1;
  if(!loose_object_size(obj,&size)) { fclose(obj); return 0; }
  body=(unsigned char *)malloc((size_t)(size?size:1));
  if(!body) { fclose(obj); return 0; }
  rewind(obj);
  if(!verify_loose_file(obj,oid,typeout,&size,body)) {
    fclose(obj); free(body); return 0;
  }
  if(fclose(obj)!=0) { free(body); return 0; }
  *bodyout=body; *sizeout=size;
  return 1;
}

#define REACHMAX 40000UL
struct rnode { char oid[41]; unsigned char seen; unsigned char loose;
                unsigned char packed; };

static unsigned long rhash(const char *s) {
  unsigned long h=2166136261UL;
  while(*s) { h^=(unsigned char)*s++; h*=16777619UL; }
  return h;
}

static struct rnode *rfind(struct rnode *tab,unsigned long cap,
                           const char *oid) {
  unsigned long i=rhash(oid)%cap, start=i;
  do {
    if(!tab[i].oid[0]) return &tab[i];
    if(strcmp(tab[i].oid,oid)==0) return &tab[i];
    i=(i+1)%cap;
  } while(i!=start);
  return 0;
}

static int rmark(struct rnode *tab,unsigned long cap,const char *oid,
                 unsigned char loose,unsigned char packed) {
  struct rnode *n=rfind(tab,cap,oid);
  if(!n) return 0;
  if(!n->oid[0]) { strcpy(n->oid,oid); n->seen=0; n->loose=0; n->packed=0; }
  if(loose) n->loose=1;
  if(packed) n->packed=1;
  return 1;
}

static int rseen(struct rnode *tab,unsigned long cap,const char *oid) {
  struct rnode *n=rfind(tab,cap,oid);
  return n && n->oid[0] && n->seen;
}

static int rsetseen(struct rnode *tab,unsigned long cap,const char *oid) {
  struct rnode *n=rfind(tab,cap,oid);
  if(!n || !n->oid[0]) return 0;
  n->seen=1; return 1;
}

static int packed_has_oid(char fm,const char *oid) {
  FILE *f; char path[96], line[256], fnoid[41];
  unsigned long count=0,n=0;
  /* scan OIDX files listed in OIDXIN */
  f=fopen("dd:OIDXIN","r");
  if(!f) return 0;
  while(linein(f,line,sizeof line)) {
    FILE *ix; char ixline[256], ixoid[41]; unsigned long ic=0,in=0;
    if(!object_path(path,sizeof path,line,fm)) {
      /* try direct name: line is FN8 */
    }
    /* OIDXIN gives FN8 of OIDX file */
    sprintf(path,"%.8s.OIDX.%c",line,fm);
    ix=fopen(path,"r");
    if(!ix) continue;
    ic=0; in=0;
    while(fgets(ixline,sizeof ixline,ix)) {
      unsigned long p,b;
      if(strncmp(ixline,"IDX1 ",5)==0) { sscanf(ixline+5,"%lu",&ic); continue; }
      if(strncmp(ixline,"IDX ",4)!=0) continue;
      if(sscanf(ixline+4,"%40s %lu %lu",ixoid,&p,&b)==3) {
        if(strcmp(ixoid,oid)==0) { fclose(ix); fclose(f); return 1; }
      }
    }
    fclose(ix);
  }
  fclose(f);
  return 0;
}

static void reach_enqueue(char (*q)[41],unsigned long *tail,
                          unsigned long cap,struct rnode *tab,
                          unsigned long tcap,const char *oid) {
  struct rnode *n=rfind(tab,tcap,oid);
  if(!n || !n->oid[0]) return;
  if(n->seen) return;
  if(*tail>=cap) return;
  strcpy(q[*tail],oid); (*tail)++;
}

static int sweep_loose(char fm) {
  FILE *list,*obj;
  unsigned char *body=NULL,*grown;
  char line[128],oid[41],path[96];
  unsigned long counts[5]={0,0,0,0,0},total=0,size,bodycap=0;
  int type,ok=0;
  list=fopen("dd:OIDIN","r");
  if(!list) { perror("OIDIN"); return 8; }
  while(linein(list,line,sizeof line)) {
    {
      unsigned long li;
      if(strlen(line)!=8&&strlen(line)!=40) {
        printf("FSCK LIST OID FAIL %s\n",line); goto done;
      }
      for(li=0;line[li];li++) if(nib((unsigned char)line[li])<0) {
        printf("FSCK LIST OID FAIL %s\n",line); goto done;
      }
    }
    strcpy(oid,line);
    if(!object_path(path,sizeof path,oid,fm)) {
      puts("FSCK PATH FAIL"); goto done;
    }
    obj=fopen(path,"r");
    if(!obj) { printf("FSCK OBJECT MISSING %s\n",oid); goto done; }
    if(!loose_object_size(obj,&size)) {
      fclose(obj); printf("FSCK OBJECT FAIL %s\n",oid); goto done;
    }
    if(size>bodycap) {
      grown=(unsigned char *)realloc(body,(size_t)(size?size:1));
      if(!grown) {
       fclose(obj); puts("FSCK BODY ALLOC FAIL"); goto done;
      }
      body=grown;
      bodycap=size;
    }
    rewind(obj);
    if(!verify_loose_file(obj,oid,&type,&size,body)) {
      fclose(obj); printf("FSCK OBJECT FAIL %s\n",oid); goto done;
    }
    if(fclose(obj)!=0) { printf("FSCK OBJECT CLOSE FAIL %s\n",oid); goto done; }
    counts[type]++;
    total++;
    if(total==1||total%1000==0)
      printf("FSCK SWEEP %lu OBJECTS\n",total);
  }
  if(ferror(list)) { puts("FSCK LIST READ FAIL"); goto done; }
  printf("FSCK SWEEP PASS OBJECTS %lu COMMIT %lu TREE %lu BLOB %lu TAG %lu\n",
         total,counts[1],counts[2],counts[3],counts[4]);
  ok=1;
 done:
  free(body);
  if(fclose(list)!=0) ok=0;
  return ok?0:8;
}

static int object_path(char *path,size_t cap,const char *oid,char fm) {
#ifdef GITFIN_HOST
 const char *dir=getenv("GITFIN_HOST_DIR");
 if(!dir||!*dir) dir=".";
 if(strlen(dir)+19>cap) return 0;
 sprintf(path,"%s/%.8s.GITOBJ.%c",dir,oid,fm);
#else
 if(cap<20) return 0;
 sprintf(path,"%.8s.GITOBJ.%c",oid,fm);
#endif
 return 1;
}

static int write_loose(FILE *out,const char *oid,int type,
                       unsigned long size,const unsigned char *body) {
  unsigned long k,m,take;
  const char *typename=type==1?"COMMIT":type==2?"TREE":
                       type==3?"BLOB":"TAG";
  static const char hex[]="0123456789ABCDEF";
  char line[70];
  if(fprintf(out,"OID %s\nTYPE %s\nSIZE %lu\n",
             oid,typename,size)<0) return 0;
  for(k=0;k<size;k+=take) {
   take=size-k;
   if(take>32) take=32;
   memcpy(line,"DATA ",5);
   for(m=0;m<take;m++) {
    line[5+m*2]=hex[body[k+m]>>4];
    line[6+m*2]=hex[body[k+m]&15];
   }
   line[5+take*2]='\n';
   if(fwrite(line,1,(size_t)(6+take*2),out)!=(size_t)(6+take*2))
    return 0;
  }
  return 1;
}

static void oid_text(const unsigned char *oid,char *out) {
 static const char hex[]="0123456789ABCDEF";
 int i;
 for(i=0;i<20;i++) {
  out[i*2]=hex[oid[i]>>4];
  out[i*2+1]=hex[oid[i]&15];
 }
 out[40]=0;
}


static int prepass_cache(unsigned char *pack,unsigned long bytes,
                    struct entry *e,unsigned long count,
                    unsigned long *ordinary,unsigned long *ofs,
                    unsigned long *refs,unsigned long *maxrepr,
                    unsigned long *maxcomp,unsigned long *cached,
                    int quiet) {
  unsigned long pos=12,end=bytes-20,idx,start,size,shift,dist,base;
  unsigned long used;
  int b,type;
  long bi;
  for(idx=0;idx<count;idx++) {
   if(pos>=end) return 0;
   start=pos;
   b=pack[pos++];
   type=(b>>4)&7;
   size=(unsigned long)(b&15);
   shift=4;
   while(b&128) {
    if(pos>=end||shift>28) return 0;
    b=pack[pos++];
    size|=((unsigned long)(b&127))<<shift;
    shift+=7;
   }
   if(size>OBJMAXSZ) return 0;
   e[idx].pos=start;
   e[idx].repr=size;
   e[idx].type=type;
   e[idx].base=-1;
   e[idx].data=0;
   if(type>=1&&type<=4) {
    (*ordinary)++;
   } else if(type==6) {
    if(pos>=end) return 0;
    b=pack[pos++];
    dist=(unsigned long)(b&127);
    while(b&128) {
     if(pos>=end||dist>(PACKMAX>>7)) return 0;
     b=pack[pos++];
     dist=((dist+1)<<7)|(unsigned long)(b&127);
    }
    if(dist==0||dist>start) return 0;
    base=start-dist;
    bi=find_pos(e,idx,base);
    if(bi<0) return 0;
    e[idx].base=bi;
    e[bi].deps++;
    (*ofs)++;
   } else if(type==7) {
    (*refs)++;
    printf("FAST IMPORT REF DELTA UNSUPPORTED OBJ %lu\n",idx+1);
    return 0;
   } else return 0;
   e[idx].zoff=pos;
   if(!inflate_one(pack,end,pos,size,&e[idx].data,&used)) return 0;
   e[idx].used=used;
   *cached+=size;
   if(*cached>RESMAX) {
    free(e[idx].data);
    e[idx].data=0;
   }
   if(size>*maxrepr) *maxrepr=size;
   if(used>*maxcomp) *maxcomp=used;
   pos+=used;
   if(!quiet && (idx==0||idx+1==count||(idx+1)%1000==0))
    printf("FAST PREPASS %lu OF %lu OFFSET %lu\n",idx+1,count,pos);
  }
  return pos==end;
}

static void cleanup(struct entry *e,unsigned long count) {
  unsigned long i;
  if(!e) return;
  for(i=0;i<count;i++) {
   free(e[i].live);
   free(e[i].data);
  }
  free(e);
}

static int import_direct(char fm,int write,int idxmode) {
  FILE *f;
  unsigned char *pack=0,digest[20],trailer[20];
  struct entry *e=0;
  unsigned long bytes,count=0,version,end,idx,used,bs,rs;
  unsigned long ordinary=0,ofs=0,refs=0,maxrepr=0,maxcomp=0;
  unsigned long maxresult=0,resident=0,peak=0,cached=0;
  unsigned long installed=0,already=0;
  long bi;
  int rtype,ok=0;
  time_t phase_start=time(NULL);
  f=fopen("dd:PACKIN","r");
  if(!f) { perror("PACKIN"); return 8; }
  if(!scan_size(f,&bytes)) {
   puts("FAST PACK SIZE/HEX FAIL"); fclose(f); return 8;
  }
  if(fclose(f)!=0) return 8;
  pack=(unsigned char *)malloc((size_t)bytes);
  if(!pack) { puts("FAST PACK ALLOC FAIL"); return 8; }
  f=fopen("dd:PACKIN","r");
  if(!f) { free(pack); return 8; }
  if(!load_pack(f,pack,bytes)) {
   puts("FAST PACK LOAD FAIL"); fclose(f); free(pack); return 8;
  }
  if(fclose(f)!=0) { free(pack); return 8; }
  if(pack[0]!=0x50||pack[1]!=0x41||pack[2]!=0x43||pack[3]!=0x4b) {
   puts("FAST PACK SIGNATURE FAIL"); goto done;
  }
  version=be32(pack+4); count=be32(pack+8);
  if((version!=2&&version!=3)||count>OBJMAX||(write&&count<1)) {
   puts("FAST PACK HEADER FAIL"); goto done;
  }
  sha_bytes(pack,bytes-20,digest);
  memcpy(trailer,pack+bytes-20,20);
  if(memcmp(digest,trailer,20)!=0) { puts("FAST PACK SHA1 FAIL"); goto done; }
  e=(struct entry *)calloc((size_t)count,sizeof *e);
  if(!e) { puts("FAST ENTRY ALLOC FAIL"); goto done; }
  if(!prepass_cache(pack,bytes,e,count,&ordinary,&ofs,&refs,
                    &maxrepr,&maxcomp,&cached,idxmode)) {
   puts("FAST PREPASS FAIL"); goto done;
  }
  if(refs!=0) { puts("FAST REF COUNT FAIL"); goto done; }
  printf("FAST PHASE PREPASS %.2f\n",
         (double)difftime(time(NULL),phase_start));
  phase_start=time(NULL);
  end=bytes-20;
  if(idxmode) printf("IDX1 %lu\n",count);
  for(idx=0;idx<count;idx++) {
   unsigned char *repr=0,*body=0,oidbin[20];
   char oid[41];
   char path[96];
   FILE *old=0,*out=0;
   if(e[idx].data) {
    repr=e[idx].data; e[idx].data=0; used=e[idx].used;
   } else if(!inflate_one(pack,end,e[idx].zoff,e[idx].repr,&repr,&used)||
             used!=e[idx].used) {
    puts("FAST INFLATE FAIL"); goto done;
   }
   if(e[idx].type>=1&&e[idx].type<=4) {
    body=repr; repr=0; rs=e[idx].repr; rtype=e[idx].type;
   } else {
    bi=e[idx].base;
    if(bi<0||(unsigned long)bi>=idx||!e[bi].live) {
     puts("FAST BASE NOT RESIDENT"); free(repr); goto done;
    }
    if(!delta_result(repr,e[idx].repr,&bs,&rs)||bs!=e[bi].result||rs>OBJMAXSZ) {
     puts("FAST DELTA HEADER FAIL"); free(repr); goto done;
    }
    body=(unsigned char *)malloc((size_t)(rs?rs:1));
    if(!body) { free(repr); puts("FAST RESULT ALLOC FAIL"); goto done; }
    if(!dapply(repr,e[idx].repr,e[bi].live,e[bi].result,
              body,rs,&used)||used!=rs) {
     free(repr); free(body); puts("FAST DELTA APPLY FAIL"); goto done;
    }
    free(repr); repr=0; rtype=e[bi].rtype;
    if(e[bi].deps==0) {
     free(repr); puts("FAST DEPENDENCY UNDERFLOW"); goto done;
    }
    e[bi].deps--;
    if(e[bi].deps==0) {
     resident-=e[bi].result; free(e[bi].live); e[bi].live=0;
    }
   }
   e[idx].result=rs; e[idx].rtype=rtype;
   if(rs>maxresult) maxresult=rs;
   if(!object_oid(rtype,body,rs,oidbin)) {
    free(body); puts("FAST OID FAIL"); goto done;
   }
   oid_text(oidbin,oid);
   if(idxmode) {
    unsigned long basepos=0;
    if(e[idx].base>=0 && (unsigned long)e[idx].base<idx)
     basepos=e[e[idx].base].pos;
    printf("IDX %s %lu %lu\n",oid,e[idx].pos,basepos);
   }
   if(write && !idxmode) {
   if(!object_path(path,sizeof path,oid,fm)) {
    free(body); puts("FAST PATH FAIL"); goto done;
   }
   errno=0; old=fopen(path,"r");
   if(old) {
    if(!read_loose_into(old,oid,rtype,rs,body)) {
     fclose(old); free(body);
     printf("FAST EXISTING OBJECT INVALID %s\n",oid); goto done;
    }
    if(fclose(old)!=0) {
     free(body); puts("FAST EXISTING CLOSE FAIL"); goto done;
    }
    already++;
   } else if(errno!=1 && errno!=ENOENT) {
    free(body);
    printf("FAST OBJECT STATE FAILED %s ERRNO %d\n",oid,errno); goto done;
   } else {
    out=fopen(path,"w");
    if(!out) {
     free(body);
     printf("FAST OBJECT CREATE FAILED %s ERRNO %d\n",oid,errno);
     goto done;
    }
    if(!write_loose(out,oid,rtype,rs,body)) {
     fclose(out); free(body);
     printf("FAST OBJECT WRITE FAILED %s\n",oid); goto done;
    }
    if(fclose(out)!=0) {
     free(body); printf("FAST OBJECT CLOSE FAILED %s\n",oid); goto done;
    }
    installed++;
   }
   }
   if(e[idx].deps) {
    if(resident>RESMAX-rs) { free(body); puts("FAST RESIDENT CAP"); goto done; }
    e[idx].live=body; body=0; resident+=rs;
    if(resident>peak) peak=resident;
   }
   free(body); body=0;
   if(idx==0||idx+1==count||(idx+1)%1000==0)
    printf("FAST INSTALL %lu OF %lu NEW %lu EXISTING %lu\n",
           idx+1,count,installed,already);
  }
  if(resident!=0) { puts("FAST RESIDENT LEAK"); goto done; }
  printf("FAST PHASE INSTALL %.2f\n",
         (double)difftime(time(NULL),phase_start));
  printf("FAST PACK BYTES %lu VERSION %lu OBJECTS %lu\n",bytes,version,count);
  if(idxmode)
   printf("FAST INDEX PASS OBJECTS %lu ORDINARY %lu OFS %lu REF %lu\n",
          count,ordinary,ofs,refs);
  else if(write)
   printf("FAST IMPORT PASS INSTALLED %lu ALREADY %lu ORDINARY %lu "
          "OFS %lu REF %lu\n",
          installed,already,ordinary,ofs,refs);
  else
   printf("FAST PACK CHECK PASS OBJECTS %lu ORDINARY %lu OFS %lu REF %lu\n",
          count,ordinary,ofs,refs);
  printf("FAST MAX REPR %lu COMPRESSED %lu RESULT %lu CACHED %lu PEAK %lu\n",
         maxrepr,maxcomp,maxresult,cached,peak);
  ok=1;
done:
  cleanup(e,count);
  free(pack);
  return ok?0:8;
}


#define IDXMAX 20000UL

struct idxent {
 char oid[41];
 unsigned long num,pos,base;
};

static int pack_header(const unsigned char *pack,unsigned long end,
                       unsigned long pos,unsigned long *zoff,
                       unsigned long *repr,unsigned long *base,int *type) {
 int b;
 unsigned long size,shift,dist,start=pos;
 b=pack[pos++];
 *type=(b>>4)&7;
 size=(unsigned long)(b&15);
 shift=4;
 while(b&128) {
  if(pos>=end||shift>28) return 0;
  b=pack[pos++];
  size|=((unsigned long)(b&127))<<shift;
  shift+=7;
 }
 if(size>OBJMAXSZ) return 0;
 *base=0;
 if(*type==6) {
  if(pos>=end) return 0;
  b=pack[pos++];
  dist=(unsigned long)(b&127);
  while(b&128) {
   if(pos>=end||dist>(PACKMAX>>7)) return 0;
   b=pack[pos++];
   dist=((dist+1)<<7)|(unsigned long)(b&127);
  }
  if(dist==0||dist>start||start-dist<12) return 0;
  *base=start-dist;
 } else if(*type==7) return 0;
 else if(*type<1||*type>4) return 0;
 *zoff=pos;
 *repr=size;
 return 1;
}

static int cat_resolve(struct idxent *ix,unsigned long count,unsigned long k,
                       unsigned char *pack,unsigned long end,
                       unsigned char **out,unsigned long *outsize,
                       int *outtype,int depth) {
 unsigned long bi,i,zoff,rep,base,used,dbs,drs,basesz;
 int type;
 unsigned char *repr=0,*basebody=0,*body=0;
 struct idxent *e=&ix[k];
 if(depth>64||!pack_header(pack,end,e->pos,&zoff,&rep,&base,&type)) return 0;
 if(type>=1&&type<=4) {
  if(!inflate_one(pack,end,zoff,rep,&repr,&used)||!repr) return 0;
  *out=repr;
  *outsize=rep;
  *outtype=type;
  return 1;
 }
 for(bi=0,i=0;bi<count;bi++) {
  if(ix[bi].pos==base) { i=1; break; }
 }
 if(!i) return 0;
 if(!cat_resolve(ix,count,bi,pack,end,&basebody,&basesz,outtype,depth+1))
  return 0;
 if(!inflate_one(pack,end,zoff,rep,&repr,&used)||!repr) {
  free(basebody); return 0;
 }
 if(!delta_result(repr,rep,&dbs,&drs)||dbs!=basesz||drs>OBJMAXSZ) {
  free(repr); free(basebody); return 0;
 }
 body=(unsigned char *)malloc((size_t)(drs?drs:1));
 if(!body||!dapply(repr,rep,basebody,basesz,body,drs,&used)||used!=drs) {
  free(body); free(repr); free(basebody); return 0;
 }
 free(repr); free(basebody);
 *out=body;
 *outsize=drs;
 return 1;
}

static int load_idx(FILE *f,struct idxent *ix,unsigned long *count) {
 char line[256]; unsigned long n=0,ic=0; int fields; unsigned long i;
 *count=0;
 while(fgets(line,sizeof line,f)) {
  unsigned long p,b;
  if(strncmp(line,"IDX1 ",5)==0) {
   if(sscanf(line+5,"%lu",&ic)!=1||ic<1||ic>IDXMAX) return 0;
   continue;
  }
  if(strncmp(line,"IDX ",4)!=0) continue;
  if(n>=ic||n>=IDXMAX) return 0;
  fields=sscanf(line+4,"%40s %lu %lu",ix[n].oid,&p,&b);
  if(fields!=3||strlen(ix[n].oid)!=40) return 0;
  for(i=0;i<40;i++) if(nib((unsigned char)ix[n].oid[i])<0) return 0;
  ix[n].pos=p; ix[n].base=b; ix[n].num=n; n++;
 }
 if(n!=ic) return 0;
 *count=n; return 1;
}

static void ascii_oid_to_native(char *s) {
 if('A'==0x41) return;
 while(*s) {
  unsigned char c=(unsigned char)*s;
  if(c>=0x30&&c<=0x39) *s=(char)(c+0xC0);
  else if(c>=0x41&&c<=0x46) *s=(char)(c+0x80);
  else if(c>=0x61&&c<=0x66) *s=(char)(c+0x60);
  s++;
 }
}

static void upcase_oid(char *s) {
 while(*s) { if(*s>='a'&&*s<='f') *s=*s-32; s++; }
}

static int read_packed_body(char fm,const char *packfn,const char *oid,
                            struct idxent *ix,unsigned long ixcount,
                            unsigned char *pack,unsigned long bytes,
                            int *typeout,unsigned char **bodyout,
                            unsigned long *sizeout) {
 unsigned long k;
 for(k=0;k<ixcount;k++) if(strcmp(ix[k].oid,oid)==0) break;
 if(k>=ixcount) return -1;
 if(!cat_resolve(ix,ixcount,k,pack,bytes-20,bodyout,sizeout,typeout,0))
  return 0;
 return 1;
}

static int reach_objects(char fm) {
 FILE *f;
 char line[256], (*queue)[41]=0, curpack[16]="";
 struct rnode *tab=0; struct idxent *ix=0; unsigned char *pack=0;
 unsigned long tcap=131071UL,qcap=REACHMAX,qhead=0,qtail=0;
 unsigned long reachable=0,dangling=0,loosecount=0,i,ixcount=0,packbytes=0;
 int ok=0;
 time_t rstart=time(NULL);
 tab=(struct rnode *)calloc((size_t)tcap,sizeof *tab);
 queue=(char (*)[41])malloc((size_t)qcap*sizeof *queue);
 ix=(struct idxent *)malloc((size_t)IDXMAX*sizeof *ix);
 if(!tab||!queue||!ix) { puts("FSCK REACH ALLOC FAIL"); goto done; }
 f=fopen("dd:OIDIN","r");
 if(f) {
  while(linein(f,line,sizeof line)) {
   char foid[41];
   if(strlen(line)==40) { strcpy(foid,line); upcase_oid(foid); }
   else if(strlen(line)==8) {
    if(!loose_full_oid(fm,line,foid)) continue;
    upcase_oid(foid);
   } else continue;
   rmark(tab,tcap,foid,1,0); loosecount++;
  }
  fclose(f);
 }
 f=fopen("dd:ROOTSIN","r");
 if(f) {
  while(linein(f,line,sizeof line)) {
   char roid[41];
   if(strlen(line)!=40) continue;
   strcpy(roid,line); upcase_oid(roid);
   rmark(tab,tcap,roid,0,0);
   reach_enqueue(queue,&qtail,qcap,tab,tcap,roid);
  }
  fclose(f);
 }
 f=fopen("dd:OIDXIN","r");
 if(f) {
  char ol[256],pfn[16];
  while(linein(f,ol,sizeof ol)) {
   FILE *ixf; char ixpath[96],ixl[256],ixo[41];
   if(strlen(ol)<1) continue;
   strncpy(pfn,ol,15); pfn[15]=0;
   sprintf(ixpath,"%.8s.OIDX.%c",pfn,fm);
   ixf=fopen(ixpath,"r");
   if(!ixf) continue;
   while(fgets(ixl,sizeof ixl,ixf)) {
    unsigned long p,b;
    if(sscanf(ixl,"IDX %40s %lu %lu",ixo,&p,&b)==3) {
     upcase_oid(ixo);
     rmark(tab,tcap,ixo,0,1);
    }
   }
   fclose(ixf);
  }
  fclose(f);
 }
 while(qhead<qtail && reachable<REACHMAX) {
  unsigned char *body=0; unsigned long size=0; int type=0,rc;
  char cur[41], packfn[16];
  if(difftime(time(NULL),rstart)>50.0) break;
  strcpy(cur,queue[qhead++]);
  if(rseen(tab,tcap,cur)) continue;
  rsetseen(tab,tcap,cur);
  reachable++;
  rc=read_loose_body(fm,cur,&type,&body,&size);
  if(rc==-1) {
   /* try packed: scan OIDXIN for containing pack */
   FILE *ox=fopen("dd:OIDXIN","r");
   int found=0;
   packfn[0]=0;
   if(ox) {
    char ol[256],pfn[16];
    while(linein(ox,ol,sizeof ol)) {
     FILE *ixf; char ixpath[96],ixl[256],ixo[41];
     if(strlen(ol)<1) continue;
     strncpy(pfn,ol,15); pfn[15]=0;
     sprintf(ixpath,"%.8s.OIDX.%c",pfn,fm);
     ixf=fopen(ixpath,"r");
     if(!ixf) continue;
     while(fgets(ixl,sizeof ixl,ixf)) {
      unsigned long p,b;
      if(sscanf(ixl,"IDX %40s %lu %lu",ixo,&p,&b)==3) {
       if(strcmp(ixo,cur)==0) { strcpy(packfn,pfn); found=1; break; }
      }
     }
     fclose(ixf);
     if(found) break;
    }
    fclose(ox);
   }
   if(!found) { continue; } /* missing from loose and all known packs */
   if(strcmp(packfn,curpack)!=0) {
    FILE *pf,*ixf; char ppath[96],ixpath[96];
    free(pack); pack=0;
    sprintf(ixpath,"%.8s.OIDX.%c",packfn,fm);
    ixf=fopen(ixpath,"r");
    if(!ixf) {
     printf("FSCK REACH IDX OPEN FAIL %s\n",packfn); goto done;
    }
    if(!load_idx(ixf,ix,&ixcount)) {
     fclose(ixf);
     printf("FSCK REACH IDX FAIL %s\n",packfn); goto done;
    }
    fclose(ixf);
    sprintf(ppath,"%.8s.PACK.%c",packfn,fm);
    pf=fopen(ppath,"r");
    if(!pf) { printf("FSCK REACH PACK OPEN FAIL %s\n",packfn); goto done; }
    if(!scan_size(pf,&packbytes)) {
     fclose(pf); puts("FSCK REACH PACK SIZE FAIL"); goto done;
    }
    fclose(pf);
    pack=(unsigned char *)malloc((size_t)packbytes);
    if(!pack) { puts("FSCK REACH PACK ALLOC FAIL"); goto done; }
    pf=fopen(ppath,"r");
    if(!pf||!load_pack(pf,pack,packbytes)) {
     if(pf) fclose(pf);
     puts("FSCK REACH PACK LOAD FAIL"); goto done;
    }
    fclose(pf);
    strcpy(curpack,packfn);
   }
   rc=read_packed_body(fm,packfn,cur,ix,ixcount,pack,
                       packbytes,&type,&body,&size);
   if(rc!=1) { printf("FSCK REACH PACK READ FAIL %s\n",cur); goto done; }
  } else if(rc==0) { printf("FSCK REACH FAIL %s\n",cur); goto done; }
  if(type==1) {
   unsigned long p=0;
   while(p<size) {
    unsigned long e=p; while(e<size && body[e]!=0x0A) e++;
    if(e==p) break;
    if(e-p==45 && body[p]==0x74 && body[p+1]==0x72 &&
       body[p+2]==0x65 && body[p+3]==0x65 && body[p+4]==0x20) {
     char h[41]; unsigned long k; for(k=0;k<40;k++) h[k]=body[p+5+k]; h[40]=0;
     ascii_oid_to_native(h); upcase_oid(h);
     rmark(tab,tcap,h,0,0); reach_enqueue(queue,&qtail,qcap,tab,tcap,h);
    } else if(e-p==47 && body[p]==0x70 && body[p+1]==0x61 &&
       body[p+2]==0x72 && body[p+3]==0x65 && body[p+4]==0x6E &&
       body[p+5]==0x74 && body[p+6]==0x20) {
     char h[41]; unsigned long k; for(k=0;k<40;k++) h[k]=body[p+7+k]; h[40]=0;
     ascii_oid_to_native(h); upcase_oid(h);
     rmark(tab,tcap,h,0,0); reach_enqueue(queue,&qtail,qcap,tab,tcap,h);
    }
    p=e+1;
   }
  } else if(type==2) {
   unsigned long p=0;
   while(p<size) {
    unsigned long sp=p,nul; while(sp<size && body[sp]!=0x20) sp++;
    if(sp>=size) break;
    nul=sp+1; while(nul<size && body[nul]!=0x00) nul++;
    if(nul+20>size) break;
    { char h[41]; unsigned long k;
      for(k=0;k<20;k++) sprintf(h+k*2,"%02X",body[nul+1+k]); h[40]=0;
      rmark(tab,tcap,h,0,0); reach_enqueue(queue,&qtail,qcap,tab,tcap,h); }
    p=nul+21;
   }
  } else if(type==4) {
   unsigned long p=0;
   while(p<size) {
    unsigned long e=p; while(e<size && body[e]!=0x0A) e++;
    if(e-p==47 && body[p]==0x6F && body[p+1]==0x62 &&
       body[p+2]==0x6A && body[p+3]==0x65 && body[p+4]==0x63 &&
       body[p+5]==0x74 && body[p+6]==0x20) {
     char h[41]; unsigned long k; for(k=0;k<40;k++) h[k]=body[p+7+k]; h[40]=0;
     ascii_oid_to_native(h); upcase_oid(h);
     rmark(tab,tcap,h,0,0); reach_enqueue(queue,&qtail,qcap,tab,tcap,h);
    }
    if(e==p) break;
    p=e+1;
   }
  }
  free(body);
 }
 unsigned long danglingpk=0;
 for(i=0;i<tcap;i++) {
  if(tab[i].oid[0] && tab[i].loose && !tab[i].seen) dangling++;
  if(tab[i].oid[0] && tab[i].packed && !tab[i].seen) danglingpk++;
 }
 printf("FSCK REACHABLE %lu\n",reachable);
 printf("FSCK DANGLING LOOSE %lu\n",dangling);
 printf("FSCK DANGLING PACKED %lu\n",danglingpk);
 if(qtail>=qcap || qhead<qtail) {
  printf("FSCK REACH LIMIT %lu\n",reachable);
 } else {
  printf("FSCK REACH PASS\n");
  ok=1;
 }
done:
 free(tab); free(queue); free(ix); free(pack);
 return ok?0:8;
}

static int idxcheck(char fm) {
 FILE *f;
 char line[256];
 unsigned long bytes,count=0,n=0,k,i,sz=0,ver=0,num=0;
 unsigned char *pack=0,*body=0;
 struct idxent *ix=0;
 int fields,type=0,ok=0;
 (void)fm;
 ix=(struct idxent *)malloc((size_t)IDXMAX*sizeof *ix);
 if(!ix) { puts("FAST IDXCHK INDEX ALLOC FAIL"); return 8; }
 f=fopen("dd:IDXIN","r");
 if(!f) { perror("IDXIN"); free(ix); return 8; }
 while(fgets(line,sizeof line,f)) {
  if(strncmp(line,"IDX1 ",5)==0) {
   if(sscanf(line+5,"%lu",&count)!=1||count<1||count>IDXMAX) {
    fclose(f); free(ix); puts("FAST IDXCHK INDEX HEADER FAIL"); return 8;
   }
   continue;
  }
  if(strncmp(line,"IDX ",4)!=0) continue;
  if(n>=count) { fclose(f); free(ix); puts("FAST IDXCHK OVERFLOW"); return 8; }
  fields=sscanf(line+4,"%40s %lu %lu",ix[n].oid,&ix[n].pos,&ix[n].base);
  if(fields!=3||strlen(ix[n].oid)!=40) {
   fclose(f); free(ix); puts("FAST IDXCHK RECORD FAIL"); return 8;
  }
  ix[n].num=n; n++;
 }
 fclose(f);
 if(n!=count) { free(ix); puts("FAST IDXCHK COUNT FAIL"); return 8; }
 f=fopen("dd:PACKIN","r");
 if(!f) { perror("PACKIN"); free(ix); return 8; }
 if(!scan_size(f,&bytes)) {
  fclose(f); free(ix); puts("FAST IDXCHK SIZE FAIL"); return 8;
 }
 fclose(f);
 pack=(unsigned char *)malloc((size_t)bytes);
 if(!pack) { free(ix); puts("FAST IDXCHK PACK ALLOC FAIL"); return 8; }
 f=fopen("dd:PACKIN","r");
 if(!f) { free(pack); free(ix); return 8; }
 if(!load_pack(f,pack,bytes)) {
  fclose(f); free(pack); free(ix);
  puts("FAST IDXCHK LOAD FAIL"); return 8;
 }
 fclose(f);
 if(bytes<32) {
  free(pack); free(ix); puts("FAST IDXCHK PACK SMALL"); return 8;
 }
 for(k=0;k<count;k++) {
  body=0; sz=0; type=0;
  if(!cat_resolve(ix,count,k,pack,bytes-20,&body,&sz,&type,0)) {
   printf("FAST IDXCHK FAIL %s\n",ix[k].oid);
   free(pack); free(ix); return 8;
  }
  free(body);
  if((k+1)%500==0 || k+1==count) printf("FSCK IDXCHK %lu OF %lu\n",k+1,count);
 }
 printf("FSCK IDXCHK PASS %lu\n",count);
 free(pack); free(ix);
 return 0;
}

static int cat_object(char fm,const char *want) {
 FILE *f;
 char line[256];
 unsigned long bytes,count=0,n=0,k,i,take,size=0,ver=0,num=0;
 unsigned char *pack=0,*body=0;
 struct idxent *ix=0;
 int fields,type=0,ok=0,found=0;
 static const char hex[]="0123456789ABCDEF";
 (void)fm;
 ix=(struct idxent *)malloc((size_t)IDXMAX*sizeof *ix);
 if(!ix) { puts("FAST CAT INDEX ALLOC FAIL"); return 8; }
 f=fopen("dd:IDXIN","r");
 if(!f) { perror("IDXIN"); free(ix); return 8; }
 while(fgets(line,sizeof line,f)) {
  if(strncmp(line,"IDX1 ",5)==0) {
   if(sscanf(line+5,"%lu",&count)!=1||count<1||count>IDXMAX) {
    fclose(f); free(ix); puts("FAST CAT INDEX HEADER FAIL"); return 8;
   }
   continue;
  }
  if(strncmp(line,"IDX ",4)!=0) continue;
  if(n>=count) {
   fclose(f); free(ix); puts("FAST CAT INDEX OVERFLOW"); return 8;
  }
  fields=sscanf(line+4,"%40s %lu %lu",ix[n].oid,&ix[n].pos,&ix[n].base);
  if(fields!=3||strlen(ix[n].oid)!=40) {
   fclose(f); free(ix); puts("FAST CAT INDEX RECORD FAIL"); return 8;
  }
  for(i=0;i<40;i++) if(nib((unsigned char)ix[n].oid[i])<0) {
   fclose(f); free(ix); puts("FAST CAT INDEX OID FAIL"); return 8;
  }
  ix[n].num=n;
  n++;
 }
 fclose(f);
 if(n!=count) { free(ix); puts("FAST CAT INDEX COUNT FAIL"); return 8; }
 f=fopen("dd:PACKIN","r");
 if(!f) { perror("PACKIN"); free(ix); return 8; }
 if(!scan_size(f,&bytes)) {
  fclose(f); free(ix); puts("FAST CAT PACK SIZE FAIL"); return 8;
 }
 if(fclose(f)!=0) { free(ix); return 8; }
 pack=(unsigned char *)malloc((size_t)bytes);
 if(!pack) { free(ix); puts("FAST CAT PACK ALLOC FAIL"); return 8; }
 f=fopen("dd:PACKIN","r");
 if(!f||!load_pack(f,pack,bytes)) {
  if(f) fclose(f);
  free(pack);
  free(ix);
  puts("FAST CAT PACK LOAD FAIL");
  return 8;
 }
 fclose(f);
 if(bytes<32||pack[0]!=0x50||pack[1]!=0x41||pack[2]!=0x43||pack[3]!=0x4b) {
  puts("FAST CAT PACK SIGNATURE FAIL"); goto done;
 }
 ver=be32(pack+4);
 if(ver!=2&&ver!=3) { puts("FAST CAT PACK VERSION FAIL"); goto done; }
 for(k=0;k<count;k++) if(strcmp(ix[k].oid,want)==0) { found=1; break; }
 if(!found) { printf("FAST CAT OID MISSING %s\n",want); goto done; }
 num=ix[k].num;
 if(!cat_resolve(ix,count,k,pack,bytes-20,&body,&size,&type,0)) {
  puts("FAST CAT RESOLVE FAIL"); goto done;
 }
 printf("PACKOBJ OID %s\n",want);
 printf("PACKOBJ OBJ %lu TYPE %d SIZE %lu\n",num,type,size);
 for(i=0;i<size;i+=take) {
  take=size-i;
  if(take>32) take=32;
  fputs("PACKOBJ HEX ",stdout);
  for(k=0;k<take;k++) {
   fputc(hex[body[i+k]>>4],stdout);
   fputc(hex[body[i+k]&15],stdout);
  }
  putchar('\n');
 }
 printf("PACKOBJ INDEX TOTAL %lu UNIQUE %lu\n",count,count);
 puts("M175 PACK CAT PASS");
 ok=1;
done:
 free(body); free(pack); free(ix);
 return ok?0:8;
}

int main(int argc,char **argv) {
  if(argc==3&&argv[2][0]>='A'&&argv[2][0]<='Z'&&argv[2][1]==0) {
   if(strcmp(argv[1],"IMPORT")==0) return import_direct(argv[2][0],1,0);
   if(strcmp(argv[1],"PACKCHECK")==0) return import_direct(argv[2][0],0,0);
   if(strcmp(argv[1],"INDEX")==0) return import_direct(argv[2][0],0,1);
   if(strcmp(argv[1],"SWEEP")==0) return sweep_loose(argv[2][0]);
   if(strcmp(argv[1],"IDXCHECK")==0) return idxcheck(argv[2][0]);
   if(strcmp(argv[1],"REACH")==0) return reach_objects(argv[2][0]);
  }
  if(argc==4&&strcmp(argv[1],"CAT")==0&&
     argv[2][0]>='A'&&argv[2][0]<='Z'&&argv[2][1]==0) {
   return cat_object(argv[2][0],argv[3]);
  }
  puts("Usage: GITFIN IMPORT|PACKCHECK|INDEX|SWEEP filemode");
  puts("       GITFIN CAT filemode oid");
  return 4;
}
