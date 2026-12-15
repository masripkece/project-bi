/* ==========================================================================
   Market Basket Analysis BI Dashboard - Frontend Controller
   ========================================================================== */

(function () {
    "use strict";

    // Sidebar Mobile Toggle
    const sidebar = document.getElementById("appSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    const menuBtn = document.getElementById("mobileMenuBtn");

    function closeSidebar() {
        if (sidebar) sidebar.classList.remove("open");
        if (backdrop) backdrop.classList.remove("show");
    }

    if (menuBtn && sidebar && backdrop) {
        menuBtn.addEventListener("click", () => {
            sidebar.classList.toggle("open");
            backdrop.classList.toggle("show");
        });
        backdrop.addEventListener("click", closeSidebar);
    }

    // Shared Utilities
    function escapeHtml(text) {
        const div = document.createElement("div");
        div.textContent = text == null ? "" : String(text);
        return div.innerHTML;
    }

    function debounce(fn, delay = 300) {
        let timer = null;
        return (...args) => {
            clearTimeout(timer);
            timer = setTimeout(() => fn(...args), delay);
        };
    }

    function fmtInt(val) {
        if (val === null || val === undefined) return "Belum tersedia";
        return Number(val).toLocaleString("id-ID");
    }

    function fmtPct(val, decimals = 2) {
        if (val === null || val === undefined || Number.isNaN(Number(val))) return "-";
        return (Number(val) * 100).toFixed(decimals).replace(".", ",") + "%";
    }

    function fmtNum(val, decimals = 2) {
        if (val === null || val === undefined || Number.isNaN(Number(val))) return "-";
        return Number(val).toFixed(decimals).replace(".", ",");
    }

    function renderPagination(containerEl, currentPage, totalPages, onPageChange) {
        if (!containerEl) return;
        if (!totalPages || totalPages <= 1) {
            containerEl.innerHTML = "";
            return;
        }

        const pages = [];
        const start = Math.max(1, currentPage - 2);
        const end = Math.min(totalPages, currentPage + 2);

        if (start > 1) {
            pages.push(1);
            if (start > 2) pages.push("...");
        }
        for (let p = start; p <= end; p++) pages.push(p);
        if (end < totalPages) {
            if (end < totalPages - 1) pages.push("...");
            pages.push(totalPages);
        }

        let html = '<nav aria-label="Navigasi halaman"><ul class="pagination pagination-sm mb-0">';
        html += `<li class="page-item ${currentPage <= 1 ? "disabled" : ""}">
            <button class="page-link" data-page="${currentPage - 1}" ${currentPage <= 1 ? "disabled" : ""}>Sebelumnya</button>
        </li>`;

        for (const item of pages) {
            if (item === "...") {
                html += '<li class="page-item disabled"><span class="page-link">...</span></li>';
            } else {
                html += `<li class="page-item ${item === currentPage ? "active" : ""}">
                    <button class="page-link" data-page="${item}">${item}</button>
                </li>`;
            }
        }

        html += `<li class="page-item ${currentPage >= totalPages ? "disabled" : ""}">
            <button class="page-link" data-page="${currentPage + 1}" ${currentPage >= totalPages ? "disabled" : ""}>Berikutnya</button>
        </li>`;
        html += "</ul></nav>";
        containerEl.innerHTML = html;

        containerEl.querySelectorAll("button[data-page]").forEach((btn) => {
            btn.addEventListener("click", () => {
                const targetPage = parseInt(btn.getAttribute("data-page"), 10);
                if (!Number.isNaN(targetPage) && targetPage >= 1 && targetPage <= totalPages) {
                    onPageChange(targetPage);
                }
            });
        });
    }

    function showAlert(boxEl, type, message) {
        if (!boxEl) return;
        const cls =
            type === "success"
                ? "alert-success"
                : type === "warning"
                ? "alert-warning"
                : "alert-danger";
        boxEl.innerHTML = `<div class="alert ${cls} alert-dismissible fade show mb-0" role="alert">
            ${escapeHtml(message)}
            <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Tutup"></button>
        </div>`;
    }

    // ======================================================================
    // Page: Data Transaksi (/transactions)
    // ======================================================================
    const txTableBody = document.getElementById("txTableBody");
    if (txTableBody) {
        const dropzone = document.getElementById("csvDropzone");
        const fileInput = document.getElementById("csvFileInput");
        const uploadAlert = document.getElementById("uploadAlertBox");
        const uploadProgress = document.getElementById("uploadLoading");
        const searchInput = document.getElementById("txSearchInput");
        const startDateInput = document.getElementById("txStartDate");
        const endDateInput = document.getElementById("txEndDate");
        const resetFilterBtn = document.getElementById("txResetFilterBtn");
        const paginationEl = document.getElementById("txPagination");
        const countInfoEl = document.getElementById("txCountInfo");

        let currentTxPage = 1;

        async function fetchTransactions(page = 1) {
            currentTxPage = page;
            const params = new URLSearchParams({
                search: searchInput ? searchInput.value.trim() : "",
                start_date: startDateInput ? startDateInput.value : "",
                end_date: endDateInput ? endDateInput.value : "",
                page: String(page),
                per_page: "20",
            });

            txTableBody.innerHTML =
                '<tr><td colspan="5" class="text-center text-muted py-4">Memuat data transaksi...</td></tr>';

            try {
                const res = await fetch(`/api/transactions?${params.toString()}`);
                const data = await res.json();

                if (!data.available) {
                    txTableBody.innerHTML = `<tr><td colspan="5" class="text-center py-5">
                        <div class="fw-semibold text-dark mb-1">Data transaksi belum tersedia</div>
                        <div class="text-muted small">Silakan unggah file CSV transaksi dengan kolom TransactionID, CustomerID, Products, dan Timestamp.</div>
                    </td></tr>`;
                    if (countInfoEl) countInfoEl.textContent = "0 transaksi";
                    if (paginationEl) paginationEl.innerHTML = "";
                    return;
                }

                if (!data.items.length) {
                    txTableBody.innerHTML = `<tr><td colspan="5" class="text-center py-4 text-muted">
                        Tidak ditemukan transaksi yang cocok dengan filter pencarian.
                    </td></tr>`;
                    if (countInfoEl) countInfoEl.textContent = "0 transaksi ditemukan";
                    if (paginationEl) paginationEl.innerHTML = "";
                    return;
                }

                txTableBody.innerHTML = data.items
                    .map((row) => {
                        const pills = row.products
                            .map((p) => `<span class="product-pill">${escapeHtml(p)}</span>`)
                            .join("");
                        return `<tr>
                            <td class="fw-semibold text-nowrap">${escapeHtml(row.transaction_id)}</td>
                            <td class="text-nowrap">${escapeHtml(row.customer_id)}</td>
                            <td>${pills}</td>
                            <td class="text-center"><span class="badge-soft-indigo">${row.item_count} item</span></td>
                            <td class="text-nowrap text-muted small">${escapeHtml(row.timestamp)}</td>
                        </tr>`;
                    })
                    .join("");

                if (countInfoEl) {
                    countInfoEl.textContent = `Menampilkan halaman ${data.page} dari ${data.total_pages} (${fmtInt(data.total)} transaksi)`;
                }
                renderPagination(paginationEl, data.page, data.total_pages, fetchTransactions);
            } catch (err) {
                txTableBody.innerHTML = `<tr><td colspan="5" class="text-center text-danger py-4">
                    Gagal memuat data transaksi: ${escapeHtml(err.message)}
                </td></tr>`;
            }
        }

        async function uploadCsvFile(file) {
            if (!file) return;
            const formData = new FormData();
            formData.append("file", file);

            if (uploadProgress) uploadProgress.classList.add("active");
            if (uploadAlert) uploadAlert.innerHTML = "";

            try {
                const res = await fetch("/api/transactions/upload", {
                    method: "POST",
                    body: formData,
                });
                const data = await res.json();

                if (!res.ok || !data.success) {
                    showAlert(uploadAlert, "error", data.error || "Upload gagal.");
                    return;
                }

                showAlert(uploadAlert, "success", data.message);

                const statTx = document.getElementById("statTxCount");
                const statCust = document.getElementById("statCustCount");
                const statProd = document.getElementById("statProdCount");
                const statSource = document.getElementById("statTxSource");

                if (statTx && data.summary) statTx.textContent = fmtInt(data.summary.valid_transactions);
                if (statCust && data.summary) statCust.textContent = fmtInt(data.summary.unique_customers);
                if (statProd && data.summary) statProd.textContent = fmtInt(data.summary.unique_products);
                if (statSource && data.stats) statSource.textContent = data.stats.transaction_source;

                if (startDateInput && data.summary && data.summary.date_min) {
                    startDateInput.min = data.summary.date_min;
                    startDateInput.max = data.summary.date_max || "";
                }
                if (endDateInput && data.summary && data.summary.date_max) {
                    endDateInput.min = data.summary.date_min || "";
                    endDateInput.max = data.summary.date_max;
                }

                fetchTransactions(1);
            } catch (err) {
                showAlert(uploadAlert, "error", `Terjadi kesalahan jaringan: ${err.message}`);
            } finally {
                if (uploadProgress) uploadProgress.classList.remove("active");
                if (fileInput) fileInput.value = "";
            }
        }

        if (dropzone && fileInput) {
            dropzone.addEventListener("click", () => fileInput.click());
            fileInput.addEventListener("change", (e) => {
                if (e.target.files && e.target.files[0]) {
                    uploadCsvFile(e.target.files[0]);
                }
            });
            dropzone.addEventListener("dragover", (e) => {
                e.preventDefault();
                dropzone.classList.add("drag-over");
            });
            dropzone.addEventListener("dragleave", () => dropzone.classList.remove("drag-over"));
            dropzone.addEventListener("drop", (e) => {
                e.preventDefault();
                dropzone.classList.remove("drag-over");
                if (e.dataTransfer.files && e.dataTransfer.files[0]) {
                    uploadCsvFile(e.dataTransfer.files[0]);
                }
            });
        }

        if (searchInput) {
            searchInput.addEventListener(
                "input",
                debounce(() => fetchTransactions(1), 300)
            );
        }
        if (startDateInput) startDateInput.addEventListener("change", () => fetchTransactions(1));
        if (endDateInput) endDateInput.addEventListener("change", () => fetchTransactions(1));
        if (resetFilterBtn) {
            resetFilterBtn.addEventListener("click", () => {
                if (searchInput) searchInput.value = "";
                if (startDateInput) startDateInput.value = "";
                if (endDateInput) endDateInput.value = "";
                fetchTransactions(1);
            });
        }

        fetchTransactions(1);
    }

    // ======================================================================
    // Page: Analisis Apriori (/analysis)
    // ======================================================================
    const aprioriForm = document.getElementById("aprioriForm");
    if (aprioriForm) {
        const minSupRange = document.getElementById("minSupportRange");
        const minSupInput = document.getElementById("minSupportInput");
        const minConfRange = document.getElementById("minConfidenceRange");
        const minConfInput = document.getElementById("minConfidenceInput");
        const maxLenSelect = document.getElementById("maxLenSelect");
        const runBtn = document.getElementById("runAprioriBtn");
        const resetBtn = document.getElementById("resetParamBtn");
        const loadingPanel = document.getElementById("aprioriLoading");
        const alertBox = document.getElementById("aprioriAlertBox");
        const previewBody = document.getElementById("aprioriPreviewBody");

        const defaultSup = parseFloat(aprioriForm.dataset.defaultSupport || "0.02");
        const defaultConf = parseFloat(aprioriForm.dataset.defaultConfidence || "0.35");

        function syncInputs(rangeEl, numEl) {
            if (!rangeEl || !numEl) return;
            rangeEl.addEventListener("input", () => {
                numEl.value = rangeEl.value;
            });
            numEl.addEventListener("input", () => {
                const v = parseFloat(numEl.value);
                if (!Number.isNaN(v)) rangeEl.value = v;
            });
        }

        syncInputs(minSupRange, minSupInput);
        syncInputs(minConfRange, minConfInput);

        if (resetBtn) {
            resetBtn.addEventListener("click", () => {
                if (minSupRange) minSupRange.value = defaultSup;
                if (minSupInput) minSupInput.value = defaultSup;
                if (minConfRange) minConfRange.value = defaultConf;
                if (minConfInput) minConfInput.value = defaultConf;
                if (maxLenSelect) maxLenSelect.value = "all";
                if (alertBox) alertBox.innerHTML = "";
            });
        }

        aprioriForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            if (alertBox) alertBox.innerHTML = "";
            if (loadingPanel) loadingPanel.classList.add("active");
            if (runBtn) runBtn.disabled = true;

            try {
                const payload = {
                    min_support: parseFloat(minSupInput.value),
                    min_confidence: parseFloat(minConfInput.value),
                    max_len: maxLenSelect ? maxLenSelect.value : "all",
                };

                const res = await fetch("/api/apriori/run", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload),
                });
                const data = await res.json();

                if (!res.ok || !data.success) {
                    showAlert(alertBox, "error", data.error || "Analisis gagal dijalankan.");
                    return;
                }

                showAlert(alertBox, "success", data.message);

                const resItemsets = document.getElementById("resultItemsetsCount");
                const resRules = document.getElementById("resultRulesCount");
                const resDuration = document.getElementById("resultDurationMs");
                const resTimestamp = document.getElementById("resultLastRun");

                if (resItemsets) resItemsets.textContent = fmtInt(data.meta.total_itemsets);
                if (resRules) resRules.textContent = fmtInt(data.meta.total_rules);
                if (resDuration) resDuration.textContent = `${data.meta.execution_time_ms} ms`;
                if (resTimestamp) resTimestamp.textContent = data.meta.last_run_at;

                if (previewBody) {
                    if (!data.top_rules || !data.top_rules.length) {
                        previewBody.innerHTML = `<tr><td colspan="5" class="text-center py-4 text-muted">
                            Tidak ada association rule yang memenuhi Minimum Support & Confidence tersebut. Coba turunkan nilai ambang batas.
                        </td></tr>`;
                    } else {
                        previewBody.innerHTML = data.top_rules
                            .map((r) => {
                                const badgeCls =
                                    r.association_type === "Positif"
                                        ? "badge-soft-green"
                                        : r.association_type === "Negatif"
                                        ? "badge-soft-amber"
                                        : "badge-soft-neutral";
                                return `<tr>
                                    <td class="fw-semibold">${escapeHtml(r.antecedents)} → ${escapeHtml(r.consequents)}</td>
                                    <td>${fmtPct(r.support)}</td>
                                    <td>${fmtPct(r.confidence)}</td>
                                    <td class="fw-semibold">${fmtNum(r.lift)}</td>
                                    <td><span class="${badgeCls}">${escapeHtml(r.association_type)}</span></td>
                                </tr>`;
                            })
                            .join("");
                    }
                }
            } catch (err) {
                showAlert(alertBox, "error", `Terjadi kesalahan saat menjalankan analisis: ${err.message}`);
            } finally {
                if (loadingPanel) loadingPanel.classList.remove("active");
                if (runBtn) runBtn.disabled = false;
            }
        });
    }

    // ======================================================================
    // Page: Frequent Itemsets (/itemsets)
    // ======================================================================
    const itemsetsTableBody = document.getElementById("itemsetsTableBody");
    if (itemsetsTableBody) {
        const searchEl = document.getElementById("itemsetSearchInput");
        const sizeEl = document.getElementById("itemsetSizeFilter");
        const paginationEl = document.getElementById("itemsetsPagination");
        const infoEl = document.getElementById("itemsetsCountInfo");

        async function fetchItemsets(page = 1) {
            const params = new URLSearchParams({
                search: searchEl ? searchEl.value.trim() : "",
                item_count: sizeEl ? sizeEl.value : "all",
                page: String(page),
                per_page: "25",
            });

            try {
                const res = await fetch(`/api/itemsets?${params.toString()}`);
                const data = await res.json();

                if (!data.available || !data.items.length) {
                    itemsetsTableBody.innerHTML = `<tr><td colspan="4" class="text-center py-4 text-muted">
                        ${data.available ? "Tidak ada kombinasi produk yang cocok." : "Data frequent itemsets belum tersedia."}
                    </td></tr>`;
                    if (infoEl) infoEl.textContent = "0 itemset";
                    if (paginationEl) paginationEl.innerHTML = "";
                    return;
                }

                itemsetsTableBody.innerHTML = data.items
                    .map((row) => {
                        const pills = row.products
                            .map((p) => `<span class="product-pill">${escapeHtml(p)}</span>`)
                            .join("");
                        return `<tr>
                            <td class="fw-bold text-indigo-600">#${row.rank}</td>
                            <td>${pills}</td>
                            <td><span class="badge-soft-indigo">${row.item_count} Item</span></td>
                            <td>
                                <span class="fw-semibold">${fmtPct(row.support)}</span>
                                <span class="text-muted small ms-1">(${row.support.toFixed(4)})</span>
                            </td>
                        </tr>`;
                    })
                    .join("");

                if (infoEl) {
                    infoEl.textContent = `Halaman ${data.page} dari ${data.total_pages} (${fmtInt(data.total)} itemsets)`;
                }
                renderPagination(paginationEl, data.page, data.total_pages, fetchItemsets);
            } catch (err) {
                itemsetsTableBody.innerHTML = `<tr><td colspan="4" class="text-center text-danger py-4">
                    Gagal memuat data: ${escapeHtml(err.message)}
                </td></tr>`;
            }
        }

        if (searchEl) searchEl.addEventListener("input", debounce(() => fetchItemsets(1), 250));
        if (sizeEl) sizeEl.addEventListener("change", () => fetchItemsets(1));
        fetchItemsets(1);
    }

    // ======================================================================
    // Page: Association Rules (/rules)
    // ======================================================================
    const rulesTableBody = document.getElementById("rulesTableBody");
    if (rulesTableBody) {
        const searchEl = document.getElementById("rulesSearchInput");
        const minLiftEl = document.getElementById("rulesMinLift");
        const minConfEl = document.getElementById("rulesMinConf");
        const typeEl = document.getElementById("rulesTypeFilter");
        const sortByEl = document.getElementById("rulesSortBy");
        const sortDirEl = document.getElementById("rulesSortDir");
        const resetBtn = document.getElementById("rulesResetBtn");
        const paginationEl = document.getElementById("rulesPagination");
        const infoEl = document.getElementById("rulesCountInfo");

        async function fetchRules(page = 1) {
            const params = new URLSearchParams({
                search: searchEl ? searchEl.value.trim() : "",
                min_lift: minLiftEl ? minLiftEl.value.trim() : "",
                min_confidence: minConfEl ? minConfEl.value.trim() : "",
                association_type: typeEl ? typeEl.value : "all",
                sort_by: sortByEl ? sortByEl.value : "lift",
                sort_dir: sortDirEl ? sortDirEl.value : "desc",
                page: String(page),
                per_page: "25",
            });

            try {
                const res = await fetch(`/api/rules?${params.toString()}`);
                const data = await res.json();

                if (!data.available || !data.items.length) {
                    rulesTableBody.innerHTML = `<tr><td colspan="6" class="text-center py-4 text-muted">
                        ${data.available ? "Tidak ada aturan asosiasi yang sesuai filter." : "Data association rules belum tersedia."}
                    </td></tr>`;
                    if (infoEl) infoEl.textContent = "0 aturan";
                    if (paginationEl) paginationEl.innerHTML = "";
                    return;
                }

                rulesTableBody.innerHTML = data.items
                    .map((row) => {
                        let badgeHtml = "";
                        if (row.association_type === "Positif") {
                            badgeHtml = '<span class="badge-soft-green">Lift &gt; 1: Asosiasi Positif</span>';
                        } else if (row.association_type === "Netral") {
                            badgeHtml = '<span class="badge-soft-neutral">Lift = 1: Tidak Ada Asosiasi</span>';
                        } else {
                            badgeHtml = '<span class="badge-soft-amber">Lift &lt; 1: Asosiasi Negatif</span>';
                        }

                        return `<tr>
                            <td><span class="product-pill">${escapeHtml(row.antecedents)}</span></td>
                            <td><span class="product-pill">${escapeHtml(row.consequents)}</span></td>
                            <td class="fw-medium">${fmtPct(row.support)}</td>
                            <td class="fw-medium">${fmtPct(row.confidence)}</td>
                            <td class="fw-bold">${fmtNum(row.lift)}</td>
                            <td>${badgeHtml}</td>
                        </tr>`;
                    })
                    .join("");

                if (infoEl) {
                    infoEl.textContent = `Halaman ${data.page} dari ${data.total_pages} (${fmtInt(data.total)} aturan)`;
                }
                renderPagination(paginationEl, data.page, data.total_pages, fetchRules);
            } catch (err) {
                rulesTableBody.innerHTML = `<tr><td colspan="6" class="text-center text-danger py-4">
                    Gagal memuat association rules: ${escapeHtml(err.message)}
                </td></tr>`;
            }
        }

        [searchEl, minLiftEl, minConfEl].forEach((el) => {
            if (el) el.addEventListener("input", debounce(() => fetchRules(1), 250));
        });
        [typeEl, sortByEl, sortDirEl].forEach((el) => {
            if (el) el.addEventListener("change", () => fetchRules(1));
        });

        if (resetBtn) {
            resetBtn.addEventListener("click", () => {
                if (searchEl) searchEl.value = "";
                if (minLiftEl) minLiftEl.value = "";
                if (minConfEl) minConfEl.value = "";
                if (typeEl) typeEl.value = "all";
                if (sortByEl) sortByEl.value = "lift";
                if (sortDirEl) sortDirEl.value = "desc";
                fetchRules(1);
            });
        }

        fetchRules(1);
    }
})();
