"""Generate actual kernel body and production header functions in a no-device fixture."""
from pathlib import Path
import hashlib, os, subprocess
D=Path(__file__).resolve().parent
V2=D.parent/'C38.2_voxel_fix_20261130_080100_v2'
O=D/'compile_checked'
O.mkdir()
C=D.parent/'R21.4a_T15_second_layer_WM/continuation8b_20261119_0026/local_clang'
clang=C/'usr/bin/clang-14'
env={**os.environ,'LD_LIBRARY_PATH':f'{C}/usr/lib/llvm-14/lib:{C}/usr/lib/x86_64-linux-gnu'}

def go(cmd,log,**kw):
    p=subprocess.run(cmd,check=False,capture_output=True,**kw)
    with log.open('ab') as f:
        f.write((' '.join(map(str,cmd))+f'\nexit={p.returncode}\n').encode()+p.stderr)
    if p.returncode: print(log.name,'FAIL',flush=True)
    return p

def segment(text,a,b):
    assert text.count(a)==1 and text.count(b)==1
    return text[text.index(a):text.index(b)]

prefix='''#include "defines.hpp"
#include "utilities.hpp"
string opencl_c_container();
string get_opencl_c_code();
struct LBM_Domain {
 uint Nx=32,Ny=24,Nz=20,Dx=1,Dy=1,Dz=1;
 int Ox=0,Oy=0,Oz=0;
 ulong get_N() const {return (ulong)Nx*Ny*Nz;}
 uint get_Nx()const{return Nx;} uint get_Ny()const{return Ny;} uint get_Nz()const{return Nz;}
 float get_tau() const {return .53f;}
 float alpha=.1f, beta=.01f, T_avg=1.f;
 float coriolis_Omegax_lbmu=0,coriolis_Omegay_lbmu=0,coriolis_Omegaz_lbmu=0,coriolis_f_lbmu=0;
 int buffer_downstream_face_id=0; bool buffer_nudging_active=false, top_sponge_active=false;
 uint buffer_n_cells=32,sponge_n_cells=32;
 int buffer_nudge_vertical=1,sponge_ref_mode=1;
 float buffer_inv_tau_lbmu=.05f,sponge_inv_tau_lbmu=.05f;
 string device_defines()const;
 struct Graphics {
  const LBM_Domain* lbm;
  struct {uint width=GRAPHICS_FRAME_WIDTH,height=GRAPHICS_FRAME_HEIGHT;} camera;
  string device_defines()const;
 } graphics{this};
 string full_opencl_c_code()const;
};
'''
main='''int main(int argc,char** argv){
 if(argc==1){std::cout<<opencl_c_container();return 0;}
 LBM_Domain d;
 d.buffer_nudging_active=d.top_sponge_active=std::string(argv[1])=="sponge";
 std::cout<<"#define cl_workgroup_size 64u\\n"<<d.full_opencl_c_code();
}
'''

def run():
    ok=True; generated={}
    go([str(clang),'--version'],O/'toolchain.log',env=env)
    for version,root in [('v2',V2),('v3',D)]:
        src=root/'FluidX3D/src'; lbm=(src/'lbm.cpp').read_text()
        em=O/f'emit_{version}.cpp'
        body=lbm[lbm.index('string LBM_Domain::device_defines() const'):]
        end=body.index('\n}',body.index('string LBM_Domain::full_opencl_c_code() const'))+2
        graphics=segment(lbm,'string LBM_Domain::Graphics::device_defines() const','\n#endif // GRAPHICS\n\n\n\nvector<Device_Info>')
        constants=segment(lbm,'#if defined(D2Q9)\nconst uint velocity_set','\nnamespace {')
        em.write_text(prefix+constants+body[:end]+'\n#ifdef GRAPHICS\n'+graphics+'\n#endif\n'+main+'#include "kernel.cpp"\n')
        for closed,flat in [(0,0),(0,1),(1,0),(1,1)]:
            tag=f'{version}_closed{closed}_flat{flat}'; log=O/f'{tag}.log'
            defs=(['-DLUW_CLOSED_SOLID_VOXEL'] if closed else [])+(['-DLUW_CASEC_KEEP_FLAT_FILL'] if flat else [])
            cc=['g++','-std=c++17','-pthread',f'-I{src}',f'-I{src}/OpenCL/include',*defs]
            p=go(cc+['-fsyntax-only',str(src/'setup.cpp'),str(src/'lbm.cpp'),str(src/'kernel.cpp')],log)
            ok=ok and p.returncode==0
            binary=O/f'emit_{tag}'
            p=go(cc+[str(em),'-o',str(binary)],log)
            if p.returncode:ok=False;continue
            for variant in ('raw','plain','sponge'):
                p=go([str(binary)]+([] if variant=='raw' else [variant]),log)
                if p.returncode:ok=False;continue
                name=f'{tag}_{variant}.cl'; text=p.stdout;(O/name).write_bytes(text)
                sha=hashlib.sha256(text).hexdigest(); generated[version,closed,flat,variant]=sha
                with log.open('a') as f:f.write(f'{name} sha256={sha}\n')
                if variant=='raw':continue
                cmd=[str(clang),'-x','cl','-cl-std=CL1.2','-fsyntax-only','-cl-finite-math-only','-cl-no-signed-zeros','-cl-mad-enable',str(O/name)]
                p=go(cmd,log,env=env);ok=ok and p.returncode==0
    for variant in ('raw','plain','sponge'):
        hashes={v for k,v in generated.items() if k[-1]==variant}
        same=len(hashes)==1 and sum(k[-1]==variant for k in generated)==8;ok=ok and same
        print(variant,'byte-identical',same,sorted(hashes),flush=True)
    return 0 if ok else 1

if __name__=='__main__':raise SystemExit(run())
