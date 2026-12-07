# -*- coding: utf-8 -*-
from markupsafe import Markup
import base64

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import file_open

# glow images inlined as data URIs, so wkhtmltopdf does not fetch them over HTTP
_WQ_GLOW_CACHE = {}

# Unicode bidi embedding marks (left-to-right, right-to-left, pop)
LRE, RLE, PDF = '‪', '‫', '‬'

WQ_LANGS = [
    ('ar', 'Arabic'),
    ('en', 'English'),
    ('both', 'Arabic + English'),
]

# Report labels: key -> (arabic, english)
WQ_LABELS = {
    'company_name': ('شركة مصنع وسائط النقل للمنتجات المعدنية', None),  # English = company.name
    'quotation': ('عرض سعر', 'QUOTATION'),
    'sales_order': ('أمر بيع', 'SALES ORDER'),
    'quotation_no': ('رقم العرض', 'Quotation No.'),
    'order_no': ('رقم الأمر', 'Order No.'),
    'date': ('التاريخ', 'Date'),
    'valid_until': ('صالح حتى', 'Valid Until'),
    'bill_to': ('مقدَّم إلى', 'BILL TO'),
    'attention': ('عناية', 'Attn.'),
    'phone': ('هاتف', 'Phone'),
    'address': ('العنوان', 'Address'),
    'vat': ('الرقم الضريبي', 'VAT No.'),
    'cr': ('س.ت', 'CR No.'),
    'offer_details': ('بيانات العرض', 'OFFER DETAILS'),
    'client_ref': ('مرجع العميل', 'Customer Ref.'),
    'salesperson': ('مسؤول المبيعات', 'Salesperson'),
    'payment_terms': ('شروط الدفع', 'Payment Terms'),
    'currency': ('العملة', 'Currency'),
    'image': ('الصورة', 'IMAGE'),
    'item': ('الصنف والمواصفات', 'ITEM & SPECIFICATIONS'),
    'qty': ('الكمية', 'QTY'),
    'unit_price': ('سعر الوحدة', 'UNIT PRICE'),
    'discount': ('خصم %', 'DISC %'),
    'amount': ('الإجمالي', 'AMOUNT'),
    'terms': ('الشروط والأحكام', 'TERMS & CONDITIONS'),
    'untaxed': ('المجموع قبل الضريبة', 'Untaxed Amount'),
    'tax': ('ضريبة القيمة المضافة', 'VAT'),
    'total': ('الإجمالي النهائي', 'Total'),
    'authorized': ('المفوَّض بالتوقيع', 'Authorized Signatory'),
    'stamp': ('ختم الشركة', 'Company Stamp'),
    'signature': ('التوقيع', 'Signature'),
    'customer_approval': ('موافقة العميل', 'Customer Approval'),
    'slogan': ('صناعة وطنية بمعايير عالمية', 'National manufacturing, global standards'),
    'for_company': ('عن الشركة', 'For the Company'),
    'name': ('الاسم', 'Name'),
    'approval_note': ('نوافق على عرض السعر أعلاه وعلى الشروط والأحكام الواردة فيه.',
                      'We accept the above quotation and its terms and conditions.'),
    'thanks': ('شكرًا لثقتكم بنا', 'Thank you for your trust'),
}

