"""Annotated mesh figure: W2-40 sections (rendered from actual blockMesh, colab_mesh_logs/) with spanwise-to-in-plane
spacing ratios; spacings from make_ogrid_wake.py design (R 2, h1 0.003, NC 120, dxw 0.02, xw 4.5). Axes pixel boxes detected from the PNG frames."""
import math, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.image as mpimg
src = "../ogrid_w2_20261202/colab_mesh_logs/"
DZ = 0.10
box = dict(boxstyle="round,pad=0.3", fc="white", ec="#c0392b", alpha=0.93)
def mapper(px0, px1, py0, py1, x0, x1, y0, y1):
    return lambda x, y: (px0 + (x - x0)/(x1 - x0)*(px1 - px0), py0 + (y1 - y)/(y1 - y0)*(py1 - py0))
fig = plt.figure(figsize=(17, 12))
ax = fig.add_axes([0.0, 0.53, 0.29, 0.40]); ax.imshow(mpimg.imread(src + "W2-40_full.png")); ax.axis("off")
ax.set_title("(a) Full domain, z = 0", fontsize=12)
# (b) cylinder view
ax = fig.add_axes([0.28, 0.49, 0.40, 0.47]); ax.imshow(mpimg.imread(src + "W2-40_cylinder.png")); ax.axis("off")
ax.set_title("(b) Near the cylinder: spanwise / in-plane spacing (40 layers, dz = 0.10D)", fontsize=12)
m = mapper(178, 1421, 40, 1048, -1.2, 2.5, -1.5, 1.5)
notes = [((0.5, 0.5), (1.15, 1.25), "corner: first cell 0.003D,\nalong face 0.0025D\ndz/dn = 33, dz/ds = 41"),
         ((0.0, 0.5), (-0.9, 1.25), "face middle: dn 0.003D, ds 0.020D\ndz/dn = 33, dz/ds = 5"),
         ((-0.6, 0.0), (-1.15, -0.25), "0.1D off wall:\nradial 0.012D\ndz/dr = 8"),
         ((0.0, -1.5 + 0.02), (-0.6, -1.25), "1D off wall: radial 0.021D, dz/dr = 5"),
         ((2.1, 0.0), (1.55, -0.85), "wake: dx 0.020D, dy 0.024D\ndz/dx = 5, dz/dy = 4")]
for (pt, tx, s) in notes:
    ax.annotate(s, xy=m(*pt), xytext=m(*tx), fontsize=9, bbox=box, arrowprops=dict(arrowstyle="->", color="#c0392b", lw=1.2))
# (c) corner view
ax = fig.add_axes([0.67, 0.49, 0.33, 0.47]); ax.imshow(mpimg.imread(src + "W2-40_corner.png")); ax.axis("off")
ax.set_title("(c) Leading corner (shear-layer origin)", fontsize=12)
m = mapper(296, 1303, 40, 1048, 0.465, 0.55, 0.465, 0.55)
ax.annotate("first cell normal to wall 0.003D\ndz/dn = 33", xy=m(0.501, 0.4985), xytext=m(0.468, 0.478), fontsize=9, bbox=box,
            arrowprops=dict(arrowstyle="->", color="#c0392b", lw=1.2))
ax.annotate("along face at corner 0.0025D\ndz/ds = 41", xy=m(0.4987, 0.5015), xytext=m(0.468, 0.535), fontsize=9, bbox=box,
            arrowprops=dict(arrowstyle="->", color="#c0392b", lw=1.2))
ax.text(*m(0.505, 0.468), "20 layers: ratios x2\n10 layers: ratios x4", fontsize=10, bbox=dict(boxstyle="round", fc="#fff6d5", ec="#b7950b"))
# bottom: wake y-z sections
R, NC = 2.0, 120; a = R/math.sqrt(2); dy = 2*a/NC
for j, nz in enumerate([40, 20, 10]):
    ax = fig.add_axes([0.06 + j*0.32, 0.05, 0.26, 0.34])
    dz = 4.0/nz; ylo, yhi = -0.75, 0.75
    k0 = math.ceil((ylo + a)/dy); y = -a + k0*dy
    while y <= yhi: ax.plot([y, y], [0, 4], lw=0.5, color="#1f4e79"); y += dy
    for k in range(nz + 1): ax.plot([ylo, yhi], [k*dz]*2, lw=0.6, color="#1f4e79")
    ax.set_xlim(ylo, yhi); ax.set_ylim(0, 4); ax.set_xlabel("y/D"); ax.set_ylabel("z/D")
    ax.set_title("(%s) Wake section x = 3D: %d spanwise layers\n" % ("def"[j], nz) + r"$\Delta y$ = %.4fD, $\Delta z$ = %.2fD,  $\Delta z/\Delta y$ = %.1f" % (dy, dz, dz/dy), fontsize=11)
fig.suptitle("Square cylinder O-grid W2 (NC = 120, first cell 0.003D, wake dx = 0.02D to x = 4.5D); 40 layers = 4.42M cells, 20 = 2.21M, 10 = 1.10M\n"
             "n: wall-normal, s: along the wall, r: radial; ratios are spanwise spacing divided by the local in-plane spacing", fontsize=12)
fig.savefig("W2_mesh_overview_annotated.png", dpi=150)
