/** @odoo-module */

import { patch } from "@web/core/utils/patch";
import { PrinterService } from "@point_of_sale/app/printer/printer_service";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";

patch(PrinterService.prototype, {
  setup() {
    super.setup(...arguments);
  },
  printWeb(el) {
    // Replace this for temp. solution of print blank receipt on click of button
    this.renderer.whenMounted({
        el,
        callback: () => {
            // var orig = document.querySelector(".pos-receipt");
            // console.log("orig0", orig);
            // if (orig) {
            //     orig.style.display = "none";
            // }
            window.print();
            // if (orig) {
            //     orig.style.display = "";
            // }
        },
    });
    return true;
},
});
