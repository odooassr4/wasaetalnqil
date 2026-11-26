/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

export class AnalyticalDashboard extends Component {
    static template = "analytical_reporting.Dashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
    }

    async drillDownExpenses() {
        return this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "account.analytic.line",
            name: "All Expenses",
            view_mode: "tree,form",
            views: [[false, "list"], [false, "form"]],
            domain: [
                ["amount", "<", 0],
                ["move_line_id.move_id.move_type", "in", ["in_invoice", "in_refund"]],
                ["move_line_id.move_id.state", "=", "posted"],
            ],
            context: { create: false },
        });
    }

    async drillDownRealIncome() {
        return this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "account.analytic.line",
            name: "All Real Income",
            view_mode: "tree,form",
            views: [[false, "list"], [false, "form"]],
            domain: [
                ["amount", ">", 0],
                ["move_line_id.move_id.move_type", "in", ["out_invoice", "out_refund"]],
                ["move_line_id.move_id.state", "=", "posted"],
            ],
            context: { create: false },
        });
    }

    async drillDownExpectedIncome() {
        return this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "sale.order.line",
            name: "All Expected Income",
            view_mode: "tree,form",
            views: [[false, "list"], [false, "form"]],
            domain: [
                ["order_id.state", "in", ["sale", "done"]],
                ["qty_invoiced", "<", "product_uom_qty"],
            ],
            context: { create: false },
        });
    }
}

registry.category("actions").add("analytical_dashboard", AnalyticalDashboard);
