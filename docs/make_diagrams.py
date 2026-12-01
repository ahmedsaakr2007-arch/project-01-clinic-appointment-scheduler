"""Regenerate the four diagrams of MediSlot.

    python docs/make_diagrams.py

Use case, activity and data flow diagrams are drawn with Graphviz (`dot`);
the sequence diagram is drawn with matplotlib. Requires: graphviz, matplotlib.
The rendered PNGs are already included in docs/, so this script is optional.
"""

from __future__ import annotations

import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = HERE

FONT = "DejaVu Sans"

USE_CASE = f"""
digraph usecase {{
  rankdir=LR; splines=true; nodesep=0.35; ranksep=1.1;
  bgcolor="white";
  node [fontname="{FONT}", fontsize=11];
  edge [fontname="{FONT}", fontsize=9, color="#54657a"];

  receptionist [label="Receptionist", shape=box, style="rounded,filled",
                fillcolor="#e8f1fb", color="#2c3e50", width=1.4];
  doctor       [label="Doctor", shape=box, style="rounded,filled",
                fillcolor="#e8f1fb", color="#2c3e50", width=1.4];
  admin        [label="Clinic admin", shape=box, style="rounded,filled",
                fillcolor="#e8f1fb", color="#2c3e50", width=1.4];

  subgraph cluster_sys {{
    label="MediSlot system"; style="rounded"; color="#2c3e50"; fontcolor="#2c3e50";
    fontsize=13; margin=18;
    uc_register [label="Register patient", shape=ellipse, style="dashed,filled", fillcolor="#ffffff"];
    uc_book     [label="Book appointment", shape=ellipse, style="dashed,filled", fillcolor="#ffffff"];
    uc_check    [label="Check slot conflicts", shape=ellipse, style="dashed,filled", fillcolor="#f7f7f7"];
    uc_cancel   [label="Cancel appointment", shape=ellipse, style="dashed,filled", fillcolor="#ffffff"];
    uc_day      [label="View day schedule", shape=ellipse, style="dashed,filled", fillcolor="#ffffff"];
    uc_note     [label="Add visit note", shape=ellipse, style="dashed,filled", fillcolor="#ffffff"];
    uc_shift    [label="Manage doctors\\nand shifts", shape=ellipse, style="dashed,filled", fillcolor="#ffffff"];
    uc_csv      [label="Export daily CSV", shape=ellipse, style="dashed,filled", fillcolor="#ffffff"];
  }}

  receptionist -> uc_register;
  receptionist -> uc_book;
  receptionist -> uc_cancel;
  receptionist -> uc_day;
  doctor -> uc_day;
  doctor -> uc_note;
  admin -> uc_shift;
  admin -> uc_csv;

  uc_book   -> uc_check [style=dashed, arrowhead=vee, label="<<include>>"];
  uc_cancel -> uc_check [style=dashed, arrowhead=vee, label="<<include>>"];
}}
"""

DFD = f"""
digraph dfd {{
  rankdir=LR; nodesep=0.5; ranksep=1.0; bgcolor="white";
  node [fontname="{FONT}", fontsize=10];
  edge [fontname="{FONT}", fontsize=8, color="#54657a"];

  e1 [label="E1 Receptionist", shape=box, style="filled", fillcolor="#e8f1fb", color="#2c3e50"];
  e2 [label="E2 Doctor", shape=box, style="filled", fillcolor="#e8f1fb", color="#2c3e50"];
  e3 [label="E3 Clinic admin", shape=box, style="filled", fillcolor="#e8f1fb", color="#2c3e50"];

  p1 [label="P1\\nManage patients\\nand doctors", shape=circle, style="filled", fillcolor="#fff8e1", color="#b7791f", width=1.7];
  p2 [label="P2\\nBook / cancel\\nappointment", shape=circle, style="filled", fillcolor="#fff8e1", color="#b7791f", width=1.7];
  p3 [label="P3\\nRecord visit\\nnotes", shape=circle, style="filled", fillcolor="#fff8e1", color="#b7791f", width=1.5];
  p4 [label="P4\\nSchedule\\nreports", shape=circle, style="filled", fillcolor="#fff8e1", color="#b7791f", width=1.4];

  d1 [label="D1 Doctors", shape=cylinder, style="filled", fillcolor="#eafaf1", color="#1e8449"];
  d2 [label="D2 Appointments", shape=cylinder, style="filled", fillcolor="#eafaf1", color="#1e8449"];
  d3 [label="D3 Patients", shape=cylinder, style="filled", fillcolor="#eafaf1", color="#1e8449"];
  d4 [label="D4 Visit notes", shape=cylinder, style="filled", fillcolor="#eafaf1", color="#1e8449"];

  e1 -> p1 [label="patient details"];
  e3 -> p1 [label="doctor data"];
  e1 -> p2 [label="booking request"];
  p1 -> d3 [label="new patient"];
  p1 -> d1 [label="save doctor\\nshift hours"];
  p2 -> d2 [label="new appointment"];
  d2 -> p2 [label="existing slots"];
  d1 -> p2 [label="shift hours"];
  d3 -> p2 [label="patient record"];
  e2 -> p3 [label="visit note"];
  p3 -> d4 [label="note"];
  p3 -> d3 [label="diagnosis"];
  d2 -> p4 [label="appointments"];
  p4 -> e3 [label="CSV report"];
  p4 -> e1 [label="day schedule"];
}}
"""


