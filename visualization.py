"""Modul pembuatan visualisasi interaktif menggunakan Bokeh."""

from __future__ import annotations

import os
from typing import Any

from bokeh.embed import components
from bokeh.models import (
    BasicTicker,
    ColorBar,
    ColumnDataSource,
    DatetimeTickFormatter,
    HoverTool,
    LinearColorMapper,
    NumeralTickFormatter,
    Span,
)
from bokeh.plotting import figure
from bokeh.resources import CDN, INLINE
from bokeh.transform import transform


INDIGO_PRIMARY = "#4f46e5"
INDIGO_SOFT = "#6366f1"
GREEN_POSITIVE = "#10b981"
AMBER_NEGATIVE = "#f59e0b"
SLATE_NEUTRAL = "#64748b"
GRID_COLOR = "#e2e8f0"
TEXT_COLOR = "#1e293b"
SUBTEXT_COLOR = "#64748b"


def _apply_clean_style(plot: figure) -> figure:
    """Menerapkan gaya visual BI minimalis yang konsisten pada grafik Bokeh."""
    plot.background_fill_color = "#ffffff"
    plot.border_fill_color = "#ffffff"
    plot.outline_line_color = None
    plot.toolbar.logo = None
    plot.toolbar.autohide = True

    plot.title.text_font = "Inter, system-ui, sans-serif"
    plot.title.text_font_size = "13pt"
    plot.title.text_font_style = "bold"
    plot.title.text_color = TEXT_COLOR

    plot.xaxis.axis_label_text_font = "Inter, system-ui, sans-serif"
    plot.yaxis.axis_label_text_font = "Inter, system-ui, sans-serif"
    plot.xaxis.major_label_text_font = "Inter, system-ui, sans-serif"
    plot.yaxis.major_label_text_font = "Inter, system-ui, sans-serif"

    plot.xaxis.axis_label_text_color = SUBTEXT_COLOR
    plot.yaxis.axis_label_text_color = SUBTEXT_COLOR
    plot.xaxis.major_label_text_color = TEXT_COLOR
    plot.yaxis.major_label_text_color = TEXT_COLOR
    plot.xaxis.axis_line_color = GRID_COLOR
    plot.yaxis.axis_line_color = GRID_COLOR
    plot.xaxis.major_tick_line_color = GRID_COLOR
    plot.yaxis.major_tick_line_color = GRID_COLOR

    plot.xgrid.grid_line_color = GRID_COLOR
    plot.ygrid.grid_line_color = GRID_COLOR
    plot.xgrid.grid_line_alpha = 0.6
    plot.ygrid.grid_line_alpha = 0.6
    return plot


def get_bokeh_resources() -> str:
    """Mengembalikan tag JS Bokeh (CDN default untuk performa, atau INLINE via env)."""
    mode = os.environ.get("BOKEH_RESOURCES", "cdn").strip().lower()
    return INLINE.render_js() if mode == "inline" else CDN.render_js()


def build_top_products_chart(
    top_data: dict[str, Any],
    height: int = 320,
    stretch_both: bool = False,
    show_title: bool = True,
):
    """1. Bar Chart: Top 10 produk paling sering dibeli."""
    if not top_data.get("available") or not top_data.get("items"):
        return None

    items = top_data["items"]
    products = [item["product"] for item in items]
    supports_pct = [round(item["support"] * 100, 2) for item in items]
    counts_display = [
        f"{item['count']:,}".replace(",", ".") if item["count"] is not None else "Tidak tersedia (dari itemset)"
        for item in items
    ]

    source = ColumnDataSource(
        data={
            "product": products,
            "support_pct": supports_pct,
            "count_label": counts_display,
        }
    )

    fig_kwargs: dict[str, Any] = {
        "x_range": products,
        "sizing_mode": "stretch_both" if stretch_both else "stretch_width",
        "tools": "pan,box_zoom,reset,save",
    }
    if not stretch_both:
        fig_kwargs["height"] = height
    if show_title and not stretch_both:
        fig_kwargs["title"] = "Top 10 Produk Paling Sering Dibeli"

    p = figure(**fig_kwargs)
    p.vbar(
        x="product",
        top="support_pct",
        width=0.62,
        source=source,
        fill_color=INDIGO_PRIMARY,
        line_color=INDIGO_PRIMARY,
        hover_fill_color=INDIGO_SOFT,
        border_radius=4,
    )
    p.add_tools(
        HoverTool(
            tooltips=[
                ("Produk", "@product"),
                ("Support", "@support_pct{0.00}%"),
                ("Jumlah Transaksi", "@count_label"),
            ]
        )
    )
    p.xaxis.major_label_orientation = 0.55
    p.yaxis.axis_label = "Support (%)"
    p.y_range.start = 0
    p.xgrid.grid_line_color = None
    return _apply_clean_style(p)


