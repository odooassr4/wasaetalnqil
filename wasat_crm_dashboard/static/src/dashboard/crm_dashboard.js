/** @odoo-module **/

import { Component, onWillStart, onWillUnmount, useEffect, useRef, useState } from "@odoo/owl";
import { loadBundle } from "@web/core/assets";
import { _t } from "@web/core/l10n/translation";
import { localization } from "@web/core/l10n/localization";
import { Domain } from "@web/core/domain";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";

const { DateTime } = luxon;

// brand gradient of the Wasat documents (teal -> blue) and the chart palette
const PALETTE = ["#0f9d8a", "#1f6fd1", "#6a4bd8", "#e8618c", "#f2a541", "#38b2d8", "#8a97a8", "#2bb673"];
const STAGE_PALETTE = ["#9ad8cf", "#38b2d8", "#1f6fd1", "#6a4bd8", "#e8618c", "#f2a541", "#2bb673"];

const KPI_STYLE = {
    sales: { icon: "fa-shopping-cart", tone: "t-violet" },
    won_amount: { icon: "fa-trophy", tone: "t-blue" },
    won_count: { icon: "fa-handshake-o", tone: "t-indigo" },
    win_rate: { icon: "fa-bullseye", tone: "t-green" },
    avg_days: { icon: "fa-hourglass-half", tone: "t-rose" },
    pipeline: { icon: "fa-filter", tone: "t-purple" },
    weighted: { icon: "fa-line-chart", tone: "t-navy" },
    open_age: { icon: "fa-clock-o", tone: "t-teal" },
    new_count: { icon: "fa-star", tone: "t-amber" },
};

const PRESETS = [
    { key: "month", label: _t("This month") },
    { key: "quarter", label: _t("This quarter") },
    { key: "year", label: _t("This year") },
    { key: "last12", label: _t("Last 12 months") },
    { key: "custom", label: _t("Custom") },
];

function presetRange(key) {
    const today = DateTime.local().startOf("day");
    switch (key) {
        case "month":
            return [today.startOf("month"), today];
        case "quarter":
            return [today.startOf("quarter"), today];
        case "last12":
            return [today.minus({ months: 12 }).plus({ days: 1 }), today];
        default:
            return [today.startOf("year"), today];
    }
}

