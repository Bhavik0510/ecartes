from odoo import models, fields, api, _
from odoo.exceptions import UserError


class Manufacture(models.Model):
    _inherit = "mrp.production"
    _order = 'date_start desc'

    @api.model
    def read_group(self, domain, fields, groupby, offset=0, limit=None, orderby=False, lazy=True):
        if not orderby and groupby:
            groupby_fields = groupby if isinstance(groupby, list) else [groupby]
            first_group_field = groupby_fields[0].split(':')[0]
            orderby = f'{first_group_field} desc'

        return super().read_group(
            domain, fields, groupby,
            offset=offset, limit=limit,
            orderby=orderby, lazy=lazy
        )

    def _prepare_stock_lot_values(self):
        """Generate a free serial when + is clicked.

        Standard Odoo takes the latest lot by id and adds 1. If older serials
        were created out of order, that next name may already exist and the
        unique constraint fails immediately on create.
        """
        self.ensure_one()
        Lot = self.env['stock.lot']
        domain_base = [
            ('product_id', '=', self.product_id.id),
            '|',
            ('company_id', '=', False),
            ('company_id', '=', self.company_id.id),
        ]
        name = self.env['ir.sequence'].next_by_code('stock.lot.serial')
        if not name or Lot.search(domain_base + [('name', '=', name)], limit=1):
            name = Lot._get_next_serial(self.company_id, self.product_id)
        attempts = 0
        while name and Lot.search(domain_base + [('name', '=', name)], limit=1):
            name = Lot.generate_lot_names(name, 2)[1]['lot_name']
            attempts += 1
            if attempts > 1000:
                raise UserError(_(
                    "Could not find a free Serial Number automatically. "
                    "Please enter one manually."
                ))
        if not name:
            raise UserError(_("Please set the first Serial Number or a default sequence"))
        return {
            'product_id': self.product_id.id,
            'name': name,
        }
