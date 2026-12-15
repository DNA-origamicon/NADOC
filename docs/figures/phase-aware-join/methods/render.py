"""Render the Phase-Aware Join methods plate from the accompanying measurements."""

import csv
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle, Circle, Arc
import numpy as np

D = Path(__file__).resolve().parent
mpl.rcParams.update(
    {
        "font.family": ["Liberation Sans", "DejaVu Sans"],
        "font.size": 16,
        "mathtext.fontset": "stixsans",
        "svg.hashsalt": "nadoc-join",
        "pdf.fonttype": 42,
        "axes.unicode_minus": True,
    }
)
W, H = 1280, 800
ink = "#132f42"
muted = "#466172"
soft = "#eef4f5"
rule = "#c9d8df"
blue = "#216bb0"
orange = "#cb590b"
purple = "#7544a6"
green = "#00796a"
lime = "#c5e8df"
red = "#b43348"
amber = "#edaa31"
white = "#ffffff"


def text(x, y, s, size=16, c=ink, b=False, align="left", width=None, **kw):
    txt = ax.text(
        x,
        y,
        s,
        ha=align,
        va="center",
        color=c,
        fontsize=size,
        weight="bold" if b else "normal",
        zorder=6,
        **kw,
    )
    if width:
        w = txt.get_window_extent(fig.canvas.get_renderer()).width
        if w > width:
            if w > width * 1.09:
                print("check width", round(w), width, s)
            txt.set_fontsize(size * width / w)
    return txt


def box(x, y, w, h, c=soft):
    ax.add_patch(Rectangle((x, y), w, h, fc=c, ec="none", zorder=0))


def line(x, y, u, v, c=rule, w=1, style="-", cap="butt"):
    ax.plot([x, u], [y, v], color=c, lw=w, ls=style, solid_capstyle=cap, zorder=2)


def dot(x, y, r, c, edge=None):
    ax.add_patch(Circle((x, y), r, fc=c, ec=edge or "none", lw=1.5, zorder=4))


def arrow(x, y, u, v, c=muted, lw=1.5):
    ax.annotate(
        "",
        (u, v),
        (x, y),
        arrowprops=dict(
            arrowstyle="-|>", color=c, lw=lw, shrinkA=0, shrinkB=0, mutation_scale=12
        ),
        zorder=3,
    )


def head(x, y, s, c=green):
    text(x, y, s, 19, c, True)


def block(x, y, lines, width=550, size=16, c=ink, pitch=24):
    for j, s in enumerate(lines):
        text(x, y + j * pitch, s, size, c, width=width)


def page(n, title, sub):
    global fig, ax
    fig = plt.figure(figsize=(W / 72, H / 72), dpi=72, facecolor=white)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, W), ylim=(H, 0))
    ax.set_axis_off()
    box(0, 0, W, 6, green)
    text(
        44,
        34,
        "NADOC     /     PHASE-AWARE JOIN                                      METHODS     •     14 DEC 2026",
        14,
        green,
        True,
    )
    text(W - 44, 34, f"{n:02d}    /    07", 15, muted, True, "right")
    text(42, 79, title, 36, ink, True, width=1194)
    text(44, 121, sub, 18, muted, width=1192)
    line(44, 148, W - 44, 148)


def finish(name, source):
    line(44, 752, W - 44, 752)
    text(44, 773, source, 13, muted, width=1175)
    pdf.savefig(fig)
    fig.savefig(D / (name + ".png"), dpi=120)
    plt.close(fig)


