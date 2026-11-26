/** @odoo-module */

import { patch } from "@web/core/utils/patch";
import { PosPayment } from "@point_of_sale/app/models/pos_payment";
import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { PosOrderline } from "@point_of_sale/app/models/pos_order_line";
import { Orderline } from "@point_of_sale/app/generic_components/orderline/orderline";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { SaudiOrderReceipt } from "@sh_electronic_pos_qr_saudi/app/order_receipt_saudi/order_receipt_saudi";

patch(PosPayment.prototype, {
    export_for_printing() {

        console.log("this ==>", this);
        
        const result = super.export_for_printing(...arguments);
        result['sh_arabic_name'] = this.payment_method_id.sh_payment_method_arabic_name
        return result
    },
});

patch(PosStore.prototype, {
    async printReceipt({ basic = false, order = this.get_order() } = {}) {
        if (this.config.display_qr_code){
            await this.printer.print(
                SaudiOrderReceipt,
                {
                    data: this.orderExportForPrinting(order),
                    formatCurrency: this.env.utils.formatCurrency,
                },
                { webPrintFallback: true }
            );
            const nbrPrint = order.nb_print;
            await this.data.write("pos.order", [order.id], { nb_print: nbrPrint + 1 });
            return true;
        }else{
           await super.printReceipt(...arguments)
        }
    }
})

patch(PosOrder.prototype, {
    setup() {
        super.setup(...arguments);
        this.return_order_ref = []
    },
    export_for_printing() {
        const result = super.export_for_printing(...arguments);
        result['config'] = this.config
        result['order'] = this
        return result
    },
    set_refunded_order_ref(return_order_ref_data) {
        this.return_order_ref.push(return_order_ref_data)
    },
    get_refunded_order_ref() {
        return this.return_order_ref;
    }
});

patch(PosOrderline.prototype, {
    getDisplayData() {
        return {
            ...super.getDisplayData(),
            sh_arabic_name: this.get_product().sh_arabic_name,
        };
    },
});

patch(Orderline, {
    props: {
        ...Orderline.props,
        line: {
            ...Orderline.props.line,
            shape: {
                ...Orderline.props.line.shape,
                sh_arabic_name: { type: [Boolean, String, undefined], optional: true },
            },
        },
    },
});