/* M316: native first-checkout tree walker and CMS workfile writer. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

#define MAXFILES 4096
#define MAXPATH 512
#define MAXDEPTH 32
#define MAXBLOB (16UL*1024UL*1024UL)
#define FRAMEASCII 65500

struct item {
  char fn[9];
  char ft[9];
  char fm;
  int lf;
  char oid[41];
  char path[MAXPATH+1];
  char pathhex[MAXPATH*2+1];
};

static struct item items[MAXFILES];
static int itemcount;
static char objectfm;
static char workfm;

static const unsigned char ebcdic[95]={
  0x40,0x5A,0x7F,0x7B,0x5B,0x6C,0x50,0x7D,
  0x4D,0x5D,0x5C,0x4E,0x6B,0x60,0x4B,0x61,
  0xF0,0xF1,0xF2,0xF3,0xF4,0xF5,0xF6,0xF7,
  0xF8,0xF9,0x7A,0x5E,0x4C,0x7E,0x6E,0x6F,
  0x7C,0xC1,0xC2,0xC3,0xC4,0xC5,0xC6,0xC7,
  0xC8,0xC9,0xD1,0xD2,0xD3,0xD4,0xD5,0xD6,
  0xD7,0xD8,0xD9,0xE2,0xE3,0xE4,0xE5,0xE6,
  0xE7,0xE8,0xE9,0xAD,0xE0,0xBD,0x5F,0x6D,
  0x79,0x81,0x82,0x83,0x84,0x85,0x86,0x87,
  0x88,0x89,0x91,0x92,0x93,0x94,0x95,0x96,
  0x97,0x98,0x99,0xA2,0xA3,0xA4,0xA5,0xA6,
  0xA7,0xA8,0xA9,0xC0,0x4F,0xD0,0xA1,
};

static int hexval(int c) {
  if(c>='0'&&c<='9') return c-'0';
  if(c>='A'&&c<='F') return c-'A'+10;
  if(c>='a'&&c<='f') return c-'a'+10;
  return -1;
}

static void oidhex(const unsigned char *oid,char out[41]) {
  static const char h[]="0123456789ABCDEF";
  int i;
  for(i=0;i<20;i++) {
    out[i*2]=h[oid[i]>>4];
    out[i*2+1]=h[oid[i]&15];
  }
  out[40]=0;
}

static int object_path(char *path,size_t cap,const char *oid,char fm) {
  size_t n=0;
#ifdef GITWCHK_HOST
  const char *dir=getenv("GITWCHK_HOST_DIR");
  if(!dir||!*dir) dir=".";
  n=strlen(dir)+1;
  if(n+17>=cap) return 0;
  strcpy(path,dir); strcat(path,"/");
#else
  if(17>=cap) return 0;
  path[0]=0;
#endif
  strncat(path,oid,8); strcat(path,".GITOBJ.");
  n=strlen(path); path[n]=fm; path[n+1]=0;
  return 1;
}

static int work_path(char *path,size_t cap,const char *fn,
                     const char *ft,char fm) {
  size_t n=strlen(fn)+1+strlen(ft)+1+1;
  if(n+1>cap) return 0;
  strcpy(path,fn); strcat(path,"."); strcat(path,ft); strcat(path,".");
  n=strlen(path); path[n]=fm; path[n+1]=0;
  return 1;
}

static int map_path(char *path,size_t cap,char fm) {
  const char *name="GITWORK.REPO.";
  size_t n=strlen(name);
  if(n+2>cap) return 0;
  strcpy(path,name); path[n]=fm; path[n+1]=0;
  return 1;
}

static void synthetic_name(char fn[9],int number) {
  int i;
  fn[0]='W'; fn[1]='T';
  for(i=7;i>=2;i--) { fn[i]=(char)('0'+number%10); number/=10; }
  fn[8]=0;
}

static int readline(FILE *f,char *line,int cap) {
  int n;
  if(!fgets(line,cap,f)) return 0;
  n=(int)strlen(line);
  if(n==cap-1&&line[n-1]!='\n') return 0;
  while(n>0&&(line[n-1]=='\n'||line[n-1]=='\r'||
              line[n-1]==' ')) line[--n]=0;
  return 1;
}

static int load_loose(const char *oid,int wanttype,
                      unsigned char **body,unsigned long *size) {
  char path[512],line[8192],got[41],typeword[16],extra;
  FILE *f;
  unsigned long n=0,k=0,take;
  int fields,type,hi,lo;
  unsigned char *p;
  if(!object_path(path,sizeof path,oid,objectfm)) return 0;
  f=fopen(path,"r");
  if(!f) return 0;
  if(!readline(f,line,sizeof line)) goto bad;
  fields=sscanf(line,"OID %40s %c",got,&extra);
  if(fields!=1||strcmp(got,oid)!=0) goto bad;
  if(!readline(f,line,sizeof line)) goto bad;
  fields=sscanf(line,"TYPE %15s %c",typeword,&extra);
  if(fields!=1) goto bad;
  if(strcmp(typeword,"COMMIT")==0) type=1;
  else if(strcmp(typeword,"TREE")==0) type=2;
  else if(strcmp(typeword,"BLOB")==0) type=3;
  else if(strcmp(typeword,"TAG")==0) type=4;
  else goto bad;
  if(type!=wanttype) goto bad;
  if(!readline(f,line,sizeof line)) goto bad;
  fields=sscanf(line,"SIZE %lu %c",&n,&extra);
  if(fields!=1||n>MAXBLOB) goto bad;
  p=(unsigned char *)malloc((size_t)(n?n:1));
  if(!p) goto bad;
  while(k<n) {
    if(!readline(f,line,sizeof line)||strncmp(line,"DATA ",5)!=0) {
      free(p); goto bad;
    }
    take=(unsigned long)strlen(line+5)/2;
    if(take==0||strlen(line+5)%2||take>n-k) { free(p); goto bad; }
    {
      unsigned long m;
      for(m=0;m<take;m++) {
        hi=hexval(line[5+m*2]); lo=hexval(line[6+m*2]);
        if(hi<0||lo<0) { free(p); goto bad; }
        p[k+m]=(unsigned char)((hi<<4)|lo);
      }
    }
    k+=take;
  }
  if(fgetc(f)!=EOF||ferror(f)) { free(p); goto bad; }
  if(fclose(f)!=0) { free(p); return 0; }
  *body=p; *size=n; return 1;
bad:
  fclose(f); return 0;
}

static int validcms(const char *s) {
  while(*s) {
    unsigned char c=(unsigned char)*s;
    if(!((c>=0x41&&c<=0x5A)||(c>=0x61&&c<=0x7A)||
         (c>=0x30&&c<=0x39))&&c!='@'&&c!='$'&&c!='#') return 0;
    s++;
  }
  return 1;
}

static void cms_text(char *s) {
#ifndef GITWCHK_HOST
  unsigned char *p=(unsigned char *)s;
  while(*p) {
    if(*p==9) *p=0x05;
    else if(*p>=32&&*p<=126) *p=ebcdic[*p-32];
    p++;
  }
#else
  (void)s;
#endif
}

static int reserved(const char *fn) {
  char text[17];
  strcpy(text,fn); cms_text(text);
  return strncmp(text,"GIT",3)==0||strcmp(text,"ACLEAN")==0||
         strcmp(text,"CMSCLNK")==0||strcmp(text,"CONV80")==0||
         strcmp(text,"M274F5")==0||strcmp(text,"MKEMPTY")==0;
}

static void allocate_name(const char *path,char fn[9],char ft[9]) {
  const char *base=path+strlen(path);
  char up[17],*dot;
  int i;
  while(base>path&&base[-1]!=0x2F) base--;
  if(strlen(base)>16||!*base) goto synthetic;
  for(i=0;base[i];i++) {
    up[i]=(base[i]>=0x61&&base[i]<=0x7A)?
          (char)(base[i]-32):base[i];
  }
  up[i]=0;
  dot=strchr(up,0x2E);
  if(dot) {
    if(dot==up||dot[1]==0||strchr(dot+1,'.')) goto synthetic;
    *dot=0;
    if(strlen(up)>8||strlen(dot+1)>8) goto synthetic;
    if(!validcms(up)||!validcms(dot+1)||reserved(up)) goto synthetic;
    strcpy(fn,up); strcpy(ft,dot+1);
    cms_text(fn); cms_text(ft); return;
  }
  if(!validcms(up)||reserved(up)) goto synthetic;
  strcpy(fn,up); strcpy(ft,"TEXT");
  cms_text(fn); cms_text(ft); return;
synthetic:
  synthetic_name(fn,itemcount+1);
  strcpy(ft,"GITF");
}

static int write_record(FILE *f,const unsigned char *data,unsigned long n) {
  return fwrite(data,1,(size_t)n,f)==(size_t)n&&fputc('\n',f)!=EOF;
}

static int text_line(const unsigned char *p,unsigned long n) {
  unsigned long i;
  if(n>80) return 0;
  if(n&&p[n-1]==0x20) return 0;
  for(i=0;i<n;i++) if(p[i]!=9&&(p[i]<32||p[i]>126)) return 0;
  return 1;
}

static int write_blob(const char *oid,const char *fn,const char *ft,int *lf) {
  unsigned char *body=0,chunk[FRAMEASCII];
  unsigned long size=0,pos=0,start,len,take;
  char path[512];
  FILE *out;
  int framed=0;
  if(!load_loose(oid,3,&body,&size)) return 0;
  while(pos<size) {
    start=pos;
    while(pos<size&&body[pos]!=0x0A) pos++;
    len=pos-start;
    if(!text_line(body+start,len)) framed=1;
    if(pos<size) pos++;
  }
  if(!work_path(path,sizeof path,fn,ft,workfm)) { free(body); return 0; }
  out=fopen(path,"w");
  if(!out) { free(body); return 0; }
  if(!framed) {
    pos=0;
    while(pos<size) {
      unsigned long i;
      start=pos;
      while(pos<size&&body[pos]!=0x0A) pos++;
      len=pos-start;
      for(i=0;i<len;i++)
        chunk[i]=body[start+i]==9?0x05:ebcdic[body[start+i]-32];
      if(!write_record(out,chunk,len)) goto bad;
      if(pos<size) pos++;
    }
  } else {
    pos=0;
    while(pos<size) {
      unsigned long done=0;
      start=pos;
      while(pos<size&&body[pos]!=0x0A) pos++;
      len=pos-start;
      while(done<len) {
        take=len-done;
        if(take>FRAMEASCII) take=FRAMEASCII;
        chunk[0]=(unsigned char)(done?1:0);
        memcpy(chunk+1,body+start+done,(size_t)take);
        if(!write_record(out,chunk,take+1)) goto bad;
        done+=take;
      }
      if(len==0&&!write_record(out,(const unsigned char *)"\0",1)) goto bad;
      if(pos<size) pos++;
    }
  }
  if(fclose(out)!=0) { free(body); remove(path); return 0; }
  *lf=size&&body[size-1]==0x0A;
  free(body);
  return 1;
bad:
  fclose(out); remove(path); free(body); return 0;
}

static int materialize(const char *oid,const char *path) {
  struct item *it;
  char fn[9],ft[9],workpath[512];
  int i,lf;
  if(itemcount>=MAXFILES) return 0;
  allocate_name(path,fn,ft);
  for(i=0;i<itemcount;i++)
    if(strcmp(items[i].fn,fn)==0&&strcmp(items[i].ft,ft)==0) break;
  if(i<itemcount) {
    synthetic_name(fn,itemcount+1);
    strcpy(ft,"GITF");
    for(i=0;i<itemcount;i++)
      if(strcmp(items[i].fn,fn)==0&&strcmp(items[i].ft,ft)==0) return 0;
  }
  if(!work_path(workpath,sizeof workpath,fn,ft,workfm)) return 0;
  {
    FILE *probe=fopen(workpath,"r");
    if(probe) { fclose(probe); return 0; }
  }
  if(!write_blob(oid,fn,ft,&lf)) return 0;
  it=&items[itemcount++];
  strcpy(it->fn,fn); strcpy(it->ft,ft); it->fm=workfm; it->lf=lf;
  strcpy(it->oid,oid); strcpy(it->path,path);
  {
    static const char h[]="0123456789ABCDEF";
    for(i=0;path[i];i++) {
      unsigned char c=(unsigned char)path[i];
      it->pathhex[i*2]=h[c>>4];
      it->pathhex[i*2+1]=h[c&15];
    }
    it->pathhex[i*2]=0;
  }
  {
    char display[MAXPATH+1];
    strcpy(display,path); cms_text(display);
    printf("CHECKED OUT %s AS %s %s %c\n",display,fn,ft,workfm);
  }
  printf("WORKTREE OID %s FINAL-LF %d\n",oid,lf);
  return 1;
}

static int walk_tree(const char *oid,const char *prefix,int depth) {
  unsigned char *body=0;
  unsigned long size=0,pos=0;
  char child[41],path[MAXPATH+1];
  if(depth>MAXDEPTH) return 0;
  if(!load_loose(oid,2,&body,&size)) return 0;
  while(pos<size) {
    unsigned long namestart,namelen;
    char mode[16];
    int mlen=0,isdir,isfile,mi;
    unsigned long modeval=0;
    while(pos<size&&body[pos]!=0x20) {
      if(mlen>=15) { free(body); return 0; }
      mode[mlen++]=(char)body[pos++];
    }
    mode[mlen]=0;
    if(pos>=size) { free(body); return 0; }
    pos++; namestart=pos;
    while(pos<size&&body[pos]!=0) pos++;
    if(pos>=size) { free(body); return 0; }
    namelen=pos-namestart; pos++;
    if(namelen==0||namelen>255||size-pos<20) { free(body); return 0; }
    if(strlen(prefix)+namelen+2>MAXPATH) { free(body); return 0; }
    memcpy(path,prefix,strlen(prefix));
    memcpy(path+strlen(prefix),body+namestart,(size_t)namelen);
    path[strlen(prefix)+namelen]=0;
    {
      unsigned char raw[20]; int i;
      for(i=0;i<20;i++) raw[i]=body[pos+i];
      oidhex(raw,child);
    }
    pos+=20;
    for(mi=0;mi<mlen;mi++) modeval=modeval*10+(unsigned long)(mode[mi]-0x30);
    isdir=modeval==40000;
    isfile=modeval==100644||modeval==100755;
    if(!isdir&&!isfile) { free(body); return 0; }
    if(isdir) {
      {
        size_t plen=strlen(path);
        path[plen]=0x2F; path[plen+1]=0;
      }
      if(!walk_tree(child,path,depth+1)) { free(body); return 0; }
    } else if(!materialize(child,path)) { free(body); return 0; }
  }
  free(body); return 1;
}

static int write_map(void) {
  char path[512];
  FILE *f;
  int i;
  if(!map_path(path,sizeof path,objectfm)) return 0;
  f=fopen(path,"w");
  if(!f) return 0;
  fprintf(f,"WORK1 %d\n",itemcount);
  for(i=0;i<itemcount;i++) {
    fprintf(f,"ENTRY %d %s %s %c %d\n",i+1,items[i].fn,
            items[i].ft,items[i].fm,items[i].lf);
    fprintf(f,"BASE %d %s\n",i+1,items[i].oid);
    fprintf(f,"STAGE %d %s\n",i+1,items[i].oid);
    fprintf(f,"PATH %d %s\n",i+1,items[i].pathhex);
    fprintf(f,"END %d\n",i+1);
  }
  fprintf(f,"WORKEND %d\n",itemcount);
  if(fclose(f)!=0) { remove(path); return 0; }
  return 1;
}

static void cleanup_files(void) {
  int i;
  char path[512];
  for(i=itemcount-1;i>=0;i--) {
    if(work_path(path,sizeof path,items[i].fn,items[i].ft,workfm))
      remove(path);
  }
}

int main(int argc,char **argv) {
  if(argc!=4||strlen(argv[2])!=1||strlen(argv[3])!=1||
     !isalpha((unsigned char)argv[2][0])||
     !isalpha((unsigned char)argv[3][0])) {
    puts("Usage: GITWCHK tree-oid object-filemode work-filemode");
    return 4;
  }
  objectfm=(char)toupper((unsigned char)argv[2][0]);
  workfm=(char)toupper((unsigned char)argv[3][0]);
  if(objectfm=='D'||objectfm=='S'||workfm=='D'||workfm=='S') return 4;
  if(strlen(argv[1])!=40) return 4;
  for(argc=0;argv[1][argc];argc++) {
    if(hexval(argv[1][argc])<0) return 4;
    argv[1][argc]=(char)toupper((unsigned char)argv[1][argc]);
  }
  if(!walk_tree(argv[1],"",0)) {
    cleanup_files(); puts("GITWCHK: tree checkout failed"); return 8;
  }
  if(!write_map()) {
    cleanup_files(); puts("GITWCHK: map write failed"); return 8;
  }
  printf("CHECKED OUT TREE FILES %d\n",itemcount);
  return 0;
}
