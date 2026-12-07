/** @odoo-module **/

import { Component, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { Dialog } from "@web/core/dialog/dialog";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";

const DRAG_TYPE = "application/x-wasat-product";
const OPEN_KEY = "wasat_quotation_report.gallery_open";
const DOCK_KEY = "wasat_quotation_report.gallery_docked";

function m2oId(value) {
    if (!value) {
        return false;
    }
    return Array.isArray(value) ? value[0] : value.id;
}

function imageUrl(product, size = "image_256") {
    return `/web/image/product.product/${product.id}/${size}?unique=${encodeURIComponent(product.write_date || "")}`;
}

/**
 * Big preview of one product, with the print options of the line to add.
 */
export class ProductGalleryPreview extends Component {
    static template = "wasat_quotation_report.ProductGalleryPreview";
    static components = { Dialog };
    static props = {
        product: Object,
        formatPrice: Function,
        defaultLang: String,
        defaultShowDescription: Boolean,
        onAdd: Function,
        close: Function,
    };

    setup() {
        this.state = useState({
            qty: 1,
            lang: this.props.defaultLang || "both",
            showDescription: this.props.defaultShowDescription,
        });
        this.langOptions = [
            ["ar", _t("Arabic")],
            ["en", _t("English")],
            ["both", _t("Arabic + English")],
        ];
    }

    get imageUrl() {
        return imageUrl(this.props.product, "image_1024");
    }

    async add() {
        const qty = parseFloat(this.state.qty) || 1;
        await this.props.onAdd(this.props.product, {
            qty,
            name_lang: this.state.lang,
            show_description: this.state.showDescription,
        });
        this.props.close();
    }
}

/**
 * Product Gallery shown above the order lines of a quotation:
 * search / filter products by picture, click "+" or drag a card onto the lines.
 */
export class ProductGallery extends Component {
    static template = "wasat_quotation_report.ProductGallery";
    static props = { ...standardWidgetProps };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.dialog = useService("dialog");
        this.root = useRef("root");
        this.state = useState({
            open: localStorage.getItem(OPEN_KEY) !== "0",
            // side panel by default; "0" = above the order lines
            docked: localStorage.getItem(DOCK_KEY) !== "0",
            top: 0,
            loaded: false,
            loading: false,
            products: [],
            search: "",
            categId: false,
            dragging: false,
            dropOver: false,
            busyId: false,
        });
        this.currency = { symbol: "", position: "after", digits: 2 };

        // drop onto the order lines list (delegated: the list re-renders often)
        this.onDocDragOver = (ev) => {
            if (!this.state.dragging) {
                return;
            }
            const target = this.dropTargetOf(ev.target);
            if (target) {
                ev.preventDefault();
                ev.dataTransfer.dropEffect = "copy";
            }
            this.highlight(target);
        };
        this.onDocDrop = (ev) => {
            if (!this.state.dragging) {
                return;
            }
            const target = this.dropTargetOf(ev.target);
            this.highlight(null);
            if (target) {
                ev.preventDefault();
                this.dropProduct(ev);
            }
        };
        // the side panel starts under the control panel (breadcrumbs / buttons)
        this.measure = () => {
            const form = this.root.el && this.root.el.closest(".o_action, .o_form_view");
            const content = form && (form.querySelector(".o_content") || form);
            const top = content ? Math.max(0, Math.round(content.getBoundingClientRect().top)) : 0;
            if (top !== this.state.top) {
                this.state.top = top;
            }
        };
        onMounted(() => {
            this.measure();
            window.addEventListener("resize", this.measure);
            document.addEventListener("dragover", this.onDocDragOver);
            document.addEventListener("drop", this.onDocDrop);
            if (this.state.open) {
                this.load();
            }
        });
        onWillUnmount(() => {
            window.removeEventListener("resize", this.measure);
            document.removeEventListener("dragover", this.onDocDragOver);
            document.removeEventListener("drop", this.onDocDrop);
            this.highlight(null);
        });
    }

    // ------------------------------------------------------------------
    // Data
    // ------------------------------------------------------------------
    async load() {
        this.state.loading = true;
        try {
            const record = this.props.record;
            const data = await this.orm.call("sale.order", "wq_gallery_products", [], {
                order_id: record.resId || false,
                pricelist_id: m2oId(record.data.pricelist_id),
            });
            this.currency = data.currency;
            this.state.products = data.products;
            this.state.loaded = true;
        } finally {
            this.state.loading = false;
        }
    }

    get categories() {
        const seen = new Map();
        for (const p of this.state.products) {
            if (!seen.has(p.categ_id)) {
                seen.set(p.categ_id, { id: p.categ_id, name: p.categ_name, count: 0 });
            }
            seen.get(p.categ_id).count++;
        }
        return [...seen.values()];
    }

    get filteredProducts() {
        const terms = this.state.search.trim().toLowerCase().split(/\s+/).filter(Boolean);
        return this.state.products.filter((p) => {
            if (this.state.categId && p.categ_id !== this.state.categId) {
                return false;
            }
            if (!terms.length) {
                return true;
            }
            const hay = [p.code, p.name_ar, p.name_en, p.desc_ar, p.desc_en].join(" ").toLowerCase();
            return terms.every((t) => hay.includes(t));
        });
    }

    get countInOrder() {
        return this.state.products.filter((p) => p.qty_in_order > 0).length;
    }

    get sideStyle() {
        const top = this.state.top || 0;
        return `top: ${top}px; height: calc(100vh - ${top}px);`;
    }

    get defaultLang() {
        return this.props.record.data.wq_report_lang || "both";
    }

    get defaultShowDescription() {
        const value = this.props.record.data.wq_show_description;
        return value === undefined ? true : Boolean(value);
    }

    // ------------------------------------------------------------------
    // Display helpers
    // ------------------------------------------------------------------
    imageUrl(product) {
        return imageUrl(product);
    }

    secondName(product) {
        return product.name_en && product.name_en !== product.name_ar ? product.name_en : "";
    }

    shortDesc(product) {
        return product.desc_ar || product.desc_en || "";
    }

    formatPrice(amount) {
        const digits = this.currency.digits ?? 2;
        const value = (amount || 0).toLocaleString("en-US", {
            minimumFractionDigits: digits,
            maximumFractionDigits: digits,
        });
        return this.currency.position === "before"
            ? `${this.currency.symbol} ${value}`
            : `${value} ${this.currency.symbol}`;
    }

    formatQty(qty) {
        return Number.isInteger(qty) ? String(qty) : qty.toFixed(2);
    }

    // ------------------------------------------------------------------
    // Actions
    // ------------------------------------------------------------------
    toggle() {
        this.state.open = !this.state.open;
        localStorage.setItem(OPEN_KEY, this.state.open ? "1" : "0");
        this.measure();
        if (this.state.open && !this.state.loaded) {
            this.load();
        }
    }

    toggleDock() {
        this.state.docked = !this.state.docked;
        localStorage.setItem(DOCK_KEY, this.state.docked ? "1" : "0");
        if (!this.state.open) {
            this.state.open = true;
            localStorage.setItem(OPEN_KEY, "1");
        }
        if (!this.state.loaded) {
            this.load();
        }
        this.measure();
    }

    selectCategory(categId) {
        this.state.categId = this.state.categId === categId ? false : categId;
    }

    /** The quotation must exist in the database before its lines are changed. */
    async ensureSaved() {
        const record = this.props.record;
        const saved = await record.save();
        if (saved === false || !record.resId) {
            this.notification.add(_t("Fill in the required fields (e.g. Customer) before adding products."), {
                type: "warning",
            });
            return false;
        }
        return true;
    }

    async addProduct(product, options = {}) {
        if (this.props.readonly || this.state.busyId) {
            return;
        }
        const record = this.props.record;
        this.state.busyId = product.id;
        try {
            if (!(await this.ensureSaved())) {
                return;
            }
            const qty = options.qty || 1;
            await this.orm.call("sale.order", "wq_gallery_add_product", [[record.resId], product.id], {
                qty,
                name_lang: options.name_lang || false,
                show_description: options.show_description ?? null,
            });
            await record.load();
            product.qty_in_order = (product.qty_in_order || 0) + qty;
            this.notification.add(_t("%s added to the quotation", product.name_ar || product.name_en), {
                type: "success",
            });
        } finally {
            this.state.busyId = false;
        }
    }

    /** Set the total quantity of the product in the quotation (0 removes it). */
    async setQty(product, qty) {
        if (this.props.readonly || this.state.busyId) {
            return;
        }
        qty = Math.max(0, Math.round((parseFloat(qty) || 0) * 100) / 100);
        if (qty === (product.qty_in_order || 0)) {
            return;
        }
        const record = this.props.record;
        this.state.busyId = product.id;
        try {
            if (!(await this.ensureSaved())) {
                return;
            }
            product.qty_in_order = await this.orm.call("sale.order", "wq_gallery_set_qty", [
                [record.resId],
                product.id,
                qty,
            ]);
            await record.load();
        } finally {
            this.state.busyId = false;
        }
    }

    increase(product) {
        return this.setQty(product, (product.qty_in_order || 0) + 1);
    }

    decrease(product) {
        return this.setQty(product, (product.qty_in_order || 0) - 1);
    }

    onQtyChange(ev, product) {
        const value = ev.target.value;
        if (value === "" || isNaN(parseFloat(value))) {
            ev.target.value = this.formatQty(product.qty_in_order || 0);
            return;
        }
        this.setQty(product, value);
    }

    onQtyKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            ev.target.blur();
        }
    }

    openPreview(product) {
        this.dialog.add(ProductGalleryPreview, {
            product,
            formatPrice: this.formatPrice.bind(this),
            defaultLang: this.defaultLang,
            defaultShowDescription: this.defaultShowDescription,
            onAdd: (p, options) => this.addProduct(p, options),
        });
    }

    // ------------------------------------------------------------------
    // Drag & drop
    // ------------------------------------------------------------------
    onDragStart(ev, product) {
        if (this.props.readonly) {
            ev.preventDefault();
            return;
        }
        ev.dataTransfer.effectAllowed = "copy";
        ev.dataTransfer.setData(DRAG_TYPE, String(product.id));
        ev.dataTransfer.setData("text/plain", product.name_ar || product.name_en);
        const img = ev.currentTarget.querySelector("img");
        if (img) {
            ev.dataTransfer.setDragImage(img, 40, 40);
        }
        this.state.dragging = true;
    }

    onDragEnd() {
        this.state.dragging = false;
        this.state.dropOver = false;
        this.highlight(null);
    }

    dropTargetOf(el) {
        if (!(el instanceof Element)) {
            return null;
        }
        return (
            el.closest(".o_wq_gallery_dropzone") ||
            el.closest(".o_field_widget[name='order_line']")
        );
    }

    highlight(target) {
        const form = this.root.el && this.root.el.closest(".o_form_view, .o_form_renderer");
        const lines = form && form.querySelector(".o_field_widget[name='order_line']");
        if (lines) {
            lines.classList.toggle("o_wq_drop_target", Boolean(target) && target === lines);
        }
        this.state.dropOver = Boolean(target);
    }

    dropProduct(ev) {
        const productId = parseInt(ev.dataTransfer.getData(DRAG_TYPE));
        this.state.dragging = false;
        this.state.dropOver = false;
        const product = this.state.products.find((p) => p.id === productId);
        if (product) {
            this.addProduct(product);
        }
    }
}

registry.category("view_widgets").add("wq_product_gallery", {
    component: ProductGallery,
});