def build_daily_trend_chart(
    trend_data: dict[str, Any],
    height: int = 320,
    stretch_both: bool = False,
    show_title: bool = True,
):
    """4. Line Chart: Tren transaksi berdasarkan tanggal."""
    if not trend_data.get("available") or not trend_data.get("items"):
        return None

    items = trend_data["items"]
    source = ColumnDataSource(
        data={
            "timestamp": [item["timestamp"] for item in items],
            "date_str": [item["date"] for item in items],
            "transaction_count": [item["transaction_count"] for item in items],
            "unique_customers": [item["unique_customers"] for item in items],
        }
    )

    fig_kwargs: dict[str, Any] = {
        "x_axis_type": "datetime",
        "sizing_mode": "stretch_both" if stretch_both else "stretch_width",
        "tools": "pan,wheel_zoom,box_zoom,reset,save",
    }
    if not stretch_both:
        fig_kwargs["height"] = height
    if show_title and not stretch_both:
        fig_kwargs["title"] = "Tren Jumlah Transaksi Harian"

    p = figure(**fig_kwargs)
    p.varea(
        x="timestamp",
        y1=0,
        y2="transaction_count",
        source=source,
        fill_color=INDIGO_PRIMARY,
        fill_alpha=0.1,
    )
    p.line(
        x="timestamp",
        y="transaction_count",
        source=source,
        line_width=2.5,
        line_color=INDIGO_PRIMARY,
    )
    p.scatter(
        x="timestamp",
        y="transaction_count",
        source=source,
        size=5,
        fill_color="#ffffff",
        line_color=INDIGO_PRIMARY,
        line_width=1.5,
        hover_fill_color=GREEN_POSITIVE,
    )
    p.add_tools(
        HoverTool(
            tooltips=[
                ("Tanggal", "@date_str"),
                ("Jumlah Transaksi", "@transaction_count{0,0}"),
                ("Pelanggan Unik", "@unique_customers{0,0}"),
            ]
        )
    )
    p.xaxis.formatter = DatetimeTickFormatter(days="%d %b %Y", months="%b %Y")
    p.yaxis.axis_label = "Jumlah Transaksi"
    p.y_range.start = 0
    return _apply_clean_style(p)


def build_support_confidence_scatter(
    rules_df, height: int = 320, show_title: bool = True
):
    """2. Scatter Plot: Hubungan Support dan Confidence."""
    if rules_df is None or rules_df.empty:
        return None

    colors = []
    sizes = []
    for lift_val in rules_df["lift"]:
        if abs(lift_val - 1.0) < 1e-6:
            colors.append(SLATE_NEUTRAL)
        elif lift_val > 1.0:
            colors.append(GREEN_POSITIVE)
        else:
            colors.append(AMBER_NEGATIVE)
        sizes.append(max(10.0, min(26.0, float(lift_val) * 6.5)))

    source = ColumnDataSource(
        data={
            "rule": [
                f"{a} → {c}"
                for a, c in zip(rules_df["antecedents"], rules_df["consequents"])
            ],
            "support_pct": [round(float(v) * 100, 2) for v in rules_df["support"]],
            "confidence_pct": [round(float(v) * 100, 2) for v in rules_df["confidence"]],
            "lift": [round(float(v), 2) for v in rules_df["lift"]],
            "assoc_type": list(rules_df["association_type"]),
            "color": colors,
            "size": sizes,
        }
    )

    fig_kwargs: dict[str, Any] = {
        "height": height,
        "sizing_mode": "stretch_width",
        "tools": "pan,wheel_zoom,box_zoom,reset,save",
    }
    if show_title:
        fig_kwargs["title"] = "Hubungan Support vs Confidence (Ukuran & Warna = Lift)"

    p = figure(**fig_kwargs)
    p.scatter(
        x="support_pct",
        y="confidence_pct",
        size="size",
        fill_color="color",
        line_color="#ffffff",
        line_width=1.5,
        fill_alpha=0.85,
        source=source,
    )
    p.add_tools(
        HoverTool(
            tooltips=[
                ("Aturan", "@rule"),
                ("Support", "@support_pct{0.00}%"),
                ("Confidence", "@confidence_pct{0.00}%"),
                ("Lift", "@lift{0.00}"),
                ("Asosiasi", "@assoc_type"),
            ]
        )
    )
    p.xaxis.axis_label = "Support (%)"
    p.yaxis.axis_label = "Confidence (%)"
    p.xaxis[0].formatter = NumeralTickFormatter(format="0.00")
    p.yaxis[0].formatter = NumeralTickFormatter(format="0.00")
    return _apply_clean_style(p)


