// /** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { TicketScreen } from "@point_of_sale/app/screens/ticket_screen/ticket_screen";
import { patch } from "@web/core/utils/patch";

patch(TicketScreen.prototype, {
    
    async onDoRefund() {
        await  super.onDoRefund()
        var self = this;
        const order = this.getSelectedOrder();
        if(order && self.pos.config.show_return_order_ref){
            self.pos.get_order().set_refunded_order_ref(order.name)
        }
    }
});