def overview():
    page(
        1,
        "A T-junction from two complementary miters",
        "The fixed crossbar supplies both host arms. Opposite sides of the moving stem turn into them. A residual core can remain between the turns.",
    )
    # Side view. The signed stem direction is measured from increasing host bp.
    x, y = 305, 281
    th = np.radians(65)
    e = np.array([np.cos(th), np.sin(th)])
    n = np.array([-e[1], e[0]])
    origin = np.array([x, y])

    def along(r, a):
        return origin + r * e + a * n

    for a in range(-70, 71, 20):
        col = purple if abs(a) < 40 else orange
        q = along(63, a)
        end = along(237, a)
        line(*q, *end, col, 15)
    for j in range(6):
        y0 = 203 + 14 * j
        line(58, y0, 598, y0, blue, 11)
    for j in range(2):
        y0 = 292 + 14 * j
        for sign in (1, -1):
            u = x + sign * (108 - 16 * j)
            q = along(63, (70 - 20 * j) * -sign)
            line(58 if sign < 0 else 598, y0, u, y0, blue, 11)
            line(u, y0, *q, green, 12, cap="round")
    for a in [-30, -10, 10, 30]:
        q = along(63, a)
        line(x - a, 273, *q, purple, 11, cap="round")
    line(60, y, 603, y, ink, 1.2, "--")
    arrow(x, y, *along(277, 0), ink)
    arrow(538, y, 605, y, ink)
    dot(x, y, 6, ink, white)
    ax.add_patch(Arc((x, y), 203, 203, theta1=0, theta2=65, lw=2, color=ink, zorder=4))
    text(430, 358, r"$\theta$", 23, ink, True)
    line(x, 182, x, 274, ink, 1.2, ":")
    text(306, 175, "Attachment b", 15, ink, True, "center")
    text(58, 175, "Crossbar", 17, blue, True)
    text(594, 175, "+z   /   increasing bp", 15, muted, False, "right")
    text(66, 369, r"$\alpha_+=\theta$", 22, green)
    arrow(148, 363, 204, 319, green)
    text(565, 369, r"$\alpha_-=180°-\theta$", 21, green, False, "center")
    arrow(507, 354, 429, 318, green)
    text(60, 440, "Residual interface", 17, purple, True)
    arrow(209, 438, 314, 390, purple)
    text(565, 478, "Stem", 17, orange, True, align="center")
    arrow(536, 475, 466, 449, orange)
    text(
        58,
        549,
        "Side view   /   65° example   •   8 × 8   •   depth 2 per flank",
        15,
        muted,
    )
    line(632, 167, 632, 562)
    head(664, 183, "01    Register the selected ends", blue)
    block(
        664,
        217,
        [
            "Match the host face to the stem end at the requested roll.",
            "Allow quarter turns only where the ports and polarities agree.",
            "Require a 3′ donor and a 5′ receiver on each backbone.",
            "Use integer depths on square and half-layers on honeycomb.",
        ],
    )
    head(664, 328, "02    Allocate the strands", green)
    block(
        664,
        362,
        [
            "A paired lane carries a scaffold and a staple in opposite directions.",
            "Each gets its own bridge length. Both use the same two cuts.",
            "At full depth these lanes consume the entire matched stem.",
        ],
    )
    head(664, 458, "03    Route any remaining core", purple)
    block(
        664,
        492,
        [
            "Keep the through scaffold on the crossbar. Cut its staple track,",
            "connect both ends to the stem and pair neighboring stem",
            "scaffolds at legal crossover sites. Skip this step for an empty core.",
        ],
    )
    box(44, 587, 1192, 143)
    for i, (label, detail, col) in enumerate(
        [
            ("Register", "pose + routing", blue),
            ("Screen", "duplex clearance", blue),
            ("Rank", "ports + donors", green),
            ("Fit", "torsions + lanes", green),
            ("Recover", "targeted retries", purple),
            ("Record", "Apply + replay", ink),
        ]
    ):
        x = 65 + i * 198
        text(x, 627, label, 21, col, True)
        text(x, 659, detail, 15, muted)
        if i < 5:
            arrow(x + 139, 628, x + 172, 628)
    text(
        65,
        703,
        "Drag previews may use provisional cuts. Only a settled, chemically closed fit can supply the choices used by Apply.",
        16,
        ink,
        True,
    )
    finish(
        "01-join",
        "Implementation     backend/core/phase_join.py   ·   phase_join_sections.py   ·   phase_join_hex.py   ·   phase_join_routing.py     /     Geometry schematic, not to scale.",
    )