def build_top_rules_lift_chart(
    rules_df, limit: int = 12, height: int = 320, show_title: bool = True
):
    """3. Horizontal Bar Chart: Top Association Rules berdasarkan Lift."""
    if rules_df is None or rules_df.empty:
        return None

    top_df = rules_df.sort_values(by=["lift", "confidence"], ascending=False).head(limit)
    # Balik urutan agar peringkat #1 berada di bagian atas
    top_df = top_df.iloc[::-1].reset_index(drop=True)

    labels = [
        f"{a} → {c}" for a, c in zip(top_df["antecedents"], top_df["consequents"])
    ]
    colors = [
        GREEN_POSITIVE if float(l) > 1.0 else (SLATE_NEUTRAL if abs(float(l) - 1.0) < 1e-6 else AMBER_NEGATIVE)
        for l in top_df["lift"]
    ]

    source = ColumnDataSource(
        data={
            "rule": labels,
            "lift": [round(float(v), 3) for v in top_df["lift"]],
            "confidence_pct": [round(float(v) * 100, 2) for v in top_df["confidence"]],
            "support_pct": [round(float(v) * 100, 2) for v in top_df["support"]],
            "color": colors,
        }
    )

    fig_kwargs: dict[str, Any] = {
        "y_range": labels,
        "height": height,
        "sizing_mode": "stretch_width",
        "tools": "pan,box_zoom,reset,save",
    }
    if show_title:
        fig_kwargs["title"] = "Top Association Rules Berdasarkan Lift"

    p = figure(**fig_kwargs)
    bar_height = 0.36 if len(top_df) <= 3 else 0.55
    p.hbar(
        y="rule",
        right="lift",
        height=bar_height,
        source=source,
        fill_color="color",
        line_color="color",
        border_radius=4,
    )
    baseline = Span(
        location=1.0,
        dimension="height",
        line_color=SLATE_NEUTRAL,
        line_dash="dashed",
        line_width=1.5,
    )
    p.add_layout(baseline)
    p.add_tools(
        HoverTool(
            tooltips=[
                ("Aturan", "@rule"),
                ("Lift", "@lift{0.00}"),
                ("Confidence", "@confidence_pct{0.00}%"),
                ("Support", "@support_pct{0.00}%"),
            ]
        )
    )
    p.xaxis.axis_label = "Nilai Lift (Garis Putus = 1.0)"
    p.x_range.start = 0
    p.ygrid.grid_line_color = None
    return _apply_clean_style(p)


def build_cooccurrence_heatmap(
    matrix_data: dict[str, Any], height: int = 420, show_title: bool = True
):
    """5. Heatmap: Hubungan frekuensi kemunculan pasangan produk."""
    if not matrix_data.get("available") or not matrix_data.get("cells"):
        return None

    products = matrix_data["products"]
    cells = matrix_data["cells"]
    non_diag_vals = [c["support_pct"] for c in cells if not c["is_diagonal"]]
    max_val = max(non_diag_vals) if non_diag_vals and max(non_diag_vals) > 0 else 10.0

    source = ColumnDataSource(
        data={
            "x": [c["x"] for c in cells],
            "y": [c["y"] for c in cells],
            "support_pct": [c["support_pct"] for c in cells],
        }
    )

    palette = [
        "#f8fafc",
        "#eef2ff",
        "#e0e7ff",
        "#c7d2fe",
        "#a5b4fc",
        "#818cf8",
        "#6366f1",
        "#4f46e5",
        "#4338ca",
    ]
    mapper = LinearColorMapper(palette=palette, low=0, high=max(max_val, 1.0))

    fig_kwargs: dict[str, Any] = {
        "x_range": products,
        "y_range": list(reversed(products)),
        "height": height,
        "sizing_mode": "stretch_width",
        "tools": "hover,save,reset",
        "tooltips": [
            ("Produk X", "@x"),
            ("Produk Y", "@y"),
            ("Support Bersama", "@support_pct{0.00}%"),
        ],
    }
    if show_title:
        fig_kwargs["title"] = "Heatmap Ko-okurensi Pasangan Produk (Support %)"

    p = figure(**fig_kwargs)
    p.rect(
        x="x",
        y="y",
        width=1,
        height=1,
        source=source,
        fill_color=transform("support_pct", mapper),
        line_color="#ffffff",
        line_width=1,
    )
    color_bar = ColorBar(
        color_mapper=mapper,
        ticker=BasicTicker(desired_num_ticks=5),
        label_standoff=8,
        border_line_color=None,
        location=(0, 0),
        title="Support %",
    )
    p.add_layout(color_bar, "right")
    p.xaxis.major_label_orientation = 0.75
    p.xgrid.grid_line_color = None
    p.ygrid.grid_line_color = None
    return _apply_clean_style(p)


def render_charts(charts: dict[str, Any]) -> dict[str, dict[str, str] | None]:
    """Mengonversi dictionary objek figure Bokeh menjadi pasangan script & div HTML."""
    valid_plots = {key: plot for key, plot in charts.items() if plot is not None}
    rendered: dict[str, dict[str, str] | None] = {key: None for key in charts}
    if not valid_plots:
        return rendered

    script, divs = components(valid_plots)
    return {
        "__script__": script,
        "divs": {key: divs.get(key) for key in charts},
    }
