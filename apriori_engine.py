"""Modul mesin pengolahan data transaksi dan Association Rule Mining (Apriori)."""

from __future__ import annotations

import ast
import io
import os
import time
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from mlxtend.frequent_patterns import apriori, association_rules
from mlxtend.preprocessing import TransactionEncoder


REQUIRED_COLUMNS = ["TransactionID", "CustomerID", "Products", "Timestamp"]


def _parse_product_list(raw_value: Any) -> list[str]:
    """Mengubah nilai kolom Products menjadi daftar nama produk unik yang rapi."""
    if raw_value is None or (isinstance(raw_value, float) and np.isnan(raw_value)):
        return []

    text = str(raw_value).strip()
    if not text:
        return []

    items: list[str] = []
    if text.startswith("[") and text.endswith("]"):
        try:
            parsed = ast.literal_eval(text)
            if isinstance(parsed, (list, tuple, set)):
                items = [str(x).strip() for x in parsed]
        except (ValueError, SyntaxError):
            inner = text[1:-1]
            items = [part.strip().strip("'\"") for part in inner.split(",")]
    else:
        if "," in text:
            delimiter = ","
        elif ";" in text:
            delimiter = ";"
        elif "|" in text:
            delimiter = "|"
        else:
            delimiter = ","
        items = [part.strip().strip("'\"") for part in text.split(delimiter)]

    # Deduplikasi item dalam satu transaksi sambil mempertahankan urutan
    seen: set[str] = set()
    unique_items: list[str] = []
    for item in items:
        if item and item.lower() != "nan" and item not in seen:
            seen.add(item)
            unique_items.append(item)
    return unique_items


def _parse_itemset_text(raw_value: Any) -> list[str]:
    """Mengubah string itemsets dari CSV hasil Apriori menjadi list terurut."""
    if isinstance(raw_value, (list, tuple, frozenset, set)):
        return sorted({str(x).strip() for x in raw_value if str(x).strip()})

    text = str(raw_value).strip()
    if not text or text.lower() == "nan":
        return []

    if text.startswith("frozenset("):
        try:
            inner = text[len("frozenset(") : -1]
            parsed = ast.literal_eval(inner)
            return sorted({str(x).strip() for x in parsed if str(x).strip()})
        except (ValueError, SyntaxError):
            pass

    if text.startswith("[") and text.endswith("]"):
        try:
            parsed = ast.literal_eval(text)
            if isinstance(parsed, (list, tuple, set)):
                return sorted({str(x).strip() for x in parsed if str(x).strip()})
        except (ValueError, SyntaxError):
            pass

    return sorted({part.strip() for part in text.split(",") if part.strip()})


def _classify_lift(lift: float) -> str:
    """Mengklasifikasikan jenis asosiasi berdasarkan nilai Lift."""
    if abs(lift - 1.0) < 1e-6:
        return "Netral"
    if lift > 1.0:
        return "Positif"
    return "Negatif"


