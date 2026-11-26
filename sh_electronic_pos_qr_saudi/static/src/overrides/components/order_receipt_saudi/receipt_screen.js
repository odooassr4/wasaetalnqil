/** @odoo-module */
import { _t } from "@web/core/l10n/translation";
import { ReceiptScreen } from "@point_of_sale/app/screens/receipt_screen/receipt_screen";
// import { ReprintReceiptScreen } from "@point_of_sale/app/screens/receipt_screen/reprint_receipt_screen";
import { SaudiOrderReceipt } from "@sh_electronic_pos_qr_saudi/app/order_receipt_saudi/order_receipt_saudi";

Object.assign(ReceiptScreen.components, { SaudiOrderReceipt, });
// Object.assign(ReprintReceiptScreen.components, { SaudiOrderReceipt });