def geometry():
    page(
        2,
        "Register the ports and exclude obstructed cuts",
        "Use the exact requested angle at each calculation. The donor library supplies starting geometries. It does not quantize the final angle.",
    )
    head(44, 181, "04    Intersect the bundle axes", blue)
    head(669, 181, "05    Test the retained duplexes", blue)
    line(638, 170, 638, 735)
    block(
        44,
        216,
        [
            "Let s = +1 or −1 select a flank and σ = +1 or −1 select the stem",
            "start or end. Use rise a = 0.334 nm and pitch P = 2.25 nm.",
            "N counts stem layers across the projection. d is the paired depth.",
        ],
    )
    box(44, 287, 564, 108)
    block(
        60,
        309,
        [
            r"$I=(d-1/2)P\qquad R=[(N+1)/2-d]P\qquad U=-sR$",
            r"$W(U)=(U-I\cos\theta)/\sin\theta\qquad D(U)=U\cot\theta$",
            r"$H=-sW(U)\qquad S=D(U)\qquad\mathrm{(square)}$",
        ],
        528,
        18,
        blue,
        32,
    )
    block(
        44,
        422,
        [
            "For honeycomb use the actual transverse station U, face inset I",
            "and staggered layer height v. Define t = v tan(α / 2).",
        ],
    )
    block(
        58,
        482,
        [r"$H=-s[W(U)+v\cot\theta]-t\qquad S=D(U)+v/\sin\theta-t$"],
        544,
        18,
        blue,
    )
    head(44, 532, "Integer cuts with signed residuals", ink)
    block(
        44,
        566,
        [
            r"$h=\mathrm{round}(H/a)\qquad g=\mathrm{round}(S/a)$",
            r"$\delta_H=H-ah\qquad\delta_S=ag-S$",
            r"$b_H=b-s(h+f)\qquad b_S=b_0+\sigma(g+m)$",
        ],
        554,
        18,
        ink,
        30,
    )
    block(
        44,
        675,
        [
            "b is the host attachment and b₀ the signed stem pivot. f and m",
            "are the two trim counts. Translate the templates by the residuals",
            "before comparing the O3′ phases of the two registered arms.",
        ],
        561,
        15,
        muted,
        22,
    )
    # Finite cylinder intersection illustrated by its axial slice.
    box(682, 255, 522, 67, "#dfedf9")
    line(682, 288, 1204, 288, blue, 2, "--")
    line(700, 255, 1204, 255, blue)
    line(700, 322, 1204, 322, blue)
    line(739, 208, 1139, 364, orange, 3)
    line(860, 255, 1031, 322, red, 6)
    for xx, yy in [(860, 255), (1031, 322)]:
        dot(xx, yy, 5, red)
    text(1092, 221, "Stem axis", 15, orange, True)
    arrow(1080, 224, 984, 300, orange)
    text(686, 348, "Host envelope", 15, blue, True)
    text(880, 369, "Candidate interval", 15, red, True)
    arrow(947, 354, 947, 300, red)
    block(
        669,
        405,
        [
            "For lateral gap x, face gap y, axial station z and stem travel u,",
            "clip to both finite arms. Use D₀ = 2 × 1.125 + 0.037 nm.",
        ],
    )
    box(669, 451, 567, 83)
    block(
        685,
        475,
        [
            r"$x^2+(y+u\sin\theta)^2\leq D_0^2$",
            r"$-D_0\leq z+u\cos\theta\leq (L_H-1)a+D_0$",
        ],
        531,
        19,
        blue,
        33,
    )
    block(
        669,
        564,
        [
            "Pad the stem interval by 2 bp and the host by 1 bp. Test the",
            "actual duplex atoms and bonds, accounting for staple nicks.",
            "A confirmed hit defines a forbidden pair of retained intervals.",
        ],
    )
    text(
        669,
        660,
        r"Keep the cut only if   $f>f_{hit}$   or   $m>m_{hit}$   for every hit.",
        18,
        green,
        True,
        width=559,
    )
    block(
        669,
        700,
        [
            "Record blocked core stations separately. A legal stem return",
            "can move past them before any bridge fitting takes place.",
        ],
        552,
        15,
        muted,
        22,
    )
    finish(
        "02-clearance",
        "Implementation     phase_join_angle.Beam   ·   phase_join_hex.HexSection.flank   ·   phase_join_fit.registry   ·   phase_join_clearance.screen   ·   nadoc_join_contacts",
    )