class MarketBasketEngine:
    """Mengelola dataset transaksi, preprocessing, Apriori, filter, dan ekspor."""

    def __init__(
        self,
        products_csv_path: str | None = None,
        itemsets_csv_path: str | None = None,
        rules_csv_path: str | None = None,
    ) -> None:
        self.transactions_df: pd.DataFrame | None = None
        self.transaction_source: str = "Belum tersedia"
        self.preprocessing_summary: dict[str, Any] | None = None

        self.frequent_itemsets_df: pd.DataFrame = pd.DataFrame(
            columns=["rank", "support", "itemsets", "item_count"]
        )
        self.association_rules_df: pd.DataFrame = pd.DataFrame(
            columns=[
                "antecedents",
                "consequents",
                "antecedent support",
                "consequent support",
                "support",
                "confidence",
                "lift",
                "leverage",
                "conviction",
                "zhangs_metric",
                "jaccard",
                "certainty",
                "kulczynski",
                "association_type",
            ]
        )

        self.analysis_meta: dict[str, Any] = {
            "source_type": "none",
            "min_support": None,
            "min_confidence": None,
            "last_run_at": None,
            "execution_time_ms": None,
            "total_transactions_analyzed": None,
            "total_itemsets": 0,
            "total_rules": 0,
        }

        self._load_initial_files(products_csv_path, itemsets_csv_path, rules_csv_path)

    def _load_initial_files(
        self,
        products_csv_path: str | None,
        itemsets_csv_path: str | None,
        rules_csv_path: str | None,
    ) -> None:
        """Memuat dataset awal yang tersedia di direktori data tanpa mengarang angka."""
        if products_csv_path and os.path.isfile(products_csv_path):
            with open(products_csv_path, "rb") as f:
                self.load_transactions_from_bytes(
                    f.read(), source_label="Dataset Bawaan (products.csv)"
                )

        loaded_precomputed = False
        if itemsets_csv_path and os.path.isfile(itemsets_csv_path):
            self._load_itemsets_csv(itemsets_csv_path)
            loaded_precomputed = True

        if rules_csv_path and os.path.isfile(rules_csv_path):
            self._load_rules_csv(rules_csv_path)
            loaded_precomputed = True

        if loaded_precomputed:
            min_sup_observed = (
                float(self.frequent_itemsets_df["support"].min())
                if not self.frequent_itemsets_df.empty
                else None
            )
            min_conf_observed = (
                float(self.association_rules_df["confidence"].min())
                if not self.association_rules_df.empty
                else None
            )
            self.analysis_meta = {
                "source_type": "precomputed",
                "min_support": min_sup_observed,
                "min_confidence": min_conf_observed,
                "last_run_at": "Hasil Analisis Awal (CSV Bawaan)",
                "execution_time_ms": None,
                "total_transactions_analyzed": (
                    int(len(self.transactions_df))
                    if self.transactions_df is not None
                    else None
                ),
                "total_itemsets": int(len(self.frequent_itemsets_df)),
                "total_rules": int(len(self.association_rules_df)),
            }

    def _load_itemsets_csv(self, path: str) -> None:
        df = pd.read_csv(path)
        if df.empty:
            self.frequent_itemsets_df = pd.DataFrame(
                columns=["rank", "support", "itemsets", "item_count"]
            )
            return

        df.columns = [str(c).strip() for c in df.columns]
        if "support" not in df.columns or "itemsets" not in df.columns:
            return

        df["support"] = pd.to_numeric(df["support"], errors="coerce")
        df = df.dropna(subset=["support", "itemsets"]).copy()
        df["_items_list"] = df["itemsets"].apply(_parse_itemset_text)
        df = df[df["_items_list"].apply(len) > 0].copy()
        df["itemsets"] = df["_items_list"].apply(lambda x: ", ".join(x))
        if "item_count" in df.columns:
            df["item_count"] = pd.to_numeric(df["item_count"], errors="coerce").fillna(
                df["_items_list"].apply(len)
            ).astype(int)
        else:
            df["item_count"] = df["_items_list"].apply(len).astype(int)

        df = df.sort_values(by=["support", "item_count"], ascending=[False, True]).reset_index(
            drop=True
        )
        df["rank"] = np.arange(1, len(df) + 1)
        self.frequent_itemsets_df = df[["rank", "support", "itemsets", "item_count"]].copy()

    def _load_rules_csv(self, path: str) -> None:
        df = pd.read_csv(path)
        if df.empty:
            self.association_rules_df = pd.DataFrame(
                columns=[
                    "antecedents",
                    "consequents",
                    "antecedent support",
                    "consequent support",
                    "support",
                    "confidence",
                    "lift",
                    "leverage",
                    "conviction",
                    "zhangs_metric",
                    "jaccard",
                    "certainty",
                    "kulczynski",
                    "association_type",
                ]
            )
            return

        df.columns = [str(c).strip() for c in df.columns]
        for col in ["antecedents", "consequents"]:
            if col in df.columns:
                df[col] = df[col].apply(lambda v: ", ".join(_parse_itemset_text(v)))

        numeric_cols = [
            "antecedent support",
            "consequent support",
            "support",
            "confidence",
            "lift",
            "representativity",
            "leverage",
            "conviction",
            "zhangs_metric",
            "jaccard",
            "certainty",
            "kulczynski",
        ]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            else:
                df[col] = np.nan

        df = df.dropna(subset=["antecedents", "consequents", "support", "confidence", "lift"]).copy()
        df["association_type"] = df["lift"].apply(_classify_lift)
        df = df.sort_values(by=["lift", "confidence", "support"], ascending=False).reset_index(
            drop=True
        )
        self.association_rules_df = df

    def load_transactions_from_bytes(
        self, file_bytes: bytes, source_label: str = "Dataset Upload"
    ) -> dict[str, Any]:
        """Memvalidasi, membersihkan, dan memuat data transaksi CSV di memori tanpa menyimpan file permanen."""
        if not file_bytes or not file_bytes.strip():
            raise ValueError("File CSV kosong. Pastikan file berisi header dan data transaksi.")

        raw_df: pd.DataFrame | None = None
        last_error: Exception | None = None
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                raw_df = pd.read_csv(io.BytesIO(file_bytes), encoding=encoding)
                break
            except Exception as exc:
                last_error = exc

        if raw_df is None:
            raise ValueError(f"File tidak dapat dibaca sebagai CSV yang valid: {last_error}")

        if raw_df.empty:
            raise ValueError("Dataset CSV tidak memiliki baris data (0 baris).")

        # Validasi nama kolom secara case-insensitive & trim whitespace
        trimmed_cols = {str(col).strip(): col for col in raw_df.columns}
        lower_to_actual = {k.lower(): v for k, v in trimmed_cols.items()}

        missing_cols = [
            req for req in REQUIRED_COLUMNS if req.lower() not in lower_to_actual
        ]
        if missing_cols:
            raise ValueError(
                "Format kolom dataset tidak sesuai. Kolom wajib yang tidak ditemukan: "
                + ", ".join(missing_cols)
                + ". Kolom wajib: TransactionID, CustomerID, Products, Timestamp."
            )

        rename_map = {lower_to_actual[req.lower()]: req for req in REQUIRED_COLUMNS}
        df = raw_df[list(rename_map.keys())].rename(columns=rename_map).copy()
        raw_rows = int(len(df))

        # Bersihkan nilai kosong pada TransactionID atau Products
        df["TransactionID"] = df["TransactionID"].astype(str).str.strip()
        df["CustomerID"] = df["CustomerID"].fillna("Tidak Diketahui").astype(str).str.strip()
        df.loc[df["CustomerID"].isin(["", "nan", "None"]), "CustomerID"] = "Tidak Diketahui"

        invalid_mask = (
            df["TransactionID"].isin(["", "nan", "None"])
            | df["Products"].isna()
            | (df["Products"].astype(str).str.strip() == "")
        )
        df = df[~invalid_mask].copy()

        # Hitung item & hapus duplikasi item dalam baris
        df["Products"] = df["Products"].apply(_parse_product_list)
        df = df[df["Products"].apply(len) > 0].copy()
        dropped_empty_rows = raw_rows - int(len(df))

        if df.empty:
            raise ValueError(
                "Tidak ada transaksi valid setelah pembersihan data kosong pada TransactionID/Products."
            )

        df["Timestamp"] = pd.to_datetime(df["Timestamp"], errors="coerce")

        # Hindari duplikasi TransactionID dengan menggabungkan produk unik per TransactionID
        before_dedup_count = int(len(df))
        if df["TransactionID"].duplicated().any():
            grouped_rows: list[dict[str, Any]] = []
            for tx_id, group in df.groupby("TransactionID", sort=False):
                merged_items: list[str] = []
                seen_items: set[str] = set()
                for item_list in group["Products"]:
                    for item in item_list:
                        if item not in seen_items:
                            seen_items.add(item)
                            merged_items.append(item)
                valid_ts = group["Timestamp"].dropna()
                first_ts = valid_ts.iloc[0] if not valid_ts.empty else pd.NaT
                first_cust = group["CustomerID"].iloc[0]
                grouped_rows.append(
                    {
                        "TransactionID": tx_id,
                        "CustomerID": first_cust,
                        "Products": merged_items,
                        "Timestamp": first_ts,
                    }
                )
            df = pd.DataFrame(grouped_rows)

        merged_duplicates = before_dedup_count - int(len(df))
        df["ProductsText"] = df["Products"].apply(lambda items: ", ".join(items))
        df["ItemCount"] = df["Products"].apply(len).astype(int)
        df["DateStr"] = df["Timestamp"].dt.strftime("%Y-%m-%d").fillna("-")

        unique_products_set: set[str] = set()
        for plist in df["Products"]:
            unique_products_set.update(plist)

        valid_ts_series = df["Timestamp"].dropna()
        date_min = (
            valid_ts_series.min().strftime("%Y-%m-%d")
            if not valid_ts_series.empty
            else None
        )
        date_max = (
            valid_ts_series.max().strftime("%Y-%m-%d")
            if not valid_ts_series.empty
            else None
        )

        self.transactions_df = df.reset_index(drop=True)
        self.transaction_source = source_label
        self.preprocessing_summary = {
            "raw_rows": raw_rows,
            "dropped_empty_rows": dropped_empty_rows,
            "merged_duplicate_transactions": merged_duplicates,
            "valid_transactions": int(len(df)),
            "unique_customers": int(df["CustomerID"].nunique()),
            "unique_products": int(len(unique_products_set)),
            "date_min": date_min,
            "date_max": date_max,
        }
        return self.preprocessing_summary

    def run_apriori(
        self, min_support: float, min_confidence: float, max_len: int | None = None
    ) -> dict[str, Any]:
        """Menjalankan one-hot encoding, algoritma Apriori, dan pembangkitan association rules."""
        if self.transactions_df is None or self.transactions_df.empty:
            raise ValueError(
                "Data transaksi belum tersedia. Silakan unggah dataset transaksi CSV terlebih dahulu pada menu Data Transaksi."
            )

        if not (0.001 <= min_support <= 1.0):
            raise ValueError("Minimum Support harus berada di antara 0.001 dan 1.0.")
        if not (0.01 <= min_confidence <= 1.0):
            raise ValueError("Minimum Confidence harus berada di antara 0.01 dan 1.0.")
        if max_len is not None and max_len < 1:
            raise ValueError("Panjang itemset maksimum minimal 1.")

        start_time = time.perf_counter()
        baskets = self.transactions_df["Products"].tolist()

        encoder = TransactionEncoder()
        encoder.fit(baskets)
        if len(baskets) * len(encoder.columns_) > 5_000_000:
            sparse_matrix = encoder.transform(baskets, sparse=True)
            df_encoded = pd.DataFrame.sparse.from_spmatrix(
                sparse_matrix, columns=encoder.columns_
            )
        else:
            dense_matrix = encoder.transform(baskets, sparse=False)
            df_encoded = pd.DataFrame(dense_matrix, columns=encoder.columns_, dtype=bool)

        fi_raw = apriori(
            df_encoded,
            min_support=min_support,
            use_colnames=True,
            max_len=max_len,
        )

        if fi_raw.empty:
            self.frequent_itemsets_df = pd.DataFrame(
                columns=["rank", "support", "itemsets", "item_count"]
            )
            self.association_rules_df = pd.DataFrame(
                columns=[
                    "antecedents",
                    "consequents",
                    "antecedent support",
                    "consequent support",
                    "support",
                    "confidence",
                    "lift",
                    "leverage",
                    "conviction",
                    "zhangs_metric",
                    "jaccard",
                    "certainty",
                    "kulczynski",
                    "association_type",
                ]
            )
        else:
            fi_df = fi_raw.copy()
            fi_df["item_count"] = fi_df["itemsets"].apply(len).astype(int)
            fi_df["itemsets"] = fi_df["itemsets"].apply(
                lambda s: ", ".join(sorted(str(x) for x in s))
            )
            fi_df = fi_df.sort_values(
                by=["support", "item_count", "itemsets"], ascending=[False, True, True]
            ).reset_index(drop=True)
            fi_df["rank"] = np.arange(1, len(fi_df) + 1)
            self.frequent_itemsets_df = fi_df[["rank", "support", "itemsets", "item_count"]]

            has_multi_item = bool((fi_raw["itemsets"].apply(len) >= 2).any())
            if has_multi_item:
                rules_raw = association_rules(
                    fi_raw, metric="confidence", min_threshold=min_confidence
                )
            else:
                rules_raw = pd.DataFrame()

            if rules_raw.empty:
                self.association_rules_df = pd.DataFrame(
                    columns=[
                        "antecedents",
                        "consequents",
                        "antecedent support",
                        "consequent support",
                        "support",
                        "confidence",
                        "lift",
                        "leverage",
                        "conviction",
                        "zhangs_metric",
                        "jaccard",
                        "certainty",
                        "kulczynski",
                        "association_type",
                    ]
                )
            else:
                rules_df = rules_raw.copy()
                rules_df["antecedents"] = rules_df["antecedents"].apply(
                    lambda s: ", ".join(sorted(str(x) for x in s))
                )
                rules_df["consequents"] = rules_df["consequents"].apply(
                    lambda s: ", ".join(sorted(str(x) for x in s))
                )
                for optional_col in [
                    "representativity",
                    "leverage",
                    "conviction",
                    "zhangs_metric",
                    "jaccard",
                    "certainty",
                    "kulczynski",
                ]:
                    if optional_col not in rules_df.columns:
                        rules_df[optional_col] = np.nan

                rules_df["association_type"] = rules_df["lift"].apply(_classify_lift)
                rules_df = rules_df.sort_values(
                    by=["lift", "confidence", "support"], ascending=False
                ).reset_index(drop=True)
                self.association_rules_df = rules_df

        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        self.analysis_meta = {
            "source_type": "apriori_live",
            "min_support": float(min_support),
            "min_confidence": float(min_confidence),
            "max_len": max_len,
            "last_run_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "execution_time_ms": elapsed_ms,
            "total_transactions_analyzed": int(len(self.transactions_df)),
            "total_itemsets": int(len(self.frequent_itemsets_df)),
            "total_rules": int(len(self.association_rules_df)),
        }
        return self.analysis_meta

    def get_overview_stats(self) -> dict[str, Any]:
        """Mengembalikan ringkasan statistik aktual dari data transaksi dan hasil Apriori."""
        has_transactions = (
            self.transactions_df is not None and not self.transactions_df.empty
        )

        if has_transactions:
            total_transactions = int(len(self.transactions_df))
            total_customers = int(self.transactions_df["CustomerID"].nunique())
            unique_products: set[str] = set()
            for plist in self.transactions_df["Products"]:
                unique_products.update(plist)
            total_products = int(len(unique_products))
            products_source = "transactions"
            date_min = self.preprocessing_summary.get("date_min") if self.preprocessing_summary else None
            date_max = self.preprocessing_summary.get("date_max") if self.preprocessing_summary else None
        else:
            total_transactions = None
            total_customers = None
            single_items = (
                self.frequent_itemsets_df[self.frequent_itemsets_df["item_count"] == 1]
                if not self.frequent_itemsets_df.empty
                else pd.DataFrame()
            )
            total_products = int(len(single_items)) if not single_items.empty else None
            products_source = "frequent_itemsets" if total_products is not None else "none"
            date_min = None
            date_max = None

        top_rule = None
        if not self.association_rules_df.empty:
            row = self.association_rules_df.iloc[0]
            top_rule = {
                "antecedents": str(row["antecedents"]),
                "consequents": str(row["consequents"]),
                "support": float(row["support"]),
                "confidence": float(row["confidence"]),
                "lift": float(row["lift"]),
                "association_type": str(row["association_type"]),
            }

        top_pair = None
        if not self.frequent_itemsets_df.empty:
            pairs = self.frequent_itemsets_df[self.frequent_itemsets_df["item_count"] >= 2]
            if not pairs.empty:
                p_row = pairs.iloc[0]
                top_pair = {
                    "itemsets": str(p_row["itemsets"]),
                    "support": float(p_row["support"]),
                    "item_count": int(p_row["item_count"]),
                }

        return {
            "has_transactions": has_transactions,
            "transaction_source": self.transaction_source,
            "total_transactions": total_transactions,
            "total_customers": total_customers,
            "total_products": total_products,
            "products_source": products_source,
            "total_itemsets": int(len(self.frequent_itemsets_df)),
            "total_rules": int(len(self.association_rules_df)),
            "date_min": date_min,
            "date_max": date_max,
            "top_rule": top_rule,
            "top_pair": top_pair,
            "analysis_meta": self.analysis_meta,
            "preprocessing_summary": self.preprocessing_summary,
        }

    def get_top_products(self, limit: int = 10) -> dict[str, Any]:
        """Menghitung Top N produk paling sering dibeli dari data aktual."""
        if self.transactions_df is not None and not self.transactions_df.empty:
            total_tx = len(self.transactions_df)
            counts: dict[str, int] = {}
            for plist in self.transactions_df["Products"]:
                for item in plist:
                    counts[item] = counts.get(item, 0) + 1
            sorted_items = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
            records = [
                {
                    "product": name,
                    "count": cnt,
                    "support": cnt / total_tx,
                }
                for name, cnt in sorted_items
            ]
            return {"available": True, "source": "transactions", "items": records}

        if not self.frequent_itemsets_df.empty:
            singles = self.frequent_itemsets_df[
                self.frequent_itemsets_df["item_count"] == 1
            ].sort_values(by="support", ascending=False)
            if not singles.empty:
                records = [
                    {
                        "product": str(row["itemsets"]),
                        "count": None,
                        "support": float(row["support"]),
                    }
                    for _, row in singles.head(limit).iterrows()
                ]
                return {"available": True, "source": "frequent_itemsets", "items": records}

        return {"available": False, "source": "none", "items": []}

    def get_daily_trend(self) -> dict[str, Any]:
        """Menghitung tren jumlah transaksi aktual berdasarkan tanggal."""
        if self.transactions_df is None or self.transactions_df.empty:
            return {"available": False, "items": []}

        valid = self.transactions_df.dropna(subset=["Timestamp"]).copy()
        if valid.empty:
            return {"available": False, "items": []}

        valid["Date"] = valid["Timestamp"].dt.floor("D")
        grouped = (
            valid.groupby("Date", as_index=False)
            .agg(
                transaction_count=("TransactionID", "count"),
                unique_customers=("CustomerID", "nunique"),
            )
            .sort_values("Date")
        )
        items = [
            {
                "date": row["Date"].strftime("%Y-%m-%d"),
                "timestamp": row["Date"].to_pydatetime(),
                "transaction_count": int(row["transaction_count"]),
                "unique_customers": int(row["unique_customers"]),
            }
            for _, row in grouped.iterrows()
        ]
        return {"available": True, "items": items}

    def get_cooccurrence_matrix(self, top_n: int = 12) -> dict[str, Any]:
        """Menyiapkan matriks kemunculan pasangan produk aktual untuk visualisasi Heatmap."""
        top_info = self.get_top_products(limit=top_n)
        if not top_info["available"] or not top_info["items"]:
            return {"available": False, "products": [], "cells": []}

        products = [item["product"] for item in top_info["items"]]
        product_set = set(products)
        pair_support: dict[tuple[str, str], float] = {}

        if self.transactions_df is not None and not self.transactions_df.empty:
            total_tx = len(self.transactions_df)
            pair_counts: dict[tuple[str, str], int] = {}
            single_counts: dict[str, int] = {}
            for plist in self.transactions_df["Products"]:
                filtered = sorted(item for item in plist if item in product_set)
                for i, item_a in enumerate(filtered):
                    single_counts[item_a] = single_counts.get(item_a, 0) + 1
                    for item_b in filtered[i + 1 :]:
                        pair_counts[(item_a, item_b)] = (
                            pair_counts.get((item_a, item_b), 0) + 1
                        )
            for item in products:
                pair_support[(item, item)] = single_counts.get(item, 0) / total_tx
            for (a, b), cnt in pair_counts.items():
                val = cnt / total_tx
                pair_support[(a, b)] = val
                pair_support[(b, a)] = val
            source = "transactions"
        elif not self.frequent_itemsets_df.empty:
            singles = self.frequent_itemsets_df[
                self.frequent_itemsets_df["item_count"] == 1
            ]
            for _, row in singles.iterrows():
                name = str(row["itemsets"])
                if name in product_set:
                    pair_support[(name, name)] = float(row["support"])

            pairs = self.frequent_itemsets_df[
                self.frequent_itemsets_df["item_count"] == 2
            ]
            for _, row in pairs.iterrows():
                parts = [p.strip() for p in str(row["itemsets"]).split(",")]
                if len(parts) == 2 and parts[0] in product_set and parts[1] in product_set:
                    val = float(row["support"])
                    pair_support[(parts[0], parts[1])] = val
                    pair_support[(parts[1], parts[0])] = val
            source = "frequent_itemsets"
        else:
            return {"available": False, "products": [], "cells": []}

        cells = []
        for y_prod in products:
            for x_prod in products:
                sup = pair_support.get((x_prod, y_prod), 0.0)
                cells.append(
                    {
                        "x": x_prod,
                        "y": y_prod,
                        "support": sup,
                        "support_pct": round(sup * 100, 2),
                        "is_diagonal": x_prod == y_prod,
                    }
                )
        return {
            "available": True,
            "source": source,
            "products": products,
            "cells": cells,
        }

    def query_transactions(
        self,
        search: str = "",
        start_date: str = "",
        end_date: str = "",
        page: int = 1,
        per_page: int = 20,
    ) -> dict[str, Any]:
        """Mencari, memfilter tanggal, dan memaginasi data transaksi."""
        if self.transactions_df is None or self.transactions_df.empty:
            return {
                "available": False,
                "items": [],
                "total": 0,
                "page": 1,
                "per_page": per_page,
                "total_pages": 0,
            }

        df = self.transactions_df

        if start_date:
            try:
                start_dt = pd.to_datetime(start_date)
                df = df[df["Timestamp"] >= start_dt]
            except Exception:
                pass

        if end_date:
            try:
                end_dt = pd.to_datetime(end_date) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
                df = df[df["Timestamp"] <= end_dt]
            except Exception:
                pass

        q = search.strip().lower()
        if q:
            mask = (
                df["TransactionID"].str.lower().str.contains(q, na=False, regex=False)
                | df["CustomerID"].str.lower().str.contains(q, na=False, regex=False)
                | df["ProductsText"].str.lower().str.contains(q, na=False, regex=False)
            )
            df = df[mask]

        total = int(len(df))
        per_page = max(1, min(per_page, 100))
        total_pages = max(1, (total + per_page - 1) // per_page) if total > 0 else 0
        page = max(1, min(page, total_pages)) if total_pages > 0 else 1

        start_idx = (page - 1) * per_page
        page_df = df.iloc[start_idx : start_idx + per_page]

        items = [
            {
                "transaction_id": str(row["TransactionID"]),
                "customer_id": str(row["CustomerID"]),
                "products": list(row["Products"]),
                "item_count": int(row["ItemCount"]),
                "timestamp": (
                    row["Timestamp"].strftime("%Y-%m-%d %H:%M:%S")
                    if pd.notna(row["Timestamp"])
                    else "-"
                ),
                "date": str(row["DateStr"]),
            }
            for _, row in page_df.iterrows()
        ]
        return {
            "available": True,
            "items": items,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages,
        }

    def query_itemsets(
        self,
        search: str = "",
        item_count: str = "all",
        page: int = 1,
        per_page: int = 25,
    ) -> dict[str, Any]:
        """Mencari, memfilter jumlah item, dan memaginasi frequent itemsets."""
        if self.frequent_itemsets_df.empty:
            return {
                "available": False,
                "items": [],
                "total": 0,
                "page": 1,
                "per_page": per_page,
                "total_pages": 0,
                "counts_by_size": {},
            }

        counts_by_size = (
            self.frequent_itemsets_df["item_count"]
            .value_counts()
            .sort_index()
            .to_dict()
        )
        counts_by_size = {int(k): int(v) for k, v in counts_by_size.items()}

        df = self.frequent_itemsets_df
        if item_count != "all":
            try:
                if item_count == "3plus":
                    df = df[df["item_count"] >= 3]
                else:
                    df = df[df["item_count"] == int(item_count)]
            except ValueError:
                pass

        q = search.strip().lower()
        if q:
            df = df[df["itemsets"].str.lower().str.contains(q, na=False, regex=False)]

        total = int(len(df))
        per_page = max(1, min(per_page, 100))
        total_pages = max(1, (total + per_page - 1) // per_page) if total > 0 else 0
        page = max(1, min(page, total_pages)) if total_pages > 0 else 1

        start_idx = (page - 1) * per_page
        page_df = df.iloc[start_idx : start_idx + per_page]

        items = [
            {
                "rank": int(row["rank"]),
                "itemsets": str(row["itemsets"]),
                "products": [p.strip() for p in str(row["itemsets"]).split(",") if p.strip()],
                "support": float(row["support"]),
                "support_pct": round(float(row["support"]) * 100, 2),
                "item_count": int(row["item_count"]),
            }
            for _, row in page_df.iterrows()
        ]
        return {
            "available": True,
            "items": items,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages,
            "counts_by_size": counts_by_size,
        }

    def query_rules(
        self,
        search: str = "",
        min_lift: float | None = None,
        min_confidence: float | None = None,
        association_type: str = "all",
        sort_by: str = "lift",
        sort_dir: str = "desc",
        page: int = 1,
        per_page: int = 25,
    ) -> dict[str, Any]:
        """Mencari, memfilter, mengurutkan, dan memaginasi association rules."""
        if self.association_rules_df.empty:
            return {
                "available": False,
                "items": [],
                "total": 0,
                "page": 1,
                "per_page": per_page,
                "total_pages": 0,
            }

        df = self.association_rules_df.copy()

        q = search.strip().lower()
        if q:
            mask = (
                df["antecedents"].str.lower().str.contains(q, na=False, regex=False)
                | df["consequents"].str.lower().str.contains(q, na=False, regex=False)
            )
            df = df[mask]

        if min_lift is not None:
            df = df[df["lift"] >= min_lift]

        if min_confidence is not None:
            df = df[df["confidence"] >= min_confidence]

        if association_type in ("Positif", "Netral", "Negatif"):
            df = df[df["association_type"] == association_type]

        valid_sort_cols = {"support", "confidence", "lift", "antecedents", "consequents"}
        sort_col = sort_by if sort_by in valid_sort_cols else "lift"
        ascending = sort_dir.lower() == "asc"
        df = df.sort_values(by=sort_col, ascending=ascending).reset_index(drop=True)

        total = int(len(df))
        per_page = max(1, min(per_page, 100))
        total_pages = max(1, (total + per_page - 1) // per_page) if total > 0 else 0
        page = max(1, min(page, total_pages)) if total_pages > 0 else 1

        start_idx = (page - 1) * per_page
        page_df = df.iloc[start_idx : start_idx + per_page]

        items = []
        for _, row in page_df.iterrows():
            items.append(
                {
                    "antecedents": str(row["antecedents"]),
                    "consequents": str(row["consequents"]),
                    "antecedent_support": float(row["antecedent support"])
                    if pd.notna(row["antecedent support"])
                    else None,
                    "consequent_support": float(row["consequent support"])
                    if pd.notna(row["consequent support"])
                    else None,
                    "support": float(row["support"]),
                    "support_pct": round(float(row["support"]) * 100, 2),
                    "confidence": float(row["confidence"]),
                    "confidence_pct": round(float(row["confidence"]) * 100, 2),
                    "lift": float(row["lift"]),
                    "leverage": float(row["leverage"]) if pd.notna(row["leverage"]) else None,
                    "conviction": float(row["conviction"])
                    if pd.notna(row["conviction"])
                    else None,
                    "association_type": str(row["association_type"]),
                }
            )
        return {
            "available": True,
            "items": items,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages,
        }

    def generate_recommendations(self) -> list[dict[str, Any]]:
        """Menerjemahkan association rules aktual menjadi rekomendasi bisnis non-kausal."""
        if self.association_rules_df.empty:
            return []

        recommendations: list[dict[str, Any]] = []
        for idx, row in self.association_rules_df.iterrows():
            ant = str(row["antecedents"])
            cons = str(row["consequents"])
            sup = float(row["support"])
            conf = float(row["confidence"])
            lift = float(row["lift"])
            assoc_type = str(row["association_type"])

            sup_pct = round(sup * 100, 2)
            conf_pct = round(conf * 100, 2)
            lift_round = round(lift, 2)

            if lift >= 2.0:
                strength = "Sangat Kuat"
                strength_badge = "success"
            elif lift > 1.0:
                strength = "Positif Moderat"
                strength_badge = "indigo"
            elif abs(lift - 1.0) < 1e-6:
                strength = "Independen (Netral)"
                strength_badge = "neutral"
            else:
                strength = "Asosiasi Negatif"
                strength_badge = "warning"

            if lift > 1.0:
                summary_text = (
                    f"Dalam data historis, transaksi yang memuat {ant} memiliki kecenderungan "
                    f"kemunculan bersamaan dengan {cons} sebesar {conf_pct:.2f}% "
                    f"(Lift {lift_round:.2f}x lebih tinggi dibandingkan peluang acak). "
                    f"Temuan ini menunjukkan pola pembelian bersamaan, bukan hubungan sebab-akibat."
                )
                bundling = (
                    f"Pertimbangkan membuat paket bundling hemat '{ant} + {cons}' untuk "
                    f"memanfaatkan kecenderungan pembelian bersamaan yang muncul pada {sup_pct:.2f}% total transaksi."
                )
                cross_selling = (
                    f"Tampilkan rekomendasi '{cons}' pada halaman produk, keranjang belanja, atau "
                    f"rekomendasi kasir ketika pelanggan memilih '{ant}'."
                )
                placement = (
                    f"Dekatkan penempatan rak atau kategori etalase antara '{ant}' dan '{cons}' "
                    f"atau pasang signage pengingat agar mudah ditemukan secara bersamaan."
                )
                promotion = (
                    f"Uji promo bersyarat seperti diskon persentase atau potongan harga untuk '{cons}' "
                    f"pada pembelian bersama '{ant}' guna meningkatkan ukuran keranjang belanja."
                )
            elif abs(lift - 1.0) < 1e-6:
                summary_text = (
                    f"Kemunculan {ant} dan {cons} bersama-sama mendekati tingkat acak (Lift {lift_round:.2f}). "
                    f"Tidak terlihat asosiasi kuat di antara kedua produk pada dataset ini."
                )
                bundling = f"Bundling '{ant}' dan '{cons}' tidak menjadi prioritas utama karena kecenderungan bersamaan bersifat netral."
                cross_selling = f"Evaluasi kombinasi produk lain yang memiliki nilai Lift lebih tinggi dari 1,0 sebelum memasang cross-selling untuk '{cons}'."
                placement = f"Pertahankan tata letak kategori standar untuk '{ant}' dan '{cons}' tanpa alokasi rak khusus bersama."
                promotion = f"Gunakan promosi terpisah sesuai segmen masing-masing produk untuk '{ant}' dan '{cons}'."
            else:
                summary_text = (
                    f"Nilai Lift {lift_round:.2f} (< 1,0) menunjukkan bahwa {ant} dan {cons} "
                    f"cenderung jarang muncul dalam transaksi yang sama dibandingkan ekspektasi acak. "
                    f"Ini merupakan pola statistik ko-okurensi, bukan hubungan sebab-akibat."
                )
                bundling = f"Hindari menggabungkan '{ant}' dan '{cons}' dalam satu paket bundling utama karena kecenderungan pembelian bersamanya rendah."
                cross_selling = f"Jangan memprioritaskan rekomendasi '{cons}' saat pelanggan membeli '{ant}'; fokus pada pasangan dengan Lift > 1,0."
                placement = f"Pisahkan zona promosi '{ant}' dan '{cons}' agar pelanggan tidak terdistraksi oleh kombinasi yang kurang relevan."
                promotion = f"Arahkan promo '{cons}' kepada segmen pelanggan berbeda yang tidak sedang membeli '{ant}'."

            recommendations.append(
                {
                    "id": int(idx) + 1,
                    "main_product": ant,
                    "related_product": cons,
                    "support": sup,
                    "support_pct": sup_pct,
                    "confidence": conf,
                    "confidence_pct": conf_pct,
                    "lift": lift,
                    "lift_round": lift_round,
                    "association_type": assoc_type,
                    "strength": strength,
                    "strength_badge": strength_badge,
                    "summary_text": summary_text,
                    "strategies": {
                        "bundling": bundling,
                        "cross_selling": cross_selling,
                        "placement": placement,
                        "promotion": promotion,
                    },
                }
            )
        return recommendations

    def export_itemsets_csv(self) -> bytes:
        """Mengekspor frequent itemsets aktual dalam format CSV."""
        if self.frequent_itemsets_df.empty:
            return b"rank,support,itemsets,item_count\n"
        return self.frequent_itemsets_df.to_csv(index=False).encode("utf-8-sig")

    def export_rules_csv(self) -> bytes:
        """Mengekspor association rules aktual dalam format CSV."""
        if self.association_rules_df.empty:
            return b"antecedents,consequents,support,confidence,lift,association_type\n"
        return self.association_rules_df.to_csv(index=False).encode("utf-8-sig")

    def export_summary_csv(self) -> bytes:
        """Mengekspor ringkasan metrik dan insight hasil analisis dalam format CSV."""
        stats = self.get_overview_stats()
        meta = stats["analysis_meta"]
        rows = [
            {"Metrik": "Sumber Data Transaksi", "Nilai": stats["transaction_source"]},
            {
                "Metrik": "Total Transaksi",
                "Nilai": stats["total_transactions"]
                if stats["total_transactions"] is not None
                else "Belum tersedia",
            },
            {
                "Metrik": "Total Pelanggan Unik",
                "Nilai": stats["total_customers"]
                if stats["total_customers"] is not None
                else "Belum tersedia",
            },
            {
                "Metrik": "Total Produk Unik",
                "Nilai": stats["total_products"]
                if stats["total_products"] is not None
                else "Belum tersedia",
            },
            {
                "Metrik": "Periode Tanggal",
                "Nilai": (
                    f"{stats['date_min']} s/d {stats['date_max']}"
                    if stats["date_min"] and stats["date_max"]
                    else "Belum tersedia"
                ),
            },
            {"Metrik": "Total Frequent Itemsets", "Nilai": stats["total_itemsets"]},
            {"Metrik": "Total Association Rules", "Nilai": stats["total_rules"]},
            {
                "Metrik": "Minimum Support",
                "Nilai": (
                    f"{meta['min_support']:.4f}"
                    if meta.get("min_support") is not None
                    else "Belum tersedia"
                ),
            },
            {
                "Metrik": "Minimum Confidence",
                "Nilai": (
                    f"{meta['min_confidence']:.4f}"
                    if meta.get("min_confidence") is not None
                    else "Belum tersedia"
                ),
            },
            {
                "Metrik": "Waktu Analisis Terakhir",
                "Nilai": meta.get("last_run_at") or "Belum tersedia",
            },
        ]

        if stats["top_rule"]:
            r = stats["top_rule"]
            rows.append(
                {
                    "Metrik": "Aturan Asosiasi Terkuat",
                    "Nilai": (
                        f"{r['antecedents']} -> {r['consequents']} "
                        f"(Support {r['support']*100:.2f}%, "
                        f"Confidence {r['confidence']*100:.2f}%, "
                        f"Lift {r['lift']:.2f})"
                    ),
                }
            )

        return pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig")
