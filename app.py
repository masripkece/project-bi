"""Aplikasi utama Flask untuk Market Basket Analysis Business Intelligence Dashboard."""

from __future__ import annotations

import io
import os
import threading
from typing import Any

from flask import (
    Flask,
    jsonify,
    render_template,
    request,
    send_file,
)

from apriori_engine import MarketBasketEngine
from config import Config
from visualization import (
    build_cooccurrence_heatmap,
    build_daily_trend_chart,
    build_support_confidence_scatter,
    build_top_products_chart,
    build_top_rules_lift_chart,
    get_bokeh_resources,
    render_charts,
)


def create_app() -> Flask:
    """Factory function untuk inisialisasi aplikasi Flask."""
    app = Flask(__name__)
    app.config.from_object(Config)

    engine = MarketBasketEngine(
        products_csv_path=app.config["PRODUCTS_CSV"],
        itemsets_csv_path=app.config["FREQUENT_ITEMSETS_CSV"],
        rules_csv_path=app.config["ASSOCIATION_RULES_CSV"],
    )
    engine_lock = threading.RLock()

    @app.template_filter("fmt_int")
    def fmt_int(value: Any) -> str:
        if value is None:
            return "Belum tersedia"
        try:
            return f"{int(value):,}".replace(",", ".")
        except (TypeError, ValueError):
            return str(value)

    @app.template_filter("fmt_pct")
    def fmt_pct(value: Any, decimals: int = 2) -> str:
        if value is None:
            return "-"
        try:
            return f"{float(value) * 100:.{decimals}f}%".replace(".", ",")
        except (TypeError, ValueError):
            return "-"

    @app.template_filter("fmt_num")
    def fmt_num(value: Any, decimals: int = 2) -> str:
        if value is None:
            return "-"
        try:
            return f"{float(value):.{decimals}f}".replace(".", ",")
        except (TypeError, ValueError):
            return "-"

    @app.context_processor
    def inject_globals() -> dict[str, Any]:
        with engine_lock:
            stats = engine.get_overview_stats()
        return {
            "global_stats": stats,
            "default_min_support": app.config["DEFAULT_MIN_SUPPORT"],
            "default_min_confidence": app.config["DEFAULT_MIN_CONFIDENCE"],
        }

    # -------------------------
    # Halaman Web (UI Routes)
    # -------------------------

    def _render_dashboard(template_name: str):
        with engine_lock:
            stats = engine.get_overview_stats()
            top_products = engine.get_top_products(limit=10)
            daily_trend = engine.get_daily_trend()
            cooccurrence = engine.get_cooccurrence_matrix(top_n=12)
            rules_df = engine.association_rules_df.copy()

        charts_bundle = render_charts(
            {
                "trend_chart": build_daily_trend_chart(daily_trend, height=310, show_title=False),
                "top_products_chart": build_top_products_chart(top_products, height=310, show_title=False),
                "scatter_chart": build_support_confidence_scatter(rules_df, height=310, show_title=False),
                "lift_chart": build_top_rules_lift_chart(rules_df, limit=10, height=310, show_title=False),
                "heatmap_chart": build_cooccurrence_heatmap(cooccurrence, height=410, show_title=False),
            }
        )
        return render_template(
            template_name,
            active_page="dashboard",
            page_title="Dashboard Overview",
            page_subtitle="Ringkasan performa transaksi, hasil Apriori, dan visualisasi interaktif",
            stats=stats,
            top_products=top_products,
            daily_trend=daily_trend,
            cooccurrence=cooccurrence,
            bokeh_js=get_bokeh_resources(),
            chart_script=charts_bundle.get("__script__", ""),
            chart_divs=charts_bundle.get("divs", {}),
        )

    @app.route("/")
    def index():
        return _render_dashboard("index.html")

    @app.route("/dashboard")
    def dashboard():
        return _render_dashboard("dashboard.html")

    @app.route("/transactions")
    def transactions_page():
        with engine_lock:
            stats = engine.get_overview_stats()
        return render_template(
            "transactions.html",
            active_page="transactions",
            page_title="Data Transaksi",
            page_subtitle="Unggah, validasi, dan eksplorasi dataset transaksi produk",
            stats=stats,
        )

    @app.route("/analysis")
    def analysis_page():
        with engine_lock:
            stats = engine.get_overview_stats()
            preview_rules = engine.query_rules(page=1, per_page=10)["items"]
        return render_template(
            "analysis.html",
            active_page="analysis",
            page_title="Analisis Apriori",
            page_subtitle="Konfigurasi parameter Support dan Confidence untuk membentuk aturan asosiasi",
            stats=stats,
            preview_rules=preview_rules,
        )

    @app.route("/itemsets")
    def itemsets_page():
        with engine_lock:
            stats = engine.get_overview_stats()
            initial_itemsets = engine.query_itemsets(page=1, per_page=25)
        return render_template(
            "itemsets.html",
            active_page="itemsets",
            page_title="Frequent Itemsets",
            page_subtitle="Daftar kombinasi produk yang sering muncul bersamaan beserta peringkat Support",
            stats=stats,
            initial_itemsets=initial_itemsets,
        )

    @app.route("/rules")
    def rules_page():
        with engine_lock:
            stats = engine.get_overview_stats()
            initial_rules = engine.query_rules(page=1, per_page=25)
        return render_template(
            "rules.html",
            active_page="rules",
            page_title="Association Rules",
            page_subtitle="Evaluasi aturan asosiasi berdasarkan metrik Support, Confidence, dan Lift",
            stats=stats,
            initial_rules=initial_rules,
        )

    @app.route("/visualization")
    def visualization_page():
        with engine_lock:
            stats = engine.get_overview_stats()
            top_products = engine.get_top_products(limit=10)
            daily_trend = engine.get_daily_trend()
            cooccurrence = engine.get_cooccurrence_matrix(top_n=12)
            rules_df = engine.association_rules_df.copy()

        charts_bundle = render_charts(
            {
                "top_products_chart": build_top_products_chart(top_products, height=340, show_title=False),
                "scatter_chart": build_support_confidence_scatter(rules_df, height=340, show_title=False),
                "lift_chart": build_top_rules_lift_chart(rules_df, limit=12, height=340, show_title=False),
                "trend_chart": build_daily_trend_chart(daily_trend, height=340, show_title=False),
                "heatmap_chart": build_cooccurrence_heatmap(cooccurrence, height=440, show_title=False),
            }
        )
        return render_template(
            "visualization.html",
            active_page="visualization",
            page_title="Visualisasi Interaktif",
            page_subtitle="Eksplorasi visual pola pembelian menggunakan grafik Bokeh berbasis data aktual",
            stats=stats,
            top_products=top_products,
            daily_trend=daily_trend,
            cooccurrence=cooccurrence,
            bokeh_js=get_bokeh_resources(),
            chart_script=charts_bundle.get("__script__", ""),
            chart_divs=charts_bundle.get("divs", {}),
        )

    @app.route("/recommendation")
    def recommendation_page():
        with engine_lock:
            stats = engine.get_overview_stats()
            recommendations = engine.generate_recommendations()
        return render_template(
            "recommendation.html",
            active_page="recommendation",
            page_title="Rekomendasi Bisnis",
            page_subtitle="Penerjemahan hasil Association Rules menjadi strategi ritel yang terukur",
            stats=stats,
            recommendations=recommendations,
        )

    @app.route("/report")
    def report_page():
        with engine_lock:
            stats = engine.get_overview_stats()
            recommendations = engine.generate_recommendations()
            top_products = engine.get_top_products(limit=10)
            top_itemsets = engine.query_itemsets(item_count="2", page=1, per_page=10)
            top_rules = engine.query_rules(page=1, per_page=15)
        return render_template(
            "report.html",
            active_page="report",
            page_title="Laporan & Ekspor",
            page_subtitle="Unduh hasil analisis dalam format CSV atau cetak ringkasan laporan BI",
            stats=stats,
            recommendations=recommendations,
            top_products=top_products,
            top_itemsets=top_itemsets,
            top_rules=top_rules,
        )

    # -------------------------
    # API & Export Endpoints
    # -------------------------

    @app.route("/health")
    def health():
        return jsonify({"status": "ok"}), 200

    @app.route("/api/overview")
    def api_overview():
        with engine_lock:
            return jsonify(engine.get_overview_stats())

    @app.route("/api/transactions/upload", methods=["POST"])
    def api_upload_transactions():
        if "file" not in request.files:
            return (
                jsonify({"success": False, "error": "Tidak ada file CSV yang dikirim."}),
                400,
            )

        uploaded_file = request.files["file"]
        filename = (uploaded_file.filename or "").strip()
        if not filename:
            return (
                jsonify({"success": False, "error": "Nama file tidak boleh kosong."}),
                400,
            )

        if not filename.lower().endswith(".csv"):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Format file harus berupa CSV (.csv).",
                    }
                ),
                400,
            )

        file_bytes = uploaded_file.read()
        try:
            with engine_lock:
                summary = engine.load_transactions_from_bytes(
                    file_bytes, source_label=f"Upload: {os.path.basename(filename)}"
                )
                stats = engine.get_overview_stats()
            return jsonify(
                {
                    "success": True,
                    "message": (
                        f"Dataset '{os.path.basename(filename)}' berhasil dimuat "
                        f"({summary['valid_transactions']:,} transaksi valid).".replace(",", ".")
                    ),
                    "summary": summary,
                    "stats": stats,
                }
            )
        except ValueError as exc:
            return jsonify({"success": False, "error": str(exc)}), 400
        except Exception as exc:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": f"Terjadi kesalahan saat memproses file CSV: {exc}",
                    }
                ),
                500,
            )

    @app.route("/api/transactions")
    def api_transactions():
        search = request.args.get("search", "")
        start_date = request.args.get("start_date", "")
        end_date = request.args.get("end_date", "")
        try:
            page = int(request.args.get("page", 1))
        except ValueError:
            page = 1
        try:
            per_page = int(request.args.get("per_page", 20))
        except ValueError:
            per_page = 20

        with engine_lock:
            result = engine.query_transactions(
                search=search,
                start_date=start_date,
                end_date=end_date,
                page=page,
                per_page=per_page,
            )
            result["stats"] = engine.get_overview_stats()
        return jsonify(result)

    @app.route("/api/apriori/run", methods=["POST"])
    def api_run_apriori():
        payload = request.get_json(silent=True) or {}
        try:
            min_support = float(payload.get("min_support", app.config["DEFAULT_MIN_SUPPORT"]))
            min_confidence = float(
                payload.get("min_confidence", app.config["DEFAULT_MIN_CONFIDENCE"])
            )
        except (TypeError, ValueError):
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Parameter Minimum Support dan Minimum Confidence harus berupa angka valid.",
                    }
                ),
                400,
            )

        max_len_raw = payload.get("max_len")
        max_len: int | None = None
        if max_len_raw not in (None, "", "all"):
            try:
                max_len = int(max_len_raw)
            except (TypeError, ValueError):
                return (
                    jsonify(
                        {
                            "success": False,
                            "error": "Panjang itemset maksimum harus berupa bilangan bulat.",
                        }
                    ),
                    400,
                )

        try:
            with engine_lock:
                meta = engine.run_apriori(
                    min_support=min_support,
                    min_confidence=min_confidence,
                    max_len=max_len,
                )
                stats = engine.get_overview_stats()
                top_rules = engine.query_rules(page=1, per_page=10)["items"]
            return jsonify(
                {
                    "success": True,
                    "message": (
                        f"Analisis Apriori selesai dalam {meta['execution_time_ms']} ms: "
                        f"{meta['total_itemsets']} frequent itemsets dan {meta['total_rules']} association rules."
                    ),
                    "meta": meta,
                    "stats": stats,
                    "top_rules": top_rules,
                }
            )
        except ValueError as exc:
            return jsonify({"success": False, "error": str(exc)}), 400
        except Exception as exc:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": f"Gagal menjalankan algoritma Apriori: {exc}",
                    }
                ),
                500,
            )

    @app.route("/api/itemsets")
    def api_itemsets():
        search = request.args.get("search", "")
        item_count = request.args.get("item_count", "all")
        try:
            page = int(request.args.get("page", 1))
        except ValueError:
            page = 1
        try:
            per_page = int(request.args.get("per_page", 25))
        except ValueError:
            per_page = 25

        with engine_lock:
            result = engine.query_itemsets(
                search=search,
                item_count=item_count,
                page=page,
                per_page=per_page,
            )
        return jsonify(result)

    @app.route("/api/rules")
    def api_rules():
        search = request.args.get("search", "")
        association_type = request.args.get("association_type", "all")
        sort_by = request.args.get("sort_by", "lift")
        sort_dir = request.args.get("sort_dir", "desc")

        min_lift_raw = request.args.get("min_lift", "").strip()
        min_conf_raw = request.args.get("min_confidence", "").strip()
        min_lift = None
        min_confidence = None
        if min_lift_raw:
            try:
                min_lift = float(min_lift_raw)
            except ValueError:
                min_lift = None
        if min_conf_raw:
            try:
                min_confidence = float(min_conf_raw)
            except ValueError:
                min_confidence = None

        try:
            page = int(request.args.get("page", 1))
        except ValueError:
            page = 1
        try:
            per_page = int(request.args.get("per_page", 25))
        except ValueError:
            per_page = 25

        with engine_lock:
            result = engine.query_rules(
                search=search,
                min_lift=min_lift,
                min_confidence=min_confidence,
                association_type=association_type,
                sort_by=sort_by,
                sort_dir=sort_dir,
                page=page,
                per_page=per_page,
            )
        return jsonify(result)

    @app.route("/export/itemsets.csv")
    def export_itemsets():
        with engine_lock:
            csv_bytes = engine.export_itemsets_csv()
        return send_file(
            io.BytesIO(csv_bytes),
            mimetype="text/csv; charset=utf-8",
            as_attachment=True,
            download_name="frequent_itemsets_export.csv",
        )

    @app.route("/export/rules.csv")
    def export_rules():
        with engine_lock:
            csv_bytes = engine.export_rules_csv()
        return send_file(
            io.BytesIO(csv_bytes),
            mimetype="text/csv; charset=utf-8",
            as_attachment=True,
            download_name="association_rules_export.csv",
        )

    @app.route("/export/summary.csv")
    def export_summary():
        with engine_lock:
            csv_bytes = engine.export_summary_csv()
        return send_file(
            io.BytesIO(csv_bytes),
            mimetype="text/csv; charset=utf-8",
            as_attachment=True,
            download_name="ringkasan_analisis_mba.csv",
        )

    @app.errorhandler(413)
    def request_entity_too_large(_err):
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Ukuran file melebihi batas maksimum upload yang diizinkan.",
                }
            ),
            413,
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.PORT, debug=Config.DEBUG)