def lookup():
    page(
        3,
        "Use the two port phases to choose each cut",
        "The primary lookup indexes both strands together. At each candidate cut the scaffold and staple can draw from different donors and have different lengths.",
    )
    head(44, 181, "06    Query a six-dimensional phase index", green)
    head(673, 181, "07    Fit independent donors at common ports", green)
    line(641, 170, 641, 734)
    for i in range(5):
        for j in range(5):
            central = i == 2 and j == 2
            dot(
                84 + i * 22,
                224 + j * 22,
                7 if central else 5,
                orange if central else green,
            )
    text(128, 337, "f₀ = k + i", 14, muted, True, "center")
    text(55, 266, "m₀ = k + j", 14, muted, True, "center", rotation=90)
    arrow(187, 268, 221, 268)
    block(
        240,
        224,
        [
            r"$r=(v+1\,\mathrm{nm})\tan(\alpha/2)/a$",
            r"$k=\mathrm{round}(r)\qquad i,j\in\{-2,\ldots,2\}$",
            r"$\phi_H=(L-f_0)\omega\quad\phi_S=(M+m_0)\omega$",
            r"$\eta=r-(f_0+m_0)/2$",
        ],
        360,
        18,
        ink,
        30,
    )
    block(
        44,
        378,
        [
            "L and M are the registered O3′ phases in bp relative to the reference.",
            "Twist ω is 6π/32 on square and 4π/21 on honeycomb. Let u(φ)",
            "denote the two coordinates (cos φ, sin φ). Use degrees for α below.",
        ],
        564,
        15,
    )
    box(44, 448, 568, 83)
    block(
        59,
        470,
        [
            r"$X=(0.020\alpha,\;0.54\eta,\;0.83\,u(\phi_H),\;0.83\,u(\phi_S))$",
            r"$C=\Vert X-X_D\Vert_2+0.11(|i|+|j|)+0.025 n_s+0.004 n_t$",
        ],
        538,
        18,
        green,
        34,
    )
    block(
        44,
        559,
        [
            "Query 32 neighbors for each of 25 samples in the matching parity",
            "k-d tree. Translate donor cuts by the center difference and offsets.",
            "Stable-sort the 800 candidates by C and retain the first 400.",
            "Reject cuts below max(1, k − 6), beyond the arm stock or within a",
            "blocked rectangle. Check both bridge lengths against available bases.",
        ],
        566,
        15,
        ink,
        23,
    )
    block(
        44,
        691,
        [
            "Each tree has 30 angles × 8 rows × 32 or 21 phases, with three",
            "trim references per entry. The library covers 5° through 150°.",
        ],
        562,
        15,
        muted,
        22,
    )
    block(
        673,
        216,
        [
            "For each role, express the donor tip v and tangent t in the starting",
            "port frame. Use x for the target displacement, u for the target",
            "direction and n for bridge length in bases. Rank by",
        ],
        562,
        15,
    )
    box(673, 283, 563, 58)
    text(
        687,
        311,
        r"$E=\Vert v-x\Vert_2^2+0.35^2(t\cdot u+0.4954586684324076)^2+0.012n$",
        17,
        green,
        width=532,
    )
    for i, (label, c) in enumerate([("Scaffold   nₛ", blue), ("Staple   nₜ", orange)]):
        yy = 371 + i * 41
        text(673, yy, label, 16, c, True)
        for j in range(7):
            dot(832 + 23 * j, yy, 7, c)
        arrow(990, yy, 1022, 389, c)
    text(1036, 389, "Pair and screen", 17, ink, True)
    head(673, 460, "While dragging", ink)
    block(
        673,
        491,
        [
            "Try at most six distinct cuts. Test up to 12, 84, then 192 donors",
            "per role, preserving length diversity. Rank closed, clear pairs by",
        ],
        557,
        15,
    )
    text(673, 549, r"$0.012(n_s+n_t)+0.003n_s+0.02R_*-\min(G,0.16)$", 18, green)
    head(673, 594, "After release", ink)
    block(
        673,
        624,
        [
            "Try up to 64 donors per length. Keep up to 24 clear fits per length.",
            "Among supported length pairs, minimize (nₛ + nₜ, nₛ), then maximize",
            "the minimum atom gap G and minimize the larger lane radius R*.",
            "Only replace the selected pair if its length tuple does not increase.",
        ],
        556,
        15,
        ink,
        25,
    )
    finish(
        "03-lookup",
        "Implementation     phase_miter_continuous.Index   ·   phase_join_fit._phase_candidates   ·   phase_join_pairs.PairedLookup   ·   native/desktop/phase_join_pairs.hpp",
    )