export class WasatCrmDashboard extends Component {
    static template = "wasat_crm_dashboard.Dashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.charts = [];
        this.chartRefs = {
            trend: useRef("trendChart"),
            stage: useRef("stageChart"),
            agentStage: useRef("agentStageChart"),
            country: useRef("countryChart"),
            industry: useRef("industryChart"),
            sourceMonth: useRef("sourceMonthChart"),
            lost: useRef("lostChart"),
        };
        this.tabs = [
            { key: "overview", label: _t("Overview"), icon: "fa-tachometer" },
            { key: "team", label: _t("Team"), icon: "fa-users" },
            { key: "geo", label: _t("Geography"), icon: "fa-globe" },
            { key: "opportunities", label: _t("Opportunities"), icon: "fa-list-ul" },
            { key: "breakdowns", label: _t("Breakdowns"), icon: "fa-pie-chart" },
        ];
        this.presets = PRESETS;
        const [from, to] = presetRange("year");
        this.state = useState({
            tab: "overview",
            loading: true,
            options: null,
            data: null,
            search: "",
            filters: {
                scope: "team",
                user_ids: [],
                team_id: false,
                stage_id: false,
                campaign_id: false,
                source_id: false,
                preset: "year",
                date_from: from.toISODate(),
                date_to: to.toISODate(),
            },
        });

        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
            const options = await this.orm.call("wasat.crm.dashboard", "get_filter_options", []);
            this.state.options = options;
            this.state.filters.scope = options.default_scope;
            await this.load();
        });
        useEffect(
            () => {
                this.renderCharts();
            },
            () => [this.state.data, this.state.tab]
        );
        onWillUnmount(() => this.destroyCharts());
    }

    // ------------------------------------------------------------------
    // data
    // ------------------------------------------------------------------
    async load() {
        this.state.loading = true;
        const f = this.state.filters;
        const filters = {
            scope: f.scope,
            user_ids: f.user_ids,
            team_id: f.team_id,
            stage_id: f.stage_id,
            campaign_id: f.campaign_id,
            source_id: f.source_id,
            date_from: f.date_from,
            date_to: f.date_to,
        };
        try {
            this.state.data = await this.orm.call("wasat.crm.dashboard", "get_dashboard_data", [filters]);
        } finally {
            this.state.loading = false;
        }
    }

    setScope(scope) {
        this.state.filters.scope = scope;
        if (scope === "mine") {
            this.state.filters.user_ids = [];
        }
        this.load();
    }

    onSelect(key, ev) {
        const value = parseInt(ev.target.value) || false;
        if (key === "user_id") {
            this.state.filters.user_ids = value ? [value] : [];
        } else {
            this.state.filters[key] = value;
        }
        this.load();
    }

    setPreset(key) {
        this.state.filters.preset = key;
        if (key !== "custom") {
            const [from, to] = presetRange(key);
            this.state.filters.date_from = from.toISODate();
            this.state.filters.date_to = to.toISODate();
            this.load();
        }
    }

    onDate(key, ev) {
        if (!ev.target.value) {
            return;
        }
        this.state.filters[key] = ev.target.value;
        this.state.filters.preset = "custom";
        this.load();
    }

    resetFilters() {
        const [from, to] = presetRange("year");
        Object.assign(this.state.filters, {
            user_ids: [],
            team_id: false,
            stage_id: false,
            campaign_id: false,
            source_id: false,
            preset: "year",
            date_from: from.toISODate(),
            date_to: to.toISODate(),
        });
        this.load();
    }

    setTab(key) {
        this.state.tab = key;
    }

    // ------------------------------------------------------------------
    // formatting
    // ------------------------------------------------------------------
    get locale() {
        return (user.lang || "en_US").replace("_", "-");
    }

    get isRtl() {
        return localization.direction === "rtl";
    }

    get greeting() {
        const hour = DateTime.local().hour;
        const name = (this.state.options?.current_user.name || "").split(" ")[0];
        const text = hour < 12 ? _t("Good morning") : hour < 18 ? _t("Good afternoon") : _t("Good evening");
        return `${text}, ${name}`;
    }

    get periodLabel() {
        const p = this.state.data?.period;
        if (!p) {
            return "";
        }
        const fmt = (d) => DateTime.fromISO(d).toFormat("d MMM yyyy");
        return `${fmt(p.from)} – ${fmt(p.to)}`;
    }

    number(value, digits = 0) {
        return new Intl.NumberFormat(this.locale, {
            numberingSystem: "latn",
            maximumFractionDigits: digits,
        }).format(value || 0);
    }

    compact(value) {
        return new Intl.NumberFormat(this.locale, {
            numberingSystem: "latn",
            notation: "compact",
            maximumFractionDigits: 1,
        }).format(value || 0);
    }

    money(value, full = false) {
        const cur = this.state.data?.currency || this.state.options?.currency || {};
        const amount = full ? this.number(value) : this.compact(value);
        return cur.position === "before" ? `${cur.symbol} ${amount}` : `${amount} ${cur.symbol}`;
    }

    formatKpi(kpi) {
        switch (kpi.format) {
            case "money":
                return this.money(kpi.value);
            case "pct":
                return `${this.number(kpi.value, 1)}%`;
            case "days":
                return `${this.number(kpi.value, 1)} ${_t("days")}`;
            default:
                return this.compact(kpi.value);
        }
    }

    kpiStyle(kpi) {
        return KPI_STYLE[kpi.key] || { icon: "fa-bar-chart", tone: "t-blue" };
    }

    deltaInfo(kpi) {
        if (kpi.delta === undefined) {
            return null;
        }
        if (kpi.delta === null) {
            return { text: _t("new"), cls: "neutral", icon: "fa-minus" };
        }
        const good = kpi.better === "down" ? kpi.delta <= 0 : kpi.delta >= 0;
        const sign = kpi.delta > 0 ? "+" : "";
        return {
            text: `${sign}${this.number(kpi.delta, 1)}${kpi.delta_unit === "pts" ? " " + _t("pts") : "%"}`,
            cls: kpi.delta === 0 ? "neutral" : good ? "good" : "bad",
            icon: kpi.delta > 0 ? "fa-arrow-up" : kpi.delta < 0 ? "fa-arrow-down" : "fa-minus",
        };
    }

    monthLabel(iso) {
        return DateTime.fromISO(iso).toFormat("MMM yy");
    }

    dateLabel(iso) {
        return iso ? DateTime.fromISO(iso).toFormat("d MMM yyyy") : "";
    }

    initials(name) {
        return (name || "?")
            .split(" ")
            .filter(Boolean)
            .slice(0, 2)
            .map((w) => w[0])
            .join("")
            .toUpperCase();
    }

    avatarColor(index) {
        return PALETTE[index % PALETTE.length];
    }

    // ------------------------------------------------------------------
    // derived data for templates
    // ------------------------------------------------------------------
    get agentMax() {
        const agents = this.state.data?.agents || [];
        return {
            open: Math.max(1, ...agents.map((a) => a.open)),
            won: Math.max(1, ...agents.map((a) => a.won)),
            win_rate: Math.max(1, ...agents.map((a) => a.win_rate)),
            won_amount: Math.max(1, ...agents.map((a) => a.won_amount)),
            pipeline: Math.max(1, ...agents.map((a) => a.pipeline)),
            avg_days: Math.max(1, ...agents.map((a) => a.avg_days)),
        };
    }

    barWidth(value, max) {
        return `width: ${Math.max(2, Math.round(((value || 0) / (max || 1)) * 100))}%`;
    }

    get countryMax() {
        return Math.max(1, ...(this.state.data?.countries || []).map((c) => c.amount));
    }

    get countryTotal() {
        return (this.state.data?.countries || []).reduce((s, c) => s + c.amount, 0);
    }

    get filteredOpportunities() {
        const opps = this.state.data?.opportunities || [];
        const q = this.state.search.trim().toLowerCase();
        if (!q) {
            return opps;
        }
        return opps.filter((o) =>
            [o.name, o.partner, o.stage, o.user, o.source, o.campaign].some((v) => (v || "").toLowerCase().includes(q))
        );
    }

    stageClass(stage) {
        const stages = this.state.data?.stage_pipeline.stages || [];
        const index = stages.findIndex((s) => s.name === stage);
        return `stage-${index < 0 ? 0 : index % 6}`;
    }

    get matrixMax() {
        const rows = this.state.data?.breakdowns.stage_matrix.rows || [];
        return Math.max(1, ...rows.flatMap((r) => r.cells));
    }

    heat(value, max, rgb = "31, 111, 209") {
        const alpha = value ? 0.08 + 0.55 * (value / (max || 1)) : 0;
        return `background-color: rgba(${rgb}, ${alpha.toFixed(2)})`;
    }

    get matrixTotals() {
        const rows = this.state.data?.breakdowns.stage_matrix.rows || [];
        const cols = this.state.data?.breakdowns.stage_matrix.columns || [];
        return cols.map((_c, i) => rows.reduce((s, r) => s + r.cells[i], 0));
    }

    get lostTotal() {
        return (this.state.data?.breakdowns.lost_reasons || []).reduce((s, r) => s + r.count, 0);
    }

    // ------------------------------------------------------------------
    // navigation
    // ------------------------------------------------------------------
    openLeads(domain, name, extraContext = {}) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name,
            res_model: "crm.lead",
            views: [
                [false, "list"],
                [false, "kanban"],
                [false, "form"],
            ],
            domain,
            context: { active_test: false, ...extraContext },
        });
    }

    openKpi(kpi) {
        const d = this.state.data.domains;
        const map = {
            sales: () =>
                this.action.doAction({
                    type: "ir.actions.act_window",
                    name: kpi.label,
                    res_model: "sale.order",
                    views: [
                        [false, "list"],
                        [false, "form"],
                    ],
                    domain: d.sales,
                }),
            won_amount: () => this.openLeads(d.won, kpi.label),
            won_count: () => this.openLeads(d.won, kpi.label),
            avg_days: () => this.openLeads(d.won, kpi.label),
            win_rate: () => this.openLeads(Domain.or([d.won, d.lost]).toList(), kpi.label),
            pipeline: () => this.openLeads(d.open, kpi.label),
            weighted: () => this.openLeads(d.open, kpi.label),
            open_age: () => this.openLeads(d.open, kpi.label),
            new_count: () => this.openLeads(d.created, kpi.label),
        };
        (map[kpi.key] || (() => {}))();
    }

    openActivities(kind) {
        const focus = this.state.data.focus;
        const today = DateTime.local().toISODate();
        const op = kind === "overdue" ? "<" : "=";
        this.action.doAction({
            type: "ir.actions.act_window",
            name: kind === "overdue" ? _t("Overdue activities") : _t("Today's activities"),
            res_model: "mail.activity",
            views: [
                [false, "list"],
                [false, "form"],
            ],
            domain: [...focus.activity_domain, ["date_deadline", op, today]],
        });
    }

    openLate() {
        this.openLeads(this.state.data.focus.late_domain, _t("Deals past their expected closing"));
    }

    openStale() {
        this.openLeads(this.state.data.focus.stale_domain, _t("Idle deals"));
    }

    openLead(id) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "crm.lead",
            res_id: id,
            views: [[false, "form"]],
        });
    }

    openAgent(agent) {
        const domain = [...this.state.data.domains.open, ["user_id", "=", agent.user_id || false]];
        this.openLeads(domain, agent.name);
    }

    openCountry(country) {
        const domain = [
            ...this.state.data.domains.won,
            "|",
            ["country_id", "=", country.country_id || false],
            "&",
            ["country_id", "=", false],
            ["partner_id.country_id", "=", country.country_id || false],
        ];
        this.openLeads(domain, country.name);
    }

    // ------------------------------------------------------------------
    // charts
    // ------------------------------------------------------------------
    destroyCharts() {
        for (const chart of this.charts) {
            chart.destroy();
        }
        this.charts = [];
    }

    baseOptions(extra = {}) {
        const compact = (v) => this.compact(v);
        return {
            responsive: true,
            maintainAspectRatio: false,
            animation: { duration: 500 },
            interaction: { mode: "index", intersect: false },
            plugins: {
                legend: {
                    position: "top",
                    align: "start",
                    rtl: this.isRtl,
                    labels: { usePointStyle: true, pointStyle: "circle", boxWidth: 8, boxHeight: 8, padding: 14, color: "#46505c" },
                },
                tooltip: {
                    rtl: this.isRtl,
                    backgroundColor: "#13233a",
                    padding: 10,
                    cornerRadius: 8,
                    titleFont: { weight: "600" },
                },
            },
            scales: {
                x: { grid: { display: false }, ticks: { color: "#7a8592" } },
                y: {
                    grid: { color: "rgba(19, 35, 58, 0.06)" },
                    border: { display: false },
                    ticks: { color: "#7a8592", callback: compact },
                },
            },
            ...extra,
        };
    }

    makeChart(refKey, config) {
        const el = this.chartRefs[refKey].el;
        if (!el) {
            return;
        }
        this.charts.push(new Chart(el, config));
    }

    gradient(refKey, from, to) {
        const el = this.chartRefs[refKey].el;
        const ctx = el.getContext("2d");
        const g = ctx.createLinearGradient(0, 0, 0, el.clientHeight || 300);
        g.addColorStop(0, from);
        g.addColorStop(1, to);
        return g;
    }

    renderCharts() {
        this.destroyCharts();
        const data = this.state.data;
        if (!data || !window.Chart) {
            return;
        }
        const money = (v) => this.money(v, true);
        const tab = this.state.tab;

        if (tab === "overview") {
            const t = data.trend;
            if (this.chartRefs.trend.el) {
                this.makeChart("trend", {
                    data: {
                        labels: t.months.map((m) => this.monthLabel(m)),
                        datasets: [
                            {
                                type: "bar",
                                label: _t("Won revenue"),
                                data: t.won_amount,
                                backgroundColor: this.gradient("trend", "rgba(31,111,209,0.95)", "rgba(15,157,138,0.75)"),
                                borderRadius: 6,
                                maxBarThickness: 34,
                                yAxisID: "y",
                                order: 2,
                            },
                            {
                                type: "line",
                                label: _t("Confirmed sales"),
                                data: t.sales,
                                borderColor: "#e8618c",
                                backgroundColor: "#e8618c",
                                tension: 0.35,
                                pointRadius: 3,
                                borderWidth: 2.5,
                                yAxisID: "y",
                                order: 1,
                            },
                            {
                                type: "line",
                                label: _t("Won deals"),
                                data: t.won_count,
                                borderColor: "#f2a541",
                                backgroundColor: "#f2a541",
                                borderDash: [5, 4],
                                tension: 0.35,
                                pointRadius: 3,
                                borderWidth: 2,
                                yAxisID: "y1",
                                order: 0,
                            },
                        ],
                    },
                    options: this.baseOptions({
                        scales: {
                            x: { grid: { display: false }, ticks: { color: "#7a8592" } },
                            y: {
                                position: this.isRtl ? "right" : "left",
                                grid: { color: "rgba(19, 35, 58, 0.06)" },
                                border: { display: false },
                                ticks: { color: "#7a8592", callback: (v) => this.compact(v) },
                            },
                            y1: {
                                position: this.isRtl ? "left" : "right",
                                grid: { display: false },
                                border: { display: false },
                                ticks: { color: "#c98a2a", precision: 0 },
                            },
                        },
                        plugins: {
                            ...this.baseOptions().plugins,
                            tooltip: {
                                ...this.baseOptions().plugins.tooltip,
                                callbacks: {
                                    label: (ctx) =>
                                        ` ${ctx.dataset.label}: ${ctx.dataset.yAxisID === "y1" ? ctx.raw : money(ctx.raw)}`,
                                },
                            },
                        },
                    }),
                });
            }
            const sp = data.stage_pipeline;
            this.makeChart("stage", {
                type: "bar",
                data: {
                    labels: sp.stages.map((s, i) => `${s.name} (${sp.counts[i]})`),
                    datasets: sp.series.map((s, i) => ({
                        label: s.name,
                        data: s.data,
                        backgroundColor: PALETTE[i % PALETTE.length],
                        borderRadius: 4,
                        borderSkipped: false,
                        maxBarThickness: 30,
                    })),
                },
                options: this.stackedHorizontal(money, (index) => {
                    const stage = sp.stages[index];
                    this.openLeads([...data.domains.open, ["stage_id", "=", stage.id]], stage.name);
                }),
            });
        }

        if (tab === "team") {
            const agents = data.agents;
            const stages = data.stage_pipeline.stages;
            this.makeChart("agentStage", {
                type: "bar",
                data: {
                    labels: agents.map((a) => a.name),
                    datasets: stages.map((s, i) => ({
                        label: s.name,
                        data: agents.map((a) => a.stages[s.id] || 0),
                        backgroundColor: STAGE_PALETTE[i % STAGE_PALETTE.length],
                        borderRadius: 4,
                        borderSkipped: false,
                        maxBarThickness: 22,
                    })),
                },
                options: this.stackedHorizontal(money, (index) => this.openAgent(agents[index])),
            });
        }

        if (tab === "geo") {
            const countries = data.countries;
            this.makeChart("country", {
                type: "doughnut",
                data: {
                    labels: countries.map((c) => c.name),
                    datasets: [
                        {
                            data: countries.map((c) => c.amount),
                            backgroundColor: countries.map((_c, i) => PALETTE[i % PALETTE.length]),
                            borderWidth: 3,
                            borderColor: "#fff",
                            hoverOffset: 8,
                        },
                    ],
                },
                options: this.doughnutOptions(money, (index) => this.openCountry(countries[index])),
                plugins: [this.centerText(this.money(this.countryTotal), _t("Total won"))],
            });
        }

        if (tab === "breakdowns") {
            const b = data.breakdowns;
            this.makeChart("industry", {
                type: "bar",
                data: {
                    labels: b.industry.map((r) => r.name),
                    datasets: [
                        {
                            label: _t("Won revenue"),
                            data: b.industry.map((r) => r.amount),
                            backgroundColor: b.industry.map((_r, i) => PALETTE[i % PALETTE.length]),
                            borderRadius: 6,
                            maxBarThickness: 26,
                        },
                    ],
                },
                options: {
                    ...this.stackedHorizontal(money),
                    plugins: { ...this.stackedHorizontal(money).plugins, legend: { display: false } },
                },
            });
            this.makeChart("sourceMonth", {
                type: "bar",
                data: {
                    labels: b.source_month.months.map((m) => this.monthLabel(m)),
                    datasets: b.source_month.series.map((s, i) => ({
                        label: s.name,
                        data: s.data,
                        backgroundColor: PALETTE[i % PALETTE.length],
                        borderRadius: 3,
                        maxBarThickness: 30,
                    })),
                },
                options: this.baseOptions({
                    scales: {
                        x: { stacked: true, grid: { display: false }, ticks: { color: "#7a8592" } },
                        y: {
                            stacked: true,
                            grid: { color: "rgba(19, 35, 58, 0.06)" },
                            border: { display: false },
                            ticks: { color: "#7a8592", callback: (v) => this.compact(v) },
                        },
                    },
                    plugins: {
                        ...this.baseOptions().plugins,
                        tooltip: {
                            ...this.baseOptions().plugins.tooltip,
                            callbacks: { label: (ctx) => ` ${ctx.dataset.label}: ${money(ctx.raw)}` },
                        },
                    },
                }),
            });
            this.makeChart("lost", {
                type: "doughnut",
                data: {
                    labels: b.lost_reasons.map((r) => r.name),
                    datasets: [
                        {
                            data: b.lost_reasons.map((r) => r.count),
                            backgroundColor: ["#e8618c", "#f2a541", "#6a4bd8", "#38b2d8", "#8a97a8", "#2bb673"],
                            borderWidth: 3,
                            borderColor: "#fff",
                            hoverOffset: 8,
                        },
                    ],
                },
                options: this.doughnutOptions((v) => this.number(v)),
                plugins: [this.centerText(this.number(this.lostTotal), _t("Lost deals"))],
            });
        }
    }

    stackedHorizontal(money, onClickIndex) {
        const base = this.baseOptions();
        return {
            ...base,
            indexAxis: "y",
            interaction: { mode: "nearest", axis: "y", intersect: false },
            scales: {
                x: {
                    stacked: true,
                    position: "bottom",
                    reverse: this.isRtl,
                    grid: { color: "rgba(19, 35, 58, 0.06)" },
                    border: { display: false },
                    ticks: { color: "#7a8592", callback: (v) => this.compact(v) },
                },
                y: {
                    stacked: true,
                    position: this.isRtl ? "right" : "left",
                    grid: { display: false },
                    border: { display: false },
                    ticks: { color: "#46505c", font: { size: 12 } },
                },
            },
            plugins: {
                ...base.plugins,
                tooltip: { ...base.plugins.tooltip, callbacks: { label: (ctx) => ` ${ctx.dataset.label}: ${money(ctx.raw)}` } },
            },
            onClick: (_ev, elements) => {
                if (onClickIndex && elements.length) {
                    onClickIndex(elements[0].index);
                }
            },
            onHover: (ev, elements) => {
                ev.native.target.style.cursor = onClickIndex && elements.length ? "pointer" : "default";
            },
        };
    }

    centerText(value, caption) {
        return {
            id: "wcdCenterText",
            afterDraw(chart) {
                const { ctx, chartArea } = chart;
                const x = (chartArea.left + chartArea.right) / 2;
                const y = (chartArea.top + chartArea.bottom) / 2;
                ctx.save();
                ctx.textAlign = "center";
                ctx.textBaseline = "middle";
                ctx.fillStyle = "#13233a";
                ctx.font = "700 20px system-ui, sans-serif";
                ctx.fillText(value, x, y - 9);
                ctx.fillStyle = "#7a8592";
                ctx.font = "500 12px system-ui, sans-serif";
                ctx.fillText(caption, x, y + 13);
                ctx.restore();
            },
        };
    }

    doughnutOptions(format, onClickIndex) {
        const base = this.baseOptions();
        return {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "68%",
            plugins: {
                legend: { ...base.plugins.legend, position: "bottom", align: "center" },
                tooltip: { ...base.plugins.tooltip, callbacks: { label: (ctx) => ` ${ctx.label}: ${format(ctx.raw)}` } },
            },
            onClick: (_ev, elements) => {
                if (onClickIndex && elements.length) {
                    onClickIndex(elements[0].index);
                }
            },
        };
    }
}

registry.category("actions").add("wasat_crm_dashboard", WasatCrmDashboard);
