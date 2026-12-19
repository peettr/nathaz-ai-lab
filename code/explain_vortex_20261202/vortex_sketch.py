import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch, Arc
from mpl_toolkits.mplot3d import Axes3D  # noqa
plt.rcParams["font.sans-serif"]=["Microsoft YaHei","DengXian","WenQuanYi Zen Hei Mono"]
plt.rcParams["axes.unicode_minus"]=False
RED,BLUE,GRAY="#c0392b","#2c6fbb","#555555"

fig=plt.figure(figsize=(16,10.5))

# ---- (a) top view: shear layers + Karman vortices
ax=fig.add_subplot(2,3,1)
ax.add_patch(Rectangle((-0.5,-0.5),1,1,color=GRAY))
x=np.linspace(0.5,1.6,50)
ax.plot(x,0.5+0.25*np.sin((x-0.5)*2.5),color="k",lw=1.5)
ax.plot(x,-0.5-0.25*np.sin((x-0.5)*2.5),color="k",lw=1.5)
ax.annotate("剪切层\n(从尖角分离的薄涡层)",xy=(1.0,0.72),xytext=(1.6,1.25),fontsize=10,arrowprops=dict(arrowstyle="->"))
def swirl(ax,cx,cy,r,sense,col):
    th=np.linspace(0,1.7*np.pi,80)*sense
    for k,rr in enumerate([r,0.6*r,0.3*r]):
        ax.plot(cx+rr*np.cos(th),cy+rr*np.sin(th),color=col,lw=1.6)
    ax.annotate("",xy=(cx+r*np.cos(th[-1]),cy+r*np.sin(th[-1])),xytext=(cx+r*np.cos(th[-5]),cy+r*np.sin(th[-5])),arrowprops=dict(arrowstyle="->",color=col,lw=1.6))
for i,cx in enumerate([2.1,3.4,4.7,6.0]):
    up=(i%2==0); swirl(ax,cx,0.35 if up else -0.35,0.42,-1 if up else 1,BLUE if up else RED)
ax.annotate("",xy=(-0.6,0),xytext=(-1.6,0),arrowprops=dict(arrowstyle="-|>",lw=2))
ax.text(-1.6,0.12,"来流",fontsize=10)
ax.text(3.0,-1.35,"卡门涡：上下交替脱落，旋向相反",fontsize=10,ha="center")
ax.set_xlim(-1.8,6.8);ax.set_ylim(-1.6,2.0);ax.set_aspect("equal");ax.axis("off")
ax.set_title("(a) 俯视：剪切层卷起成卡门涡\n涡轴垂直纸面＝沿展向（柱子长度方向）",fontsize=11)

def box3d(ax,x0,x1,y0,y1,z0,z1):
    for xs,ys in [((x0,x1),(y0,y0)),((x0,x1),(y1,y1)),((x0,x0),(y0,y1)),((x1,x1),(y0,y1))]:
        for z in (z0,z1): ax.plot(xs,ys,[z,z],color=GRAY,lw=1.2)
    for x_ in (x0,x1):
        for y_ in (y0,y1): ax.plot([x_,x_],[y_,y_],[z0,z1],color=GRAY,lw=1.2)
def prep3d(ax,t):
    ax.set_title(t,fontsize=11); ax.set_xlabel("x 顺流");ax.set_ylabel("y 横向");ax.set_zlabel("z 展向")
    ax.set_xticks([]);ax.set_yticks([]);ax.set_zticks([])

# ---- (b) Karman rollers in 3D
ax=fig.add_subplot(2,3,2,projection="3d")
box3d(ax,-0.5,0.5,-0.5,0.5,0,4)
z=np.linspace(0,4,40)
for i,cx in enumerate([1.6,2.9,4.2,5.5]):
    up=(i%2==0)
    ax.plot(cx+0.05*np.sin(1.5*z),(0.35 if up else -0.35)+0*z,z,color=BLUE if up else RED,lw=9,solid_capstyle="round")
prep3d(ax,"(b) 立体：卡门涡是沿展向的长涡管\n（\"二维\"的大涡，尺度约 1D）")
ax.view_init(30,-110)

# ---- (c) rib vortices
ax=fig.add_subplot(2,3,3,projection="3d")
box3d(ax,-0.5,0.5,-0.5,0.5,0,4)
rollers=[(1.6,0.35),(3.2,-0.35)]
for i,(cx,cy) in enumerate(rollers):
    ax.plot(cx+0*z,cy+0*z,z,color=BLUE if i==0 else RED,lw=9,alpha=0.85)
for k,zz in enumerate(np.arange(0.4,4,0.8)):
    t=np.linspace(0,1,30)
    xr=1.6+1.6*t; yr=0.35-0.7*t+0.15*np.sin(np.pi*t); zr=zz+0.12*np.sin(np.pi*t)*(1 if k%2 else -1)
    ax.plot(xr,yr,zr,color="#e67e22" if k%2 else "#16a085",lw=4)
prep3d(ax,"(c) 肋涡：卡门涡之间被拉伸出的流向细涡\n（三维小结构，相邻两根旋向相反）")
ax.view_init(38,-115)