def chemical():
    page(
        4,
        "Close both backbones and verify the transfer",
        "The paired solver works in the joined frame. It rotates rigid groups, constrains each terminal O3′ and keeps the atomic envelope inside the miter.",
    )
    head(44, 183, "08    Construct the missing O3′ target", green)
    head(671, 183, "09    Project onto closure and the lane", green)
    line(639, 170, 639, 733)
    # Exact idealized in-plane P-O5' to P-Y angle. Lengths in the sketch are symbolic.
    P = np.array([371, 320])
    d = np.radians(104)
    Y = P + 94 * np.array([np.cos(d), -np.sin(d)])
    for end, name, c, offset in [
        ((511, 320), "O5′", orange, (22, 0)),
        (Y, "Y = O3′", green, (-83, 0)),
        ((302, 367), "OP1", blue, (-46, 9)),
        ((408, 388), "OP2", blue, (20, 5)),
    ]:
        line(*P, *end, muted, 3)
        dot(*end, 9, c)
        text(end[0] + offset[0], end[1] + offset[1], name, 16, c, True)
    dot(*P, 11, ink)
    text(339, 321, "P", 16, ink, True)
    ax.add_patch(Arc(P, 112, 112, theta1=-104, theta2=0, color=ink, lw=1.4))
    text(427, 256, "104°", 16, ink, True)
    arrow(246, 244, 351, 265, muted)
    text(113, 241, "0.1607 nm", 18, ink, True)
    line(128, 328, 227, 288, green, 3)
    line(227, 288, *Y, green, 3)
    dot(227, 288, 9, green)
    text(184, 278, "C3′", 15, green, True)
    text(64, 350, "Final nucleotide", 15, green, True)
    text(65, 391, "Terminal geometry   /   schematic", 14, muted)
    block(
        44,
        428,
        [
            "Let e point from P to O5′. Project the sum of the two unit P–OP",
            "vectors perpendicular to e and normalize it to obtain w.",
        ],
        560,
        15,
    )
    box(44, 474, 566, 84)
    block(
        60,
        498,
        [
            r"$Y=P+0.1607(e\cos104°-w\sin104°)$",
            r"$u=\widehat{P-Y}\qquad t=\widehat{C3^\prime-O3^\prime}\qquad h=t\cdot u+0.4954586684324076$",
        ],
        536,
        17,
        green,
        32,
    )
    head(44, 590, "Six rotation axes per nucleotide", ink)
    block(
        44,
        623,
        [
            "C3′–O3′ of the preceding nucleotide, then O3′–P, P–O5′,",
            "O5′–C5′, C5′–C4′ and the glycosidic C1′–N1 axis.",
            "Use Rodrigues rotations on the downstream atoms. The last axis",
            "rotates only the current base. The duplex ports stay fixed.",
        ],
        567,
        15,
        ink,
        24,
    )
    block(
        671,
        216,
        [
            "For a joint through p with unit axis v, its position derivative at x is",
            "v × (x − p). Use three Cartesian rows, a 0.35-weighted angular row",
            "and up to 20 active wall rows. Solve by Cholesky factorization.",
        ],
        561,
        15,
    )
    box(671, 286, 565, 83)
    block(
        685,
        308,
        [
            r"$\Delta q=J^T(JJ^T+\Lambda)^{-1}b\qquad\Lambda=\mathrm{diag}(10^{-10},\ldots,10^{-5})$",
            r"$q\leftarrow q+\Delta q\;\min(1,0.45/\Vert\Delta q\Vert_\infty)$",
        ],
        529,
        18,
        green,
        34,
    )
    block(
        671,
        397,
        [
            "Use damping 10⁻¹⁰ for the four endpoint rows and 10⁻⁵ for the wall.",
            "Select the arm by the sign of y sin(α / 2) + z cos(α / 2). For the",
            "positive side use d = y cos α − z sin α. Otherwise use d = y.",
        ],
        561,
        15,
        ink,
        23,
    )
    text(
        671,
        489,
        r"$R_*=\max_i(\sqrt{x_i^2+d_i^2}+r_i)<1.12499999\ \mathrm{nm}$",
        19,
        green,
    )
    text(
        671,
        527,
        r"$\max(\Vert O3^\prime-Y\Vert_2,|h|)<5\times10^{-12}\qquad$within 16 evaluations",
        17,
        ink,
    )
    head(671, 582, "10    Encode one common donor", green)
    block(
        671,
        615,
        [
            "Rebase signed torsions onto a donor with the same length pair.",
            "Rebuild each transferred tail and test its largest atom displacement.",
            "If the error is nonfinite or outside [0, 10⁻⁹) nm, skip that candidate.",
            "Retain a valid earlier fit or continue to the coupled search.",
        ],
        562,
        15,
        ink,
        25,
    )
    finish(
        "04-closure",
        "Implementation     native/desktop/phase_miter_continuous.cpp   ·   phase_join_pairs.hpp   ·   phase_join_pairs.PairedLookup._transfer     /     Distances in nm, rotation updates in radians.",
    )