WQ_DEFAULT_TERMS = [
    ('الأسعار بالريال السعودي وتسليم أرض المصنع – الرياض.',
     'Prices are in Saudi Riyals, ex-works Riyadh factory.'),
    ('الضمان: سنة واحدة ضد عيوب التصنيع.',
     'Warranty: one year against manufacturing defects.'),
    ('المواصفات والمقاسات الخاصة حسب الكمية، والشعار مجاني.',
     'Custom specifications and sizes depend on quantity; logo printing is free.'),
    ('الأسعار لا تشمل النقل والتركيب ما لم يُذكر خلاف ذلك.',
     'Prices exclude transport and installation unless stated otherwise.'),
]


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    wq_report_lang = fields.Selection(
        WQ_LANGS, string='Quotation Language', default='both', required=True,
        help='Language of the printed quotation (titles, labels and terms). '
             'It is also the default product name language of new lines.')
    wq_show_description = fields.Boolean(
        string='Print Product Descriptions', default=True,
        help='Default for the "Print Description" option of the lines.')
    wq_layout = fields.Selection(
        [('table', 'Table'), ('cards', 'Catalogue Cards')],
        string='Quotation Layout', default='table', required=True,
        help='Table: one product per row.\n'
             'Catalogue Cards: two products per row with big photos.')
    wq_image_position = fields.Selection(
        [('start', 'Before the name'),
         ('end', 'After the name'),
         ('above', 'Above the name'),
         ('none', 'No images')],
        string='Image Position', default='start', required=True,
        help='Where product pictures are printed in the Table layout.')
    wq_image_size = fields.Selection(
        [('small', 'Small'), ('medium', 'Medium'), ('large', 'Large')],
        string='Image Size', default='medium', required=True)

    # ------------------------------------------------------------------
    # Report helpers
    # ------------------------------------------------------------------
    @api.model
    def _wq_arabic_lang_code(self):
        langs = self.env['res.lang'].get_installed()
        codes = [code for code, _name in langs]
        if 'ar_001' in codes:
            return 'ar_001'
        return next((c for c in codes if c.startswith('ar')), 'en_US')

    def _wq_report_lang_code(self):
        """Language used to render field values (UoM, payment terms...)."""
        self.ensure_one()
        if self.wq_report_lang == 'en':
            return 'en_US'
        return self._wq_arabic_lang_code()

    def _wq_is_rtl(self):
        self.ensure_one()
        return self.wq_report_lang != 'en'

    def _wq_label(self, key):
        """Return (main, sub) text of a report label for the order language."""
        self.ensure_one()
        ar, en = WQ_LABELS[key]
        if key == 'company_name':
            en = self.company_id.name
        mode = self.wq_report_lang or 'both'
        if mode == 'ar':
            return ar, ''
        if mode == 'en':
            return en, ''
        return ar, ('' if en == ar else en)

    def _wq_label_text(self, key):
        """One-line label, e.g. 'هاتف / Phone' in bilingual mode."""
        main, sub = self._wq_label(key)
        return '%s / %s' % (main, sub) if sub else main

    def _wq_label_html(self, key):
        """'label:' for 'label: value' rows, with each language in its own
        bidi embedding so mixed Arabic/English text keeps its order.

        Unicode embedding characters are used because wkhtmltopdf ignores
        the CSS unicode-bidi property."""
        main, sub = self._wq_label(key)
        open_ = RLE if self._wq_is_rtl() else LRE
        if sub:
            return Markup('%s%s <span class="en">%s%s%s</span>:%s ') % (open_, main, LRE, sub, PDF, PDF)
        return Markup('%s%s:%s ') % (open_, main, PDF)

    @api.model
    def _wq_ltr(self, value):
        """Keep a left-to-right value (phone, numbers) in order inside RTL text."""
        return '%s%s%s' % (LRE, value or '', PDF) if value else ''

    def _wq_default_terms(self):
        self.ensure_one()
        return [self._wq_pick(ar, en) for ar, en in WQ_DEFAULT_TERMS]

    def _wq_pick(self, ar, en):
        mode = self.wq_report_lang or 'both'
        if mode == 'ar':
            return ar, ''
        if mode == 'en':
            return en, ''
        return ar, en

    def _wq_image_box(self):
        """(width, height) in px of the product picture frame."""
        self.ensure_one()
        if self.wq_layout == 'cards':
            return {'small': (150, 95), 'medium': (210, 130), 'large': (290, 180)}[self.wq_image_size or 'medium']
        if self.wq_image_position == 'above':
            return {'small': (110, 75), 'medium': (160, 105), 'large': (230, 150)}[self.wq_image_size or 'medium']
        return {'small': (60, 44), 'medium': (84, 60), 'large': (120, 86)}[self.wq_image_size or 'medium']

    def _wq_card_rows(self):
        """Rows for the Catalogue Cards layout: ('section'|'note', line) or ('cards', [line, line])."""
        self.ensure_one()
        rows, pending = [], []
        for line in self.order_line:
            if line.display_type in ('line_section', 'line_note'):
                if pending:
                    rows.append(('cards', pending))
                    pending = []
                rows.append(('section' if line.display_type == 'line_section' else 'note', line))
            elif not line.display_type and not line.is_downpayment:
                pending.append(line)
                if len(pending) == 2:
                    rows.append(('cards', pending))
                    pending = []
        if pending:
            rows.append(('cards', pending))
        return rows

    # ------------------------------------------------------------------
    # Product Gallery (sale order form)
    # ------------------------------------------------------------------
    @api.model
    def wq_gallery_products(self, order_id=False, pricelist_id=False):
        """Products shown in the Product Gallery of the sale order form."""
        order = self.browse(order_id).exists() if order_id else self.browse()
        pricelist = order.pricelist_id or self.env['product.pricelist'].browse(pricelist_id).exists()
        currency = order.currency_id or pricelist.currency_id or self.env.company.currency_id
        ar_code = self._wq_arabic_lang_code()

        products = self.env['product.product'].search(
            [('sale_ok', '=', True), '|', ('company_id', '=', False),
             ('company_id', '=', (order.company_id or self.env.company).id)],
            order='categ_id, default_code, name', limit=500)
        names_ar = {r['id']: r for r in products.with_context(lang=ar_code).read(['name', 'description_sale'])}
        names_en = {r['id']: r for r in products.with_context(lang='en_US').read(['name', 'description_sale'])}
        in_order = {}
        for line in order.order_line.filtered(lambda l: l.product_id and not l.display_type):
            in_order[line.product_id.id] = in_order.get(line.product_id.id, 0.0) + line.product_uom_qty

        result = []
        for product in products:
            price = pricelist._get_product_price(product, 1.0, currency=currency) if pricelist else product.lst_price
            ar, en = names_ar[product.id], names_en[product.id]
            result.append({
                'id': product.id,
                'code': product.default_code or '',
                'name_ar': ar['name'],
                'name_en': en['name'],
                'desc_ar': ar['description_sale'] or '',
                'desc_en': en['description_sale'] or '',
                'categ_id': product.categ_id.id,
                'categ_name': product.categ_id.name,
                'price': price,
                'uom': product.uom_id.name,
                'has_image': bool(product.image_128),
                'write_date': fields.Datetime.to_string(product.write_date),
                'qty_in_order': in_order.get(product.id, 0.0),
            })
        return {
            'products': result,
            'currency': {'symbol': currency.symbol, 'position': currency.position,
                         'digits': currency.decimal_places},
        }

    def wq_gallery_add_product(self, product_id, qty=1.0, name_lang=False, show_description=None):
        """Add a product from the gallery (or increase its quantity) and return the order line id."""
        self.ensure_one()
        if self.state not in ('draft', 'sent'):
            raise UserError(_('Products can only be added to a quotation.'))
        product = self.env['product.product'].browse(product_id).exists()
        if not product:
            raise UserError(_('This product no longer exists.'))
        line = self.order_line.filtered(
            lambda l: l.product_id == product and not l.display_type and not l.is_downpayment)[:1]
        if line and not name_lang and show_description is None:
            line.product_uom_qty += qty
        else:
            vals = {
                'order_id': self.id,
                'product_id': product.id,
                'product_uom_qty': qty,
                'sequence': max(self.order_line.mapped('sequence') or [9]) + 1,
            }
            if name_lang:
                vals['wq_name_lang'] = name_lang
            if show_description is not None:
                vals['wq_show_description'] = show_description
            line = self.env['sale.order.line'].create(vals)
        return line.id

    def wq_gallery_set_qty(self, product_id, qty):
        """Set the total quantity of a product in the quotation from the gallery
        (+ / - buttons or typed quantity). Zero or less removes its lines.
        Returns the new total quantity."""
        self.ensure_one()
        if self.state not in ('draft', 'sent'):
            raise UserError(_('Quantities can only be changed on a quotation.'))
        product = self.env['product.product'].browse(product_id).exists()
        if not product:
            raise UserError(_('This product no longer exists.'))
        qty = float(qty or 0.0)
        lines = self.order_line.filtered(
            lambda l: l.product_id == product and not l.display_type and not l.is_downpayment)
        if qty <= 0:
            lines.unlink()
            return 0.0
        if not lines:
            self.wq_gallery_add_product(product.id, qty=qty)
            return qty
        # change the last line so the other lines keep their quantities
        others = sum((lines - lines[-1:]).mapped('product_uom_qty'))
        if qty - others > 0:
            lines[-1].product_uom_qty = qty - others
        else:
            lines[0].product_uom_qty = qty
            (lines - lines[0]).unlink()
        return qty

    def _wq_glow_uri(self, name):
        """Data URI of a report glow image (teal / blue), cached per process."""
        if name not in _WQ_GLOW_CACHE:
            with file_open('wasat_quotation_report/static/img/glow_%s.png' % name, 'rb') as f:
                _WQ_GLOW_CACHE[name] = 'data:image/png;base64,' + base64.b64encode(f.read()).decode()
        return _WQ_GLOW_CACHE[name]


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    wq_name_lang = fields.Selection(
        WQ_LANGS, string='Print Language',
        compute='_compute_wq_print_options', store=True, readonly=False, precompute=True,
        help='Language of the product name and description on the printed quotation.')
    wq_show_description = fields.Boolean(
        string='Print Description',
        compute='_compute_wq_print_options', store=True, readonly=False, precompute=True,
        help='Print the product description under the product name.')
    wq_show_image = fields.Boolean(
        string='Print Image', default=True,
        help='Print the product picture on the quotation.')

    @api.depends('product_id', 'order_id.wq_report_lang', 'order_id.wq_show_description')
    def _compute_wq_print_options(self):
        for line in self:
            line.wq_name_lang = line.order_id.wq_report_lang or 'both'
            line.wq_show_description = line.order_id.wq_show_description

    def _wq_print_texts(self):
        """Return (titles, descriptions) to print for this line.

        Product lines use the product's translations in the selected language(s);
        when the product has no sales description, the extra lines typed in the
        line description are used. Lines without a product print their own text.
        """
        self.ensure_one()
        text_lines = [x.strip() for x in (self.name or '').split('\n')]
        typed_title = text_lines[0] if text_lines else ''
        typed_desc = ' '.join(x for x in text_lines[1:] if x)

        if not self.product_id:
            return [typed_title], ([typed_desc] if typed_desc and self.wq_show_description else [])

        mode = self.wq_name_lang or 'both'
        ar_code = self.order_id._wq_arabic_lang_code()
        codes = {'ar': [ar_code], 'en': ['en_US'], 'both': [ar_code, 'en_US']}[mode]

        titles, descs = [], []
        for code in codes:
            product = self.product_id.with_context(lang=code)
            title = (product.display_name or '').strip()
            if title and title not in titles:
                titles.append(title)
            desc = ' '.join(x.strip() for x in (product.description_sale or '').split('\n') if x.strip())
            if desc and desc not in descs:
                descs.append(desc)

        if not descs and typed_desc:
            descs = [typed_desc]
        if not self.wq_show_description:
            descs = []
        return titles or [typed_title], descs