def render_dot(source: str, name: str) -> str:
    dot_path = os.path.join(OUT, f"{name}.dot")
    png_path = os.path.join(OUT, f"{name}.png")
    with open(dot_path, "w", encoding="utf-8") as fh:
        fh.write(source)
    subprocess.run(["dot", "-Tpng", "-Gdpi=120", dot_path, "-o", png_path], check=True)
    return png_path


def render_activity() -> str:
    """Swimlane activity diagram: actor/UI, logic tier, data tier."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import (Circle, FancyArrowPatch, FancyBboxPatch,
                                    Polygon, Rectangle)

    cols = {"ui": 2.0, "logic": 6.0, "data": 10.0}
    fig, ax = plt.subplots(figsize=(11, 8.6))
    ax.set_xlim(0, 12)
    ax.set_ylim(0.6, 12.2)
    ax.axis("off")

    for key, label, colour in (("ui", "Actor and UI tier", "#e8f1fb"),
                               ("logic", "Logic tier", "#fff8e1"),
                               ("data", "Data tier", "#eafaf1")):
        x = cols[key]
        ax.add_patch(Rectangle((x - 1.95, 1.0), 3.9, 10.4, facecolor=colour,
                               edgecolor="#2c3e50", alpha=0.35, zorder=0))
        ax.text(x, 11.65, label, ha="center", va="center", fontsize=11,
                color="#2c3e50")

    def box(x, y, text, fill="#ffffff", edge="#54657a", colour="#1b2631", w=3.0, h=0.62):
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                    boxstyle="round,pad=0.06,rounding_size=0.12",
                                    facecolor=fill, edgecolor=edge, linewidth=1.1, zorder=2))
        ax.text(x, y, text, ha="center", va="center", fontsize=9, color=colour, zorder=3)

    def decision(x, y, text, w=1.9, h=1.0):
        ax.add_patch(Polygon([[x, y + h / 2], [x + w / 2, y], [x, y - h / 2],
                              [x - w / 2, y]], closed=True, facecolor="#fff8e1",
                             edgecolor="#b7791f", linewidth=1.1, zorder=2))
        ax.text(x, y, text, ha="center", va="center", fontsize=8.5, zorder=3)

    def arrow(p1, p2, text="", colour="#54657a", dashed=False, rad=0.0, tx=0.0, ty=0.12):
        ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=11,
                                     color=colour, linewidth=1.1, zorder=1,
                                     linestyle="--" if dashed else "-",
                                     connectionstyle=f"arc3,rad={rad}"))
        if text:
            ax.text((p1[0] + p2[0]) / 2 + tx, (p1[1] + p2[1]) / 2 + ty, text,
                    fontsize=8, color=colour, ha="center")

    ui, logic, data = cols["ui"], cols["logic"], cols["data"]
    ax.add_patch(Circle((ui, 10.9), 0.16, facecolor="#2c3e50", edgecolor="#2c3e50", zorder=3))

    box(ui, 10.1, "Fill form: doctor,\npatient, date, slot")
    box(ui, 9.2, "Click Book appointment")
    box(logic, 8.3, "Validate required\nfields and types")
    decision(logic, 7.3, "Input valid?")
    box(ui, 7.3, "Show error: missing\nor wrong input", fill="#fdecea",
        edge="#c0392b", colour="#c0392b")
    box(data, 6.3, "Query doctor shift\nand slot conflicts")
    decision(logic, 5.3, "Slot free and\ninside shift?", w=2.3)
    box(ui, 5.3, "Show error: slot taken\nor outside shift", fill="#fdecea",
        edge="#c0392b", colour="#c0392b")
    box(logic, 4.3, "Create Appointment\n(status booked)")
    box(data, 3.4, "INSERT appointment,\ncommit")
    box(ui, 2.6, "Show Info and refresh\nthe day table")
    ax.add_patch(Circle((ui, 1.7), 0.2, facecolor="white", edgecolor="#2c3e50",
                        linewidth=2, zorder=3))
    ax.add_patch(Circle((ui, 1.7), 0.12, facecolor="#2c3e50", edgecolor="#2c3e50", zorder=3))

    arrow((ui, 10.74), (ui, 10.41))
    arrow((ui, 9.79), (ui, 9.51))
    arrow((ui + 0.3, 9.0), (logic - 0.4, 8.5), rad=-0.15)
    arrow((logic, 7.99), (logic, 7.80))
    arrow((logic - 0.95, 7.3), (ui + 1.5, 7.3), text="No", tx=0, ty=0.12)
    arrow((logic + 0.6, 7.05), (data - 1.2, 6.55), text="Yes", rad=-0.15, tx=0.3, ty=0.2)
    arrow((data, 5.99), (logic + 0.6, 5.55), rad=-0.15)
    arrow((logic - 1.15, 5.3), (ui + 1.5, 5.3), text="No")
    arrow((logic, 4.8), (logic, 4.61), text="Yes", tx=0.3, ty=0.0)
    arrow((logic + 0.6, 4.05), (data - 1.0, 3.6), rad=-0.15)
    arrow((data - 0.4, 3.1), (ui + 0.9, 2.75), rad=-0.15)
    arrow((ui, 2.29), (ui, 1.91))
    arrow((ui - 1.5, 7.0), (ui - 1.5, 1.9), dashed=True, rad=0.0)
    arrow((ui - 1.5, 5.0), (ui - 1.5, 1.9), dashed=True)

    ax.text(0.2, 11.95, "MediSlot - booking a visit (activity)", fontsize=13,
            color="#2c3e50")
    path = os.path.join(OUT, "02-activity-diagram.png")
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)
    return path


def render_sequence() -> str:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, Rectangle

    actors = ["User", "UI (Gradio)", "Service", "Database"]
    xs = [1, 4, 7, 10]

    fig, ax = plt.subplots(figsize=(11, 7.6))
    ax.set_xlim(0, 11.4)
    ax.set_ylim(0.4, 11.8)
    ax.axis("off")

    for x, name in zip(xs, actors):
        ax.add_patch(Rectangle((x - 0.85, 10.75), 1.7, 0.6, facecolor="#e8f1fb",
                               edgecolor="#2c3e50"))
        ax.text(x, 11.05, name, ha="center", va="center", fontsize=10)
        ax.plot([x, x], [1.0, 10.75], linestyle="--", color="#8899aa", linewidth=1)

    def msg(y, x1, x2, text, dashed=False, color="#2c3e50"):
        arrow = FancyArrowPatch((x1, y), (x2, y), arrowstyle="-|>", mutation_scale=12,
                                color=color, linestyle="--" if dashed else "-",
                                linewidth=1.2)
        ax.add_patch(arrow)
        ax.text((x1 + x2) / 2, y + 0.1, text, ha="center", va="bottom", fontsize=8.5,
                color=color)

    msg(10.2, xs[0], xs[1], "Fill form, click Book appointment")
    msg(9.6, xs[1], xs[2], "book(doctor, patient, slot)")
    msg(9.0, xs[2], xs[2] + 0.9, "validate input", color="#7f8c8d")
    msg(8.4, xs[2], xs[3], "query shift + slot conflicts")
    msg(7.9, xs[3], xs[2], "rows found / none", dashed=True)

    ax.add_patch(Rectangle((0.35, 5.15), 10.4, 2.05, fill=False, linestyle="--",
                           edgecolor="#b7791f", linewidth=1.2))
    ax.text(0.45, 7.31, "alt  [rule broken: slot taken or outside shift]",
            fontsize=8.5, color="#b7791f")
    msg(6.7, xs[2], xs[2] + 1.2, "raise ValidationError", color="#c0392b")
    msg(6.0, xs[2], xs[1], "gr.Error: Slot taken or outside shift", dashed=True,
        color="#c0392b")
    msg(5.45, xs[1], xs[0], "red error toast", dashed=True, color="#c0392b")

    ax.add_patch(Rectangle((0.35, 1.0), 10.4, 3.85, fill=False, linestyle="--",
                           edgecolor="#1e8449", linewidth=1.2))
    ax.text(0.45, 4.95, "[rule ok]", fontsize=8.5, color="#1e8449")
    msg(4.4, xs[2], xs[3], "INSERT appointment, commit")
    msg(3.8, xs[3], xs[2], "row id", dashed=True)
    msg(3.1, xs[2], xs[1], "result object", dashed=True)
    msg(2.4, xs[1], xs[0], "gr.Info + refreshed day table", dashed=True)

    ax.text(0.35, 11.5, "MediSlot - booking a visit (sequence)", fontsize=13,
            color="#2c3e50")
    path = os.path.join(OUT, "03-sequence-diagram.png")
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)
    return path


if __name__ == "__main__":
    print(render_dot(USE_CASE, "01-use-case-diagram"))
    print(render_activity())
    print(render_sequence())
    print(render_dot(DFD, "04-data-flow-diagram"))