def broader():
    page(
        5,
        "Search farther only when the first fit needs help",
        "Try the registered phase order first. Keep a clear lane while reconsidering its neighbors. All new cuts must satisfy the original stock and clearance tests.",
    )
    head(44, 180, "11    Recenter the grazing-angle query", green)
    line(641, 170, 641, 731)
    block(
        44,
        212,
        [
            "At a flank angle α ≥ 165°, the first settled pass starts with coupled",
            "projection. For an eligible unresolved lane, query the phase trees at",
            "k − 6 and k − 4. Keep the true geometric trim r for the residual.",
        ],
        568,
        15,
        ink,
        23,
    )
    # Trim-pair search domain in offsets, including both shifted query centers.
    unit = 6.9
    x, y = 84, 449
    for i in range(24):
        for j in range(24):
            dot(
                x + unit * i,
                y - unit * j,
                2.25,
                green if abs(i - j) <= 1 else "#c9dcdf",
            )
    for i in (0, 2, 6):
        dot(x + unit * i, y - unit * i, 4.7, orange if i != 6 else blue, white)
    for v, label in [(0, "−6"), (6, "0"), (23, "+17")]:
        text(x + unit * v, y + 17, label, 13, muted, False, "center")
        text(x - 10, y - unit * v, label, 13, muted, False, "right")
    text(291, 307, "Trim offsets relative to k", 17, ink, True)
    for i, (col, label) in enumerate(
        [
            (blue, "Nominal trim"),
            (orange, "Shifted centers"),
            (green, "Cuts within 1 bp of each other"),
        ]
    ):
        dot(297, 343 + i * 30, 5, col)
        text(314, 343 + i * 30, label, 15, muted)
    text(291, 441, "Horizontal   f − k       Vertical   m − k", 15, muted)
    block(
        44,
        501,
        [
            "Let β = α / 2, ρ be the zero-based rank within each 400-entry set",
            "divided by 400, and pᵢ = ℓᵢ / nᵢ the span per base for role i.",
            "Define F = |pₛ − 0.39| + |pₜ − 0.39|. Rank by",
        ],
        566,
        15,
        ink,
        23,
    )
    box(44, 569, 567, 118)
    block(
        55,
        592,
        [
            r"$C_1=a\sin\beta\,|f-m|+2a\cos\beta\,|(f+m)/2-(k-3)|$",
            r"$\quad+0.5F+2\max(0,\max(p_s,p_t)-0.5)$",
            r"$\quad+0.10\rho+0.03n_s+0.01n_t$",
        ],
        538,
        18,
        green,
        34,
    )
    text(
        44,
        714,
        "Deduplicate by donor, cuts and lengths. Project at most 400.",
        15,
        muted,
    )
    head(671, 180, "12    Rank the wider set by span", green)
    block(
        671,
        211,
        [
            "If the shifted pass does not clear the lane, or on a broad retry,",
            "enumerate f and m from max(1, k − 6) through k + 17.",
            "For each supported length pair, require both spans per base",
            "to be at most 0.68 nm. Keep the best 96 cut pairs by",
        ],
        563,
        15,
        ink,
        23,
    )
    box(671, 305, 565, 86)
    block(
        683,
        330,
        [r"$C_2=0.03(|f-k|+|m-k|)+0.07|f-m|$", r"$\quad+0.10n_s+0.04n_t+0.85F$"],
        530,
        18,
        green,
        32,
    )
    block(
        671,
        421,
        [
            "Take up to 256 matching donors in descending index order.",
            "For trial j = 0…31, pick donor (13j + i) mod pool size, where i",
            "is the flattened cut index. Sort by C₂ + 0.052j and cap the stream",
            "at 16,384 projections. Keep the first clear coupled fit, or the first",
            "closed one for advisory review if none clears.",
        ],
        560,
        15,
        ink,
        24,
    )
    head(671, 562, "13    Reopen the independent search", green)
    block(
        671,
        596,
        [
            "If no coupled fit closes, visit the first 16 distinct ranked cuts for",
            "each missing lane. For a contacting paired lane, exclude its current",
            "cut pair before counting the 16 alternatives. Stop on a valid fit.",
            "A failed optional refinement leaves the earlier placement available.",
        ],
        562,
        15,
        ink,
        24,
    )
    text(671, 714, "While dragging, the six-cut limit still applies.", 15, muted)
    finish(
        "05-retry",
        "Implementation     phase_join_fit.solve   ·   phase_join_fit._shifted_search   ·   phase_join_retry.retry_candidates   ·   phase_join_retry.retry_lane     /     Example grid assumes k ≥ 7.",
    )


