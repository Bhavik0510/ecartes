# -*- coding: utf-8 -*-

from odoo import models,fields ,api , _
from odoo.exceptions import ValidationError


class ResPartner(models.Model):
    _inherit = 'res.partner'

    company_id = fields.Many2one('res.company', 'Company', index=True)

    # type_of_company = fields.Selection([('prospective_customer', 'Prospective Customer'),
    #                                     ('prospective_tender', 'Prospective Tender'),
    #                                     ('existing_client', 'Existing Client'),
    #                                     ('dealer', 'Dealer'),
    #                                     ('supplier', 'Supplier'),
    #                                     ('lost_company', 'Lost Company')],
    #                                     "Company Type",required=True
    #                                     )
    type_of_company = fields.Many2one('vx.type.of.company', string="Type of Company")

    # industry_type = fields.Selection([('banking_services', 'Banking & Financial Services'),
    #                                    ('government', 'Government - Defense & Security'),
    #                                     ('government_other', 'Government - Other ,MNC & Corporates'),
    #                                     ('solar', 'Solar'),
    #                                     ('education', 'Education'),
    #                                     ('hotels_enterainment', 'Hotels and Entertainment'),
    #                                     ('Power_energy', 'Power & Energy'),
    #                                     ('healthcare', 'Healthcare'),
    #                                     ('technology', 'Technology'),
    #                                     ('sme', 'SME'),
    #                                     ('other', 'Other')],
    #                                     "Industry Type",required=True
    #                                     )  
    industry_id = fields.Many2one("res.partner.industry", "Industry Type")
    gstin = fields.Char("GSTIN")
    fax = fields.Char('Fax')
    cin = fields.Char('CIN')
    # billing_address = fields.Text("Billing Address",required=True)
    
    # shipping_address = fields.Text("Shiping Address",required=True)
    # billing_city = fields.Char("Billing City",required=True)
    # shipping_city = fields.Char("Shiping City",required=True)
    # billing_state = fields.Many2one("res.country.state", string='Billing State',required=True)
    # shipping_state = fields.Many2one("res.country.state", string='Shipping State',required=True)

    # billing_zipcode = fields.Char("Billing Zipcode",required=True)
    # shipping_zipcode = fields.Char("Zipcode Zipcode",required=True)
    # billing_country = fields.Many2one("res.country","Billing Country" ,required=True)
    # shipping_country = fields.Many2one("res.country","Shipping Country",required=True)

    def _default_company_account(self, company, code, fallback_type, own_exact_names=(), preferred_names=(), current_val=False):
        """Return company-scoped account prioritizing company's own code/Sundry/exact-name accounts."""
        Account = self.env['account.account']
        own_base = [
            ('deprecated', '=', False),
            ('company_ids', 'in', [company.id]),
        ]
        own_typed = own_base + [('account_type', '=', fallback_type)]
        hierarchy_typed = [
            ('account_type', '=', fallback_type),
            ('deprecated', '=', False),
            ('company_ids', 'parent_of', company.id),
        ]
        sundry_kw = preferred_names[0] if preferred_names else False

        # 1. Company's own exact code (e.g. 1024 / 2022) or typed Sundry Debtors / Creditors (e.g. 1024M)
        account = Account.search(own_typed + [('code', '=', code)], limit=1)
        if account:
            return account
        if sundry_kw:
            account = Account.search(own_typed + [('name', 'ilike', sundry_kw)], limit=1)
            if account:
                return account

        # 2. Company's own exact account names (e.g. 1023B/1023JK/1023M Sundry Debtors, 2021B/2021JK Sundry Creditors, or own Creditors)
        for exact_name in own_exact_names:
            account = Account.search(own_typed + [('name', '=ilike', exact_name)], limit=1)
            if account:
                return account
            account = Account.search(own_base + [('name', '=ilike', exact_name)], limit=1)
            if account:
                return account

        # 3. Parent/branch hierarchy exact code or Sundry name
        account = Account.search(hierarchy_typed + [('code', '=', code)], limit=1)
        if account:
            return account
        if sundry_kw:
            account = Account.search(hierarchy_typed + [('name', 'ilike', sundry_kw)], limit=1)
            if account:
                return account

        # 4. Existing ir.default only when no company-specific account matched
        if current_val:
            current_account = Account.browse(current_val).exists()
            if current_account and not current_account.deprecated and current_account.account_type == fallback_type:
                return current_account

        # 5. Remaining name fallbacks
        for domain in (own_typed, hierarchy_typed):
            for name_kw in preferred_names[1:]:
                account = Account.search(domain + [('name', 'ilike', name_kw)], limit=1)
                if account:
                    return account
        return Account.search(hierarchy_typed, limit=1)

    def _default_company_location(self, company, xml_id=None, domain=None):
        """Return default stock location for the given company."""
        if xml_id:
            loc = self.env.ref(xml_id, raise_if_not_found=False)
            if loc and loc.company_id in (self.env['res.company'], company):
                return loc
        if domain and 'stock.location' in self.env:
            Location = self.env['stock.location']
            loc = Location.search(domain + [('company_id', '=', company.id)], limit=1)
            if not loc:
                loc = Location.search(domain + [('company_id', '=', False)], limit=1)
            return loc
        return self.env['stock.location'] if 'stock.location' in self.env else False

    @api.model
    def default_get(self, default_fields):
        values = super().default_get(default_fields)
        if self.env.user.has_group('ecartes_contact.own_contacts_group'):
            values['user_id'] = self.env.user.id

        company = self.env.company
        if company:
            if 'property_account_receivable_id' in default_fields:
                rec_account = self._default_company_account(
                    company,
                    '1024',
                    'asset_receivable',
                    own_exact_names=('Sundry Debtors',),
                    preferred_names=('sundry debtor', 'debtor', 'trade receivable', 'receivable'),
                    current_val=values.get('property_account_receivable_id'),
                )
                if rec_account:
                    values['property_account_receivable_id'] = rec_account.id

            if 'property_account_payable_id' in default_fields:
                pay_account = self._default_company_account(
                    company,
                    '2022',
                    'liability_payable',
                    own_exact_names=('Sundry Creditors', 'Creditors'),
                    preferred_names=('sundry creditor', 'creditor', 'trade payable', 'account payable'),
                    current_val=values.get('property_account_payable_id'),
                )
                if pay_account:
                    values['property_account_payable_id'] = pay_account.id

            if 'property_stock_customer' in default_fields and not values.get('property_stock_customer'):
                cust_loc = self._default_company_location(
                    company, xml_id='stock.stock_location_customers', domain=[('usage', '=', 'customer')]
                )
                if cust_loc:
                    values['property_stock_customer'] = cust_loc.id

            if 'property_stock_supplier' in default_fields and not values.get('property_stock_supplier'):
                supp_loc = self._default_company_location(
                    company, xml_id='stock.stock_location_suppliers', domain=[('usage', '=', 'supplier')]
                )
                if supp_loc:
                    values['property_stock_supplier'] = supp_loc.id

            if 'property_stock_subcontractor' in default_fields and not values.get('property_stock_subcontractor'):
                sub_loc = (
                    company.subcontracting_location_id
                    if 'subcontracting_location_id' in company._fields and company.subcontracting_location_id
                    else self._default_company_location(company, domain=[('is_subcontracting_location', '=', True)])
                )
                if sub_loc:
                    values['property_stock_subcontractor'] = sub_loc.id

        return values


    @api.model_create_multi
    def create(self, vals_list):
        res = super(ResPartner, self).create(vals_list)
        # exiting_customer = self.env['res.partner'].sudo().search([]).filtered(lambda a:a.name == vals.get('name') and a.company_type == vals.get('company_type'))
        # if exiting_customer:
        #     raise ValidationError(_("This name's Contact already exits"))
        for rec in res:
            if rec.company_type == 'company' and self._context.get('is_company_create') == False:
                if rec.child_ids and rec.child_ids.filtered(lambda a:a.type == 'invoice'):
                    return res
                else:
                    raise ValidationError(_('You must have atleast one Invoice Address'))
        return res

    def _partner_name_normalize_key(self, name):
        """Safe compare key: name can be False, '', or rarely non-str from bad data."""
        if name in (False, None, ""):
            return ""
        if not isinstance(name, str):
            name = str(name)
        return name.lower().replace(" ", "")

    @api.constrains("name")
    def check_customer_exist(self):
        for rec in self:
            key = self._partner_name_normalize_key(rec.name)
            if not key:
                continue
            rec_id = rec.id
            exiting_customer = self.env["res.partner"].search([]).filtered(
                lambda a, key=key, rec_id=rec_id: a.id != rec_id
                and self._partner_name_normalize_key(a.name) == key
            )
            if exiting_customer:
                raise ValidationError(_("Contact already exits with this name !"))

    @api.onchange('phone', 'mobile', 'email')
    def onchange_contact_number(self):
        contact_id = False
        if self.mobile:
            contact_id = self.env['res.partner'].search(['|', ('mobile', '=', self.mobile), ('phone', '=', self.mobile)])
            if contact_id:
                return {'warning': {
                    'title': _('Warning!'),
                    'message': _("Contact already exits with this Mobile Number !")
                }}
        if self.phone:
            contact_id = self.env['res.partner'].search(['|', ('mobile', '=', self.phone), ('phone', '=', self.phone)])
            if contact_id:
                return {'warning': {
                    'title': _('Warning!'),
                    'message': _("Contact already exits with this Phone Number !")
                }}

        if self.email:
            contact_id = self.env['res.partner'].search([('email', '=', self.email)])
            if contact_id:
                return {'warning': {
                    'title': _('Warning!'),
                    'message': _("Contact already exits with this Email !")
                }}

    #
    # @api.model
    # def _search(self, args, offset=0, limit=None, order=None, count=False, access_rights_uid=None):
    #     if self.env.user.has_group('ecartes_contact.own_contacts_group'):
    #         # args = ['|',('user_id', '=', self.env.user.id),('user_id', '=', False)]
    #         args = [('company_id', 'in', self.env.user.company_ids.ids),('user_id', '=', self.env.user.id)]
    #     return super()._search(args, offset=offset, limit=limit, order=order, count=count, access_rights_uid=access_rights_uid)
    #
    # @api.model
    # def _name_search(self, name, args=None, operator='ilike', limit=100, name_get_uid=None):
    #     if self.env.user.has_group('ecartes_contact.own_contacts_group'):
    #         # args = ['|',('user_id', '=', self.env.user.id),('user_id', '=', False)]
    #         args = [('company_id', 'in', self.env.user.company_ids.ids),('user_id', '=', self.env.user.id)]
    #     return super()._name_search(name=name, args=args, operator=operator,limit=limit,name_get_uid=name_get_uid)
    #

class ResCompany(models.Model):
    _inherit = 'res.company'


    fax = fields.Char('Fax')
    cin = fields.Char('CIN')



