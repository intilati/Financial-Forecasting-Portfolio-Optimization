"""Produce a two-page research brief from the saved study, fully offline."""

import textwrap
from pathlib import Path
from .evidence import verify, read
from .portfolio import NAMES


def report():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Rectangle

    plt.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42})
    s = verify()["evaluation"]
    a = read("results/audit.json")
    m = s["metrics"]
    ci = s["comparisons"]["off"][0]
    ink, teal, sub, light = "#102d32", "#00695f", "#445f65", "#e4f3ec"

    def txt(x, y, label, size=10, c=ink, b=False, right=False):
        f.text(
            x / 600,
            1 - y / 800,
            label,
            fontsize=size,
            color=c,
            ha="right" if right else "left",
            va="top",
            weight="bold" if b else "normal",
        )

    def rect(x, y, w, h, c):
        f.add_artist(
            Rectangle(
                (x / 600, 1 - (y + h) / 800), w / 600, h / 800, color=c, lw=0, zorder=-3
            )
        )

    def para(y, t):
        for i, line in enumerate(textwrap.wrap(t, 97)):
            txt(36, y + 15 * i, line, 10, sub)

    def start(i, title, desc):
        nonlocal f
        f = plt.figure(figsize=(600 / 72, 800 / 72))
        rect(0, 0, 600, 43, ink)
        txt(36, 16, "STRATA    /    03       SECTOR ALLOCATION LAB", 9, "#aff1d5", True)
        txt(564, 16, f"RESEARCH BRIEF      0{i} / 02", 9, "white", True, True)
        txt(36, 65, title, 22, ink, True)
        txt(36, 101, desc, 10, sub)
        rect(36, 754, 528, 1, "#d5dedb")
        txt(36, 765, s["run"] + "    /    Historical simulation", 8, sub)
        txt(564, 765, "SEC FORM N-PORT    •    USD", 8, sub, True, True)

    def table(top, cols, rows):
        for i, values in enumerate(rows):
            y = top + 22 * i
            if i in [0, 1] or i % 2:
                rect(36, y, 528, 22, ink if not i else light if i == 1 else "#f1f5f3")
            for j, v in enumerate(values):
                txt(
                    cols[j],
                    y + 6,
                    v,
                    9,
                    "white" if not i else teal if i == 1 else ink,
                    i < 2,
                    j > 0,
                )

    def finish():
        book.savefig(f)
        plt.close(f)

    f = None
    with PdfPages(
        Path("docs/Comparison.pdf"),
        metadata=dict(
            Title="Strata V3 | A point-in-time sector study",
            CreationDate=None,
            ModDate=None,
        ),
    ) as book:
        start(
            1,
            "A narrow lead after trading costs",
            "January 2024 – September 2026    /    33 monthly decisions    /    11 sector ETFs",
        )
        rect(36, 131, 528, 70, light)
        for x, val, note in [
            (48, f"{m['v3']['total']:.2%}", "V3 cumulative return"),
            (226, f"{m['v3']['growth']:.2%}", "Annualized growth"),
            (396, f"${m['v3']['end'] - m['momentum']['end']:.2f}", "Lead per $100,000"),
        ]:
            txt(x, 142, val, 21, teal, True)
            txt(x, 174, note, 9, sub)
        txt(36, 222, "Growth of $100,000", 12, ink, True)
        ax = f.add_axes([0.145, 0.496, 0.78, 0.17])
        for k, c in zip(
            ["v3", "momentum", "equal", "v2", "v1"],
            [teal, "#ce680d", "#2b4855", "#536fca", "#9967b2"],
        ):
            ax.plot(
                [100] + [p["net"] / 1000 for p in s["paths"][k]],
                color=c,
                label=NAMES[k],
                lw=2.1 if k == "v3" else 1.2,
                zorder=5 if k == "v3" else 2,
            )
        ax.set_xticks(
            [0, 6, 12, 18, 24, 30, 33],
            ["Start", "Jun 24", "Dec 24", "Jun 25", "Dec 25", "Jun 26", "Sep 26"],
        )
        ax.set_yticks(
            [100, 115, 130, 145, 160], ["$100k", "$115k", "$130k", "$145k", "$160k"]
        )
        ax.spines[:].set_visible(False)
        ax.grid(axis="y", color="#e0e7e6", lw=0.65)
        ax.tick_params(length=0, labelsize=8, labelcolor=sub, pad=6)
        ax.legend(
            ncol=5,
            loc="lower left",
            bbox_to_anchor=(-0.075, 1),
            fontsize=7.4,
            frameon=False,
        )
        table(
            436,
            [44, 203, 278, 365, 445, 555],
            [["Strategy", "Net return", "CAGR", "Worst fall", "Sharpe", "Ending value"]]
            + [
                [
                    NAMES[k],
                    f"{v['total']:.2%}",
                    f"{v['growth']:.2%}",
                    f"{v['dd']:.2%}",
                    f"{v['sharpe']:.2f}",
                    f"${v['end']:,.2f}",
                ]
                for k in [
                    "v3",
                    "v1",
                    "v2",
                    "momentum",
                    "equal",
                    "blend",
                    "off",
                    "price",
                ]
                for v in [m[k]]
            ],
        )
        para(
            650,
            "V1 and V2 are monthly adaptations refitted on the same disclosures. All eight rules use month-end fund NAV returns and a fee of five basis points per dollar traded. Drawdowns use monthly observations. Sharpe assumes zero interest on cash.",
        )
        para(
            710,
            f"Without trading costs, momentum returned {s['costs']['momentum']['0']:.2%} and V3 returned {s['costs']['v3']['0']:.2%}. The ordering depends on the fee assumption.",
        )
        finish()
        start(
            2,
            "What was known at the decision?",
            "Point-in-time audit    /    319 original filings    /    July 2019 – September 2026 return data",
        )
        txt(36, 137, "01    Reconstruct the information available", 12, teal, True)
        para(
            164,
            "A filing becomes eligible at midnight in New York after one full calendar day following the later of filing and acceptance. A quarter enters the joint history only after all 11 reports qualify. Models fit annually and can train only on disclosed outcomes.",
        )
        o = s["months"][0]
        table(
            224,
            [44, 312, 553],
            [
                ["First evaluation decision", "Date", "Role"],
                ["Latest return month", o["asof"], "Published inputs"],
                ["Joint reports eligible", o["available"][:10], "All funds available"],
                ["Allocation fixed", o["cut"][:10], "Before execution"],
                ["Month-end entry", o["entry"][:10], "Simulated NAV"],
                [
                    "January result available",
                    o["outcome_available"][:10],
                    "Later outcome only",
                ],
            ],
        )
        para(
            371,
            f"All {sum(len(z['decisions']) for z in a['checks'].values())} decisions, including development, were rebuilt with later filings removed. The largest target weight difference was {max(z['max_weight_error'] for z in a['checks'].values()):.2e}. A separate holdings ledger reconciled all eight strategies.",
        )
        txt(
            36, 430, "02    Separate forecasting from the portfolio mix", 12, teal, True
        )
        para(
            457,
            "V3 allocates 40% to equal weights, 40% to momentum and 20% to a constrained rank model. The primary test turns off the forecast and retains the allocation rules. The risk-adjusted measure is 12 × (mean monthly return − 2.5 × monthly sample variance).",
        )
        rect(36, 516, 528, 70, light)
        txt(48, 527, f"{ci['effect']:+.1f} bp", 20, teal, True)
        txt(49, 558, "V3 minus signal off", 9, sub)
        txt(270, 527, f"[ {ci['low']:+.1f},  {ci['high']:+.1f} ] bp", 20, ink, True)
        txt(271, 558, "95% paired block interval", 9, sub)
        para(
            603,
            f"Across 5,000 resamples of three-month blocks, the interval includes zero. Mean rank correlation was {m['v3']['ic']:.3f}. The sample does not establish reliable predictive skill.",
        )
        txt(36, 659, "03    Limits of the evidence", 12, teal, True)
        para(
            685,
            "The evaluation has only 11 distinct quarterly information sets. Filings are delayed, monthly returns are rounded, and observed NAV is an idealized execution price. Intramonth drawdowns, spreads, market impact and taxes remain outside the study.",
        )
        finish()