def repair():
    page(
        6,
        "Fit the residual interface and recover difficult joins",
        "The residual schedule determines the duplex endpoints before fitting. Each retry changes a specific choice. A contact alone never disables Apply.",
    )
    head(44, 182, "14    Pair legal scaffold returns", purple)
    line(631, 169, 631, 738)
    block(
        44,
        217,
        [
            "Make a bipartite graph of neighboring stem helices with opposite",
            "strand directions. Test one repeat for a reciprocal legal crossover",
            "beyond both projected stations. Require a complete maximum",
            "matching. Keep every through scaffold intact.",
        ],
        555,
        15,
        ink,
        23,
    )
    head(44, 331, "15    Rank both sides of each staple cut", purple)
    block(
        44,
        365,
        [
            "Test each cut c between c and c + 1. At each end choose an anchor",
            "q bp past the return minimizing span ℓ + λ(q − 3). Measure ℓ from",
            "the donor O3′ to the receiving virtual O3′ on native ports.",
        ],
        558,
        15,
        ink,
        23,
    )
    box(44, 431, 556, 116)
    for j, row in enumerate(
        [
            ("Search", "Radius", "q", "λ", "Center penalty B"),
            ("Initial", "4 bp", "3–6", "0.10", "0.045 |c + ½ − center|"),
            ("Aligned", "7 bp", "3–6", "0.08", "0.02 |c − aligned center|"),
            ("Minimax", "20 bp", "3–10", "0", "By alignment mode"),
        ]
    ):
        for x, s in zip((57, 159, 237, 303, 361), row):
            text(x, 449 + j * 27, s, 14, purple if not j else ink, not j)
    block(
        44,
        577,
        [
            r"$A=\max(\ell_1,\ell_2)\quad B^\prime=0.3(\ell_1+\ell_2)+B$",
            r"Minimize $A+B^\prime$ normally. Minimax compares $(A,B^\prime)$ in order.",
            r"Insert length $n=\max(3,\lceil\ell/0.55\rceil+1)\leq16$ bases.",
        ],
        553,
        17,
        ink,
        31,
    )
    block(
        44,
        686,
        [
            "On honeycomb, rotate only OP1 and OP2 by +6° or −6° about",
            "P–O5′ at the receiving nick. Keep the larger O3′ separation.",
        ],
        553,
        15,
        muted,
        22,
    )
    head(660, 182, "16    Resolve the first specific failure", purple)
    for i, (label, s) in enumerate(
        [
            (
                "Obstructed core",
                "Advance both ends of each blocked honeycomb pair to the first\nlegal return beyond its last hit. Recheck the retained duplexes.",
            ),
            (
                "Insert too long",
                "Test minimax cuts across 21 honeycomb pivot offsets with both\nalignment modes. Prefer the smallest maximum, then total length.",
            ),
            (
                "No paired fit",
                "At grazing angles query k − 6 and k − 4. The broad search ranks\ncuts from max(1, k − 6) to k + 17. Retry up to 16 distinct cut pairs.",
            ),
            (
                "Insert will not close",
                "Increase the initial torsion search from 8 to 64 deterministic seeds.\nRequire terminal position and cosine errors below 10⁻⁸.",
            ),
            (
                "Advisory contact",
                "Recut implicated paired lanes, excluding their old cuts. For insert-only\nfindings, resume from the best fit with seeds 256–383 where enabled.",
            ),
        ]
    ):
        y = 217 + 85 * i
        dot(670, y, 5, purple)
        text(687, y, label, 16, ink, True)
        block(687, y + 24, s.split("\n"), 547, 15, muted, 22)
    box(661, 633, 575, 98, "#e2f2ed")
    text(675, 656, "17    Recheck and record", 17, green, True)
    block(
        675,
        685,
        [
            "Replace a flagged fit only if the seam screen clears. Store the chosen",
            "cuts, donors, rotations, registration and return schedule for replay.",
        ],
        546,
        15,
        ink,
        21,
    )
    finish(
        "06-recovery",
        "Implementation     phase_join_routing   ·   phase_join_residual   ·   phase_join_retry   ·   phase_join_recovery   ·   phase_join_ik   ·   phase_join_search   ·   backend/api/part_phase_join.py",
    )