# ---- (d) hairpin vortex
ax=fig.add_subplot(2,3,4,projection="3d")
L=1.6; xl=np.linspace(0,L,40)
for s,col in [(1,RED),(-1,BLUE)]:
    ax.plot(xl,s*0.3+0*xl,0.05+0.35*(xl/L)**2,color=col,lw=8)
th=np.linspace(0,np.pi,40)
ax.plot(L+0.25*np.sin(th),0.3*np.cos(th),0.4+0.35*np.sin(th),color="#8e44ad",lw=8)
# rotation circles on legs
for s,col,sense in [(1,RED,1),(-1,BLUE,-1)]:
    ph=np.linspace(0,1.6*np.pi,40)*sense
    ax.plot(0.4+0*ph,s*0.3+0.13*np.cos(ph),0.08+0.13*np.sin(ph),color="k",lw=1)
xx,yy=np.meshgrid([-0.2,2.1],[-0.8,0.8]); ax.plot_surface(xx,yy,0*xx,color="#dddddd",alpha=0.4)
ax.text(0.2,0.55,0.05,"腿（流向轴）",fontsize=9,color=RED)
ax.text(L,0,0.95,"头（横向轴）",fontsize=9,color="#8e44ad")
ax.quiver(-0.2,0,0.7,0.6,0,0,color="k",arrow_length_ratio=0.3); ax.text(-0.2,0,0.8,"流向",fontsize=9)
prep3d(ax,"(d) 发卡涡：一段横向的\"头\"＋两条反向旋转的流向\"腿\"\n（形如发卡/马蹄；壁面湍流和尾流里都有）")
ax.set_zlim(0,1);ax.view_init(25,-62)

# ---- (e) axis direction -> which spacings Delta_R uses
ax=fig.add_subplot(2,3,5)
def cell(ax,x0,y0,w,h,lab):
    ax.add_patch(Rectangle((x0,y0),w,h,fill=False,lw=1.5)); ax.text(x0+w/2,y0-0.25,lab,ha="center",fontsize=10)
cell(ax,0,0.6,1.6,0.8,"")
ax.text(0.8,1.55,"一个网格：Δx（顺流）、Δy（横向）在纸面内，Δz（展向）垂直纸面",ha="center",fontsize=9)
ax.text(0.8,1.0,"⊙ 卡门涡的轴（沿 z）",ha="center",fontsize=10,color=BLUE)
ax.text(0.8,0.3,"→ Δ_R 只看 Δx、Δy\n展向放粗对它影响小",ha="center",fontsize=10,color=BLUE)
cell(ax,2.4,0.6,1.6,0.8,"")
ax.annotate("",xy=(3.9,1.0),xytext=(2.5,1.0),arrowprops=dict(arrowstyle="-|>",color=RED,lw=2.5))
ax.text(3.2,1.12,"发卡涡腿/肋涡的轴（沿 x）",ha="center",fontsize=10,color=RED)
ax.text(3.2,0.3,"→ Δ_R 看 Δy、Δz\n展向放粗直接变大",ha="center",fontsize=10,color=RED)
ax.text(2.0,-0.45,"Δmax：不管涡轴，取三者最大\n展向 0.1D 时尾流里 Δmax = Δz",ha="center",fontsize=10)
ax.set_xlim(-0.3,4.3);ax.set_ylim(-0.8,1.9);ax.axis("off")
ax.set_title("(e) 为什么涡轴方向重要：Δ_R 取垂直于涡轴的格距",fontsize=11)

# ---- (f) summary table
ax=fig.add_subplot(2,3,6); ax.axis("off")
rows=[["名称","涡轴","在哪里","大小","展向放粗影响"],
      ["剪切层","展向","尖角分离后","很薄","要细网格才失稳"],
      ["卡门涡","展向","柱后","约 1D","小"],
      ["肋涡","顺流","卡门涡之间","≤0.1D","大"],
      ["发卡涡","腿顺流\n头横向","剪切层、尾流","≤0.1D","大（腿）"],
      ["马蹄涡*","绕柱根","柱/建筑根部","0.1–0.5D","本算例无"]]
tb=ax.table(cellText=rows[1:],colLabels=rows[0],loc="center",cellLoc="center",colWidths=[0.17,0.16,0.24,0.16,0.27])
tb.auto_set_font_size(False);tb.set_fontsize(9.5);tb.scale(1,2.4)
ax.set_title("(f) 今天提到的几种涡",fontsize=11)
ax.text(0.5,0.05,"*马蹄涡与发卡涡形状相近但不是一回事：它是来流撞到地面上的柱根形成的，\n本方柱两端是周期边界、没有地面，所以不出现；建筑绕流里有。\n尺度为示意量级，非本算例实测。",ha="center",fontsize=8.5,transform=ax.transAxes)

fig.suptitle("方柱绕流里的几种涡（示意图，非计算结果）",fontsize=15)
plt.tight_layout(rect=[0,0,1,0.96])
plt.savefig("vortex_types_sketch.png",dpi=130)
