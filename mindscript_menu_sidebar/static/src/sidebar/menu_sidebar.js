import { Component, onWillStart, useEffect, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";

const N_COLORS = 8;

/**
 * Elegant left sidebar listing the current app's menu items with animated
 * accordion submenus. Rendered through the main_components registry as a
 * fixed panel; the action manager is pushed aside with a body class + CSS.
 * The top navbar menu sections are fully hidden while the sidebar is active —
 * the sidebar is the single source of navigation.
 */
export class MindscriptMenuSidebar extends Component {
    static template = "mindscript_menu_sidebar.Sidebar";
    static props = {};

    setup() {
        this.menuService = useService("menu");
        this.state = useState({
            appName: "",
            sections: [],
            openIds: {},           // menuId -> true (accordion state)
            activeId: null,
            homeMenuOpen: false,
            query: "",
        });

        onWillStart(() => this.loadSections());
        useBus(this.env.bus, "MENUS:APP-CHANGED", () => this.loadSections());
        // Enterprise-only event (a plain string constant — harmless elsewhere):
        // hide the sidebar while the full-screen home menu is displayed. The
        // event has NO payload — the state lives on the home_menu service
        // (optional-chained: Community has no such service and never fires this).
        useBus(this.env.bus, "HOME-MENU:TOGGLED", () => {
            this.state.homeMenuOpen = Boolean(this.env.services.home_menu?.hasHomeMenu);
        });

        // Push the action content aside + hide the (duplicated) top sections.
        useEffect(
            (visible) => {
                document.body.classList.toggle("o_mindscript_sidebar_on", visible);
                return () => document.body.classList.remove("o_mindscript_sidebar_on");
            },
            () => [this.isVisible]
        );
    }

    // ------------------------------------------------------------------
    // data
    // ------------------------------------------------------------------

    loadSections() {
        const app = this.menuService.getCurrentApp();
        this.state.appName = app ? app.name : "";
        this.state.sections = app
            ? this.menuService.getMenuAsTree(app.id).childrenTree || []
            : [];
        this.state.openIds = {};
        this.state.activeId = null;
        this.state.query = "";
        // sibling map: opening an item auto-closes its siblings (accordion)
        this._siblingsOf = {};
        const walk = (nodes) => {
            const ids = nodes.map((n) => n.id);
            for (const node of nodes) {
                this._siblingsOf[node.id] = ids;
                walk(node.childrenTree || []);
            }
        };
        walk(this.state.sections);
        // single top-level section: open it by default (nicer first paint)
        if (this.state.sections.length === 1 && this.state.sections[0].childrenTree?.length) {
            this.state.openIds[this.state.sections[0].id] = true;
        }
    }

    get isVisible() {
        return Boolean(
            this.state.sections.length &&
            !this.state.homeMenuOpen &&
            !this.env.isSmall
        );
    }

    get displayedSections() {
        const query = this.state.query.trim().toLowerCase();
        if (!query) {
            return this.state.sections;
        }
        const filter = (nodes) => {
            const out = [];
            for (const node of nodes) {
                const children = filter(node.childrenTree || []);
                if (children.length || node.name.toLowerCase().includes(query)) {
                    out.push({ ...node, childrenTree: children });
                }
            }
            return out;
        };
        return filter(this.state.sections);
    }

    /** While filtering, every matched branch is expanded. */
    isOpen(item) {
        if (this.state.query.trim()) {
            return true;
        }
        return Boolean(this.state.openIds[item.id]);
    }

    /** Deterministic color index per section name (stable across reloads). */
    colorOf(item) {
        let hash = 0;
        for (const char of item.name || "") {
            hash = (hash * 31 + char.charCodeAt(0)) % 997;
        }
        return hash % N_COLORS;
    }

    initialOf(item) {
        return (item.name || "?").trim().charAt(0).toUpperCase();
    }

    // ------------------------------------------------------------------
    // interactions
    // ------------------------------------------------------------------

    /** Accordion: opening an item closes its siblings first. */
    _openExclusive(item) {
        for (const sibId of this._siblingsOf[item.id] || []) {
            if (sibId !== item.id) {
                delete this.state.openIds[sibId];
            }
        }
        this.state.openIds[item.id] = true;
    }

    toggleOpen(item) {
        if (this.state.openIds[item.id]) {
            delete this.state.openIds[item.id];
        } else {
            this._openExclusive(item);
        }
    }

    onItemClick(item) {
        const hasChildren = Boolean(item.childrenTree?.length);
        if (item.actionID) {
            this.state.activeId = item.id;
            this.menuService.selectMenu(item);
            if (hasChildren) {
                this._openExclusive(item);
            }
        } else if (hasChildren) {
            this.toggleOpen(item);
        }
    }

    /** Home button: back to the apps dashboard. */
    goHome() {
        const homeMenu = this.env.services.home_menu;
        if (homeMenu) {
            homeMenu.toggle(true);   // enterprise: full-screen home menu
        } else {
            window.location.href = "/odoo";  // community fallback
        }
    }
}

registry.category("main_components").add("mindscript_menu_sidebar", {
    Component: MindscriptMenuSidebar,
});