def read(filename):
    with (D / filename).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def results():
    grid = read("grid.csv")
    summary = {(r["panel"], r["lattice"]): r for r in read("summary.csv")}
    total = summary["grid", "both"]
    assert [int(total[k]) for k in ("tested", "prior_clean", "clean", "lost")] == [
        10360,
        10238,
        10353,
        0,
    ]
    page(
        7,
        "10,353 of 10,360 grid cases cleared the full atom screen",
        "Each cell contains every pivot phase for one angle and depth (rows). Numbers count exceptions. The grid samples one compatible face, end and roll per case.",
    )
    for x, k, v, c in [
        (44, "Clean grid cases", "99.93%", green),
        (343, "Recovered since 4a09555b0", "+115", green),
        (673, "Placed with contacts", "2", ink),
        (981, "No closed placement", "5", red),
    ]:
        text(x, 183, k, 16, muted, True)
        text(x, 222, v, 33, c, True)
    for x, c, lab in [
        (44, lime, "All phases clear"),
        (243, amber, "Advisory contact"),
        (452, red, "No placement"),
    ]:
        box(x, 263, 18, 14, c)
        text(x + 26, 270, lab, 14, ink)
    text(1234, 270, "Join angle, degrees", 14, muted, True, "right")
    for i in range(35):
        text(186 + i * 30.2, 298, str(5 * i + 5), 13, muted, False, "center")
    for j, (lat, n, lo) in enumerate([("Square", 32, 316), ("Honeycomb", 21, 401)]):
        text(44, lo + 8, lat, 15, ink, True)
        text(44, lo + 31, f"{n} phases", 13, muted)
        r = summary["grid", lat]
        text(
            44,
            lo + 57,
            f"{100 * int(r['clean']) / int(r['tested']):.2f}%",
            15,
            green,
            True,
        )
        for m in range(4 if not j else 8):
            d = (m + 1) / (1 + j)
            y = lo + 19 * m
            text(158, y + 8, f"{d:g}", 13, ink, False, "right")
            for i in range(35):
                row = next(
                    r
                    for r in grid
                    if r["lattice"] == lat
                    and float(r["depth"]) == d
                    and float(r["angle"]) == 5 * i + 5
                )
                a, b = map(int, (row["contacts"], row["no_placement"]))
                assert not a * b
                x = 172 + i * 30.2
                box(x, y, 28.5, 17, red if b else amber if a else lime)
                if a + b:
                    text(
                        x + 14,
                        y + 8,
                        f"{a + b}",
                        13,
                        white if b else ink,
                        True,
                        "center",
                    )
    head(44, 586, "What changed on the 8 × 8 grid", green)
    block(
        44,
        617,
        [
            "48 advanced returns   +   31 skipped transfers   +   26 insert refits",
            "+   6 minimax schedules   +   4 alternate paired cuts   =   115 gains.",
            "No previously clean case regressed. Five paired fits remain open.",
            "Two honeycomb placements retain contacts at 155° and 160°.",
        ],
        548,
        15,
        ink,
        24,
    )
    head(642, 586, "Separate stress panels", ink)
    for i, (panel, lab) in enumerate(
        [
            ("midpoint", "Midpoints"),
            ("footprint", "Footprints"),
            ("scale", "Scale"),
            ("short", "Short arms"),
            ("transition", "Boundaries"),
            ("all", "All panels"),
        ]
    ):
        x = 642 + (i // 3) * 302
        y = 618 + (i % 3) * 28
        row = summary[panel, "both"]
        text(x, y, lab, 15, muted)
        text(
            x + 264,
            y,
            f"{int(row['clean']):,} / {int(row['tested']):,}",
            15,
            ink,
            True,
            "right",
        )
    text(
        642,
        713,
        "Oversampling difficult cases makes pooled coverage a different measure.",
        14,
        muted,
        width=590,
    )
    finish(
        "07-matrix",
        "A/B diagnostic — not an authored design or approved production geometry.     Unassigned inputs   ·   native 0.037 nm proximity and bond–ring tests   ·   no simulations",
    )


if __name__ == "__main__":
    with PdfPages(
        D / "phase-aware-join-methods.pdf",
        metadata={
            "Title": "Phase-Aware Join | Algorithms and validation",
            "CreationDate": None,
        },
    ) as pdf:
        overview()
        geometry()
        lookup()
        chemical()
        broader()
        repair()
        results()
