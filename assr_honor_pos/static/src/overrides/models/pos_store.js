import { PosStore } from "@point_of_sale/app/store/pos_store";
import { EditListPopup } from "@point_of_sale/app/store/select_lot_popup/select_lot_popup";

import { patch } from "@web/core/utils/patch";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { _t } from "@web/core/l10n/translation";
import { sprintf } from "@web/core/utils/strings";

patch(EditListPopup.prototype,{
    
    confirm() {
        const unknown_serials =  new Set();
        const exist_options = this.props.options

        for (const item of this.state.array) {
            const itemvalue = item.text;
            // Check if item.text exists in exist_options

            const serialExists = exist_options.some(option => 

                option === itemvalue
            );

            if (!serialExists) {
                unknown_serials.add(itemvalue);
            } 
        }

        if (unknown_serials.size > 0){
                this.dialog.add(AlertDialog, {
                    title: _t("Error"),
                    body: sprintf(
                        _t(
                        "You are trying to sell serial/lot numbers ( %s )not available in stock",
                        Array.from(unknown_serials).join(', ')
                    )),
                });
                return;
            }
            else{
                return super.confirm(...arguments);

        }
    }
});

patch(PosStore.prototype, {
    async pay() {

        const currentOrder = this.get_order();
        // check lines if there any line with unit_price zero or qty zero show alert

        if (!currentOrder.canPay()) {
            return;
        }

        // Check if there are any lines with unit_price zero or qty zero
        const linesWithZeroPrice = currentOrder.lines.filter(
            (line) => line.price_unit === 0 
        );

        const linesWithZeroQty = currentOrder.lines.filter(
            (line) => line.qty === 0
        );

        // Show alert for zero price lines
        if (linesWithZeroPrice.length > 0) {
            this.dialog.add(AlertDialog, {
                title: _t("Error"),
                body: _t(
                    "Some products have zero price. Please set a valid price before proceeding to payment."
                ),
            });
            return;
        }

        // Show alert for zero quantity lines
        if (linesWithZeroQty.length > 0) {
            this.dialog.add(AlertDialog, {
                title: _t("Error"),
                body: _t(
                    "Some products have zero quantity. Please set a valid quantity before proceeding to payment."
                ),
            });
            return;
        }

        if (
            currentOrder.lines.some(
                (line) => line.get_product().tracking !== "none" && !line.has_valid_product_lot()
            ) &&
            (this.pickingType.use_create_lots || this.pickingType.use_existing_lots)
        )
            {
                    this.dialog.add(AlertDialog, {
                        title: _t("Error"),
                        body: _t(
                            "You are trying to sell products with serial/lot numbers, but some of them are not set"
                        ),
                    });
                    return;
            }

        return super.pay(...arguments);
    },

    cashierHasPriceControlRights() {
        //alert(this.user._raw.price_control)
        return  this.user._raw.price_control;
    },
    cashierHasDiscountControlRights(){
        return this.user._raw.discount_control
    }
});
