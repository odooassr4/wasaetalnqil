from collections import defaultdict
from datetime import date, datetime, time, timedelta

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.osv import expression

# how many items the long lists and the chart series keep
TOP_OPPORTUNITIES = 50
TOP_COUNTRIES = 10
TOP_SERIES = 6
STALE_DAYS = 30


class WasatCrmDashboard(models.AbstractModel):
    """Data source of the CRM & sales dashboard (client action ``wasat_crm_dashboard``).

    Everything is read with the current user's rights, so record rules apply:
    a salesperson limited to their own documents sees only their own figures.
    """
    _name = 'wasat.crm.dashboard'
    _description = 'CRM & Sales Dashboard'

    # ------------------------------------------------------------------
    # entry points
    # ------------------------------------------------------------------
    @api.model
    def get_filter_options(self):
        """Choices of the filter bar, and the default scope of the current user."""
        Lead = self.env['crm.lead']
        users = Lead._read_group([('type', '=', 'opportunity'), ('user_id', '!=', False)], ['user_id'])
        is_manager = self.env.user.has_group('sales_team.group_sale_manager')
        return {
            'users': sorted(({'id': u.id, 'name': u.name} for (u,) in users), key=lambda r: r['name']),
            'teams': [{'id': t.id, 'name': t.name} for t in self.env['crm.team'].search([])],
            'stages': [{'id': s.id, 'name': s.name} for s in self.env['crm.stage'].search([])],
            'campaigns': [{'id': c.id, 'name': c.name} for c in self.env['utm.campaign'].search([])],
            'sources': [{'id': s.id, 'name': s.name} for s in self.env['utm.source'].search([])],
            'current_user': {'id': self.env.user.id, 'name': self.env.user.name},
            'default_scope': 'team' if is_manager else 'mine',
            'currency': self._currency_info(),
        }

    @api.model
    def get_dashboard_data(self, filters=None):
        filters = filters or {}
        date_from, date_to = self._period(filters)
        span = (date_to - date_from).days + 1
        prev_to = date_from - timedelta(days=1)
        prev_from = prev_to - timedelta(days=span - 1)

        base = self._lead_domain(filters)
        return {
            'period': {'from': fields.Date.to_string(date_from), 'to': fields.Date.to_string(date_to),
                       'prev_from': fields.Date.to_string(prev_from), 'prev_to': fields.Date.to_string(prev_to)},
            'currency': self._currency_info(),
            'kpis': self._kpis(filters, base, date_from, date_to, prev_from, prev_to),
            'focus': self._focus(filters, base),
            'trend': self._trend(filters, base, date_from, date_to),
            'stage_pipeline': self._stage_pipeline(base),
            'agents': self._agents(filters, base, date_from, date_to),
            'countries': self._countries(base, date_from, date_to),
            'opportunities': self._opportunities(base),
            'breakdowns': self._breakdowns(base, date_from, date_to),
            'domains': self._domains(filters, base, date_from, date_to),
        }

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _currency_info(self):
        cur = self.env.company.currency_id
        return {'symbol': cur.symbol, 'position': cur.position, 'name': cur.name, 'digits': cur.decimal_places}

    def _period(self, filters):
        today = fields.Date.context_today(self)
        date_from = fields.Date.to_date(filters.get('date_from')) or today.replace(month=1, day=1)
        date_to = fields.Date.to_date(filters.get('date_to')) or today
        if date_from > date_to:
            date_from, date_to = date_to, date_from
        return date_from, date_to

    @staticmethod
    def _dt_range(field, date_from, date_to):
        """Domain on a datetime field covering whole days from date_from to date_to."""
        return [(field, '>=', datetime.combine(date_from, time.min)),
                (field, '<', datetime.combine(date_to + timedelta(days=1), time.min))]

    def _user_ids(self, filters):
        if filters.get('scope') == 'mine':
            return [self.env.user.id]
        return [int(u) for u in (filters.get('user_ids') or [])]

    def _lead_domain(self, filters):
        """Opportunities matching the filter bar, archived (lost) ones included."""
        domain = [('type', '=', 'opportunity')]
        user_ids = self._user_ids(filters)
        if user_ids:
            domain.append(('user_id', 'in', user_ids))
        for key, field in (('team_id', 'team_id'), ('stage_id', 'stage_id'),
                           ('campaign_id', 'campaign_id'), ('source_id', 'source_id')):
            if filters.get(key):
                domain.append((field, '=', int(filters[key])))
        return domain

    def _order_domain(self, filters):
        domain = [('state', '=', 'sale')]
        user_ids = self._user_ids(filters)
        if user_ids:
            domain.append(('user_id', 'in', user_ids))
        for key in ('team_id', 'campaign_id', 'source_id'):
            if filters.get(key):
                domain.append((key, '=', int(filters[key])))
        return domain

    @property
    def _leads(self):
        return self.env['crm.lead'].with_context(active_test=False)

    @staticmethod
    def _won(domain):
        return expression.AND([domain, [('active', '=', True), ('stage_id.is_won', '=', True)]])

    @staticmethod
    def _lost(domain):
        return expression.AND([domain, [('active', '=', False), ('probability', '=', 0)]])

    @staticmethod
    def _open(domain):
        return expression.AND([domain, [('active', '=', True), ('stage_id.is_won', '=', False)]])

    def _sum_count(self, domain, field='expected_revenue'):
        [(total, count)] = self._leads._read_group(domain, [], [f'{field}:sum', '__count'])
        return total or 0.0, count

    @staticmethod
    def _delta(cur, prev):
        if not prev:
            return None
        return round((cur - prev) / abs(prev) * 100, 1)

    def _months(self, date_from, date_to, minimum=6):
        """First day of every month of the period (at least ``minimum`` months back from date_to)."""
        end = date_to.replace(day=1)
        start = min(date_from.replace(day=1), end - relativedelta(months=minimum - 1))
        months = []
        while start <= end:
            months.append(start)
            start += relativedelta(months=1)
        return months

    @staticmethod
    def _month_key(value):
        if not value:
            return None
        if isinstance(value, datetime):
            value = value.date()
        return value.replace(day=1)

    # ------------------------------------------------------------------
    # sections
    # ------------------------------------------------------------------
    def _period_stats(self, base, filters, date_from, date_to):
        closed = self._dt_range('date_closed', date_from, date_to)
        won_amount, won_count = self._sum_count(self._won(expression.AND([base, closed])))
        _lost_amount, lost_count = self._sum_count(self._lost(expression.AND([base, closed])))
        [(avg_days,)] = self._leads._read_group(self._won(expression.AND([base, closed])), [], ['day_close:avg'])
        sales_domain = expression.AND([self._order_domain(filters), self._dt_range('date_order', date_from, date_to)])
        [(sales, orders)] = self.env['sale.order']._read_group(sales_domain, [], ['amount_untaxed:sum', '__count'])
        _new_amount, new_count = self._sum_count(expression.AND([base, self._dt_range('create_date', date_from, date_to)]))
        closed_count = won_count + lost_count
        return {
            'won_amount': won_amount, 'won_count': won_count, 'lost_count': lost_count,
            'win_rate': round(won_count / closed_count * 100, 2) if closed_count else 0.0,
            'avg_days': round(avg_days or 0.0, 1), 'sales': sales or 0.0, 'orders': orders,
            'new_count': new_count,
        }

    def _kpis(self, filters, base, date_from, date_to, prev_from, prev_to):
        cur = self._period_stats(base, filters, date_from, date_to)
        prev = self._period_stats(base, filters, prev_from, prev_to)

        open_domain = self._open(base)
        pipeline, open_count = self._sum_count(open_domain)
        weighted, _cnt = self._sum_count(open_domain, 'prorated_revenue')
        [(avg_prob,)] = self._leads._read_group(open_domain, [], ['probability:avg'])
        now = fields.Datetime.now()
        open_dates = self._leads.search_read(open_domain, ['create_date', 'write_date'])
        ages = [(now - r['create_date']).days for r in open_dates if r['create_date']]
        stale = sum(1 for r in open_dates if r['write_date'] and (now - r['write_date']).days > STALE_DAYS)

        def kpi(key, label, value, fmt, prev_value=None, better='up', sub=None, delta=True):
            item = {'key': key, 'label': label, 'value': value, 'format': fmt, 'better': better, 'sub': sub}
            if delta:
                item['delta'] = (round(value - prev_value, 2) if fmt == 'pct' else self._delta(value, prev_value))
                item['delta_unit'] = 'pts' if fmt == 'pct' else '%'
            return item

        return [
            kpi('sales', _('Confirmed sales'), cur['sales'], 'money', prev['sales'],
                sub=_('%s orders', cur['orders'])),
            kpi('won_amount', _('Won revenue'), cur['won_amount'], 'money', prev['won_amount']),
            kpi('won_count', _('Won deals'), cur['won_count'], 'int', prev['won_count'],
                sub=_('%s lost', cur['lost_count'])),
            kpi('win_rate', _('Win rate'), cur['win_rate'], 'pct', prev['win_rate']),
            kpi('avg_days', _('Avg days to close'), cur['avg_days'], 'days', prev['avg_days'], better='down'),
            kpi('pipeline', _('Pipeline value'), pipeline, 'money', delta=False,
                sub=_('%s open deals', open_count)),
            kpi('weighted', _('Expected revenue'), weighted, 'money', delta=False,
                sub=_('avg. probability %s%%', round(avg_prob or 0))),
            kpi('open_age', _('Avg open deal age'), round(sum(ages) / len(ages), 1) if ages else 0.0, 'days',
                delta=False, sub=_('%s idle > %s days', stale, STALE_DAYS)),
            kpi('new_count', _('New opportunities'), cur['new_count'], 'int', prev['new_count']),
        ]

    def _focus(self, filters, base):
        """'My day' panel: what the salesperson should act on now."""
        today = fields.Date.context_today(self)
        user_ids = self._user_ids(filters) or None
        act_domain = [('res_model', '=', 'crm.lead')]
        if user_ids:
            act_domain.append(('user_id', 'in', user_ids))
        Activity = self.env['mail.activity']
        overdue = Activity.search_count(act_domain + [('date_deadline', '<', today)])
        due_today = Activity.search_count(act_domain + [('date_deadline', '=', today)])

        open_domain = self._open(base)
        week_end = today + timedelta(days=7)
        closing = self._leads.search(open_domain + [('date_deadline', '>=', today), ('date_deadline', '<=', week_end)],
                                     order='date_deadline, expected_revenue desc', limit=6)
        late_count = self._leads.search_count(open_domain + [('date_deadline', '<', today)])
        stale_limit = fields.Datetime.now() - timedelta(days=STALE_DAYS)
        stale_count = self._leads.search_count(open_domain + [('write_date', '<', stale_limit)])
        return {
            'overdue_activities': overdue,
            'today_activities': due_today,
            'late_deals': late_count,
            'stale_deals': stale_count,
            'closing_week': [{
                'id': lead.id, 'name': lead.name, 'partner': lead.partner_id.display_name or lead.contact_name or '',
                'amount': lead.expected_revenue, 'probability': lead.probability,
                'deadline': fields.Date.to_string(lead.date_deadline), 'stage': lead.stage_id.name,
            } for lead in closing],
            'activity_domain': act_domain,
            'stale_domain': open_domain + [('write_date', '<', fields.Datetime.to_string(stale_limit))],
            'late_domain': open_domain + [('date_deadline', '<', fields.Date.to_string(today))],
        }

    def _trend(self, filters, base, date_from, date_to):
        months = self._months(date_from, date_to)
        start, end = months[0], date_to
        won = self._leads._read_group(self._won(expression.AND([base, self._dt_range('date_closed', start, end)])),
                                      ['date_closed:month'], ['expected_revenue:sum', '__count'])
        created = self._leads._read_group(expression.AND([base, self._dt_range('create_date', start, end)]),
                                          ['create_date:month'], ['__count'])
        sales = self.env['sale.order']._read_group(
            expression.AND([self._order_domain(filters), self._dt_range('date_order', start, end)]),
            ['date_order:month'], ['amount_untaxed:sum'])
        won_map = {self._month_key(m): (a, c) for m, a, c in won}
        created_map = {self._month_key(m): c for m, c in created}
        sales_map = {self._month_key(m): a for m, a in sales}
        return {
            'months': [fields.Date.to_string(m) for m in months],
            'won_amount': [won_map.get(m, (0, 0))[0] or 0.0 for m in months],
            'won_count': [won_map.get(m, (0, 0))[1] for m in months],
            'created': [created_map.get(m, 0) for m in months],
            'sales': [sales_map.get(m, 0.0) or 0.0 for m in months],
        }

    def _top_series(self, rows, limit=TOP_SERIES):
        """rows: {series_name: total}. Keep the biggest ones, the rest go to 'Other'."""
        names = sorted(rows, key=lambda n: rows[n], reverse=True)
        return names[:limit], set(names[limit:])

    def _stage_pipeline(self, base):
        """Open pipeline by stage, stacked by lead source."""
        stages = self.env['crm.stage'].search([('is_won', '=', False)])
        groups = self._leads._read_group(self._open(base), ['stage_id', 'source_id'], ['expected_revenue:sum', '__count'])
        none_label = _('Direct / unknown')
        other_label = _('Other')
        totals = defaultdict(float)
        for _stage, source, amount, _count in groups:
            totals[source.name or none_label] += amount or 0.0
        keep, others = self._top_series(totals)
        series_names = keep + ([other_label] if others else [])
        data = {name: [0.0] * len(stages) for name in series_names}
        counts = [0] * len(stages)
        index = {s.id: i for i, s in enumerate(stages)}
        for stage, source, amount, count in groups:
            if stage.id not in index:
                continue
            name = source.name or none_label
            name = other_label if name in others else name
            data[name][index[stage.id]] += amount or 0.0
            counts[index[stage.id]] += count
        return {
            'stages': [{'id': s.id, 'name': s.name} for s in stages],
            'counts': counts,
            'series': [{'name': n, 'data': data[n]} for n in series_names],
        }

    def _agents(self, filters, base, date_from, date_to):
        closed = self._dt_range('date_closed', date_from, date_to)
        won = self._leads._read_group(self._won(expression.AND([base, closed])), ['user_id'],
                                      ['expected_revenue:sum', '__count', 'day_close:avg'])
        lost = self._leads._read_group(self._lost(expression.AND([base, closed])), ['user_id'], ['__count'])
        opened = self._leads._read_group(self._open(base), ['user_id'], ['expected_revenue:sum', '__count'])
        by_stage = self._leads._read_group(self._open(base), ['user_id', 'stage_id'], ['expected_revenue:sum'])
        sales = self.env['sale.order']._read_group(
            expression.AND([self._order_domain(filters), self._dt_range('date_order', date_from, date_to)]),
            ['user_id'], ['amount_untaxed:sum'])

        rows = {}

        def row(user):
            if user.id not in rows:
                rows[user.id] = {'user_id': user.id or False, 'name': user.name or _('Unassigned'),
                                 'open': 0, 'pipeline': 0.0, 'won': 0, 'won_amount': 0.0, 'lost': 0,
                                 'avg_days': 0.0, 'sales': 0.0, 'stages': {}}
            return rows[user.id]

        for user, amount, count, days in won:
            r = row(user)
            r.update(won=count, won_amount=amount or 0.0, avg_days=round(days or 0.0, 1))
        for user, count in lost:
            row(user)['lost'] = count
        for user, amount, count in opened:
            r = row(user)
            r.update(open=count, pipeline=amount or 0.0)
        for user, amount in sales:
            row(user)['sales'] = amount or 0.0
        for user, stage, amount in by_stage:
            row(user)['stages'][stage.id] = amount or 0.0

        result = []
        for r in rows.values():
            closed_count = r['won'] + r['lost']
            r['win_rate'] = round(r['won'] / closed_count * 100, 2) if closed_count else 0.0
            result.append(r)
        result.sort(key=lambda r: (r['won_amount'], r['pipeline']), reverse=True)
        for rank, r in enumerate(result, 1):
            r['rank'] = rank
        return result

    def _countries(self, base, date_from, date_to):
        """Won deals per country (lead country, else customer country)."""
        closed = self._dt_range('date_closed', date_from, date_to)
        won = self._leads.search_read(self._won(expression.AND([base, closed])),
                                      ['country_id', 'partner_id', 'expected_revenue'])
        partner_country = {p.id: p.country_id for p in self.env['res.partner'].browse(
            {r['partner_id'][0] for r in won if r['partner_id'] and not r['country_id']})}
        totals = defaultdict(lambda: {'won': 0, 'amount': 0.0})
        names = {}
        for r in won:
            if r['country_id']:
                cid, cname = r['country_id']
            else:
                country = partner_country.get(r['partner_id'] and r['partner_id'][0])
                cid, cname = (country.id, country.name) if country else (0, _('Unknown'))
            names[cid] = cname
            totals[cid]['won'] += 1
            totals[cid]['amount'] += r['expected_revenue'] or 0.0
        codes = {c.id: (c.code or '').lower() for c in self.env['res.country'].browse([c for c in totals if c])}
        rows = [{'country_id': cid, 'name': names[cid], 'code': codes.get(cid, ''), **vals}
                for cid, vals in totals.items()]
        rows.sort(key=lambda r: r['amount'], reverse=True)
        return rows[:TOP_COUNTRIES]

    def _opportunities(self, base):
        leads = self._leads.search(self._open(base), order='expected_revenue desc, id desc', limit=TOP_OPPORTUNITIES)
        today = fields.Date.context_today(self)
        return [{
            'id': lead.id,
            'name': lead.name,
            'partner': lead.partner_id.display_name or lead.partner_name or lead.contact_name or '',
            'create_date': fields.Date.to_string(lead.create_date.date()) if lead.create_date else False,
            'amount': lead.expected_revenue,
            'stage': lead.stage_id.name or '',
            'user': lead.user_id.name or '',
            'source': lead.source_id.name or '',
            'campaign': lead.campaign_id.name or '',
            'probability': round(lead.probability or 0.0),
            'deadline': fields.Date.to_string(lead.date_deadline) if lead.date_deadline else False,
            'late': bool(lead.date_deadline and lead.date_deadline < today),
            'priority': int(lead.priority or 0),
        } for lead in leads]

    def _breakdowns(self, base, date_from, date_to):
        closed = self._dt_range('date_closed', date_from, date_to)
        won_domain = self._won(expression.AND([base, closed]))

        # won amount by customer industry
        industry = defaultdict(float)
        for r in self._leads.search_read(won_domain, ['partner_id', 'expected_revenue']):
            name = _('Not set')
            if r['partner_id']:
                partner = self.env['res.partner'].browse(r['partner_id'][0])
                name = partner.industry_id.name or partner.commercial_partner_id.industry_id.name or name
            industry[name] += r['expected_revenue'] or 0.0
        industry_rows = sorted(({'name': k, 'amount': v} for k, v in industry.items()),
                               key=lambda r: r['amount'], reverse=True)[:8]

        # won amount per month, stacked by source
        months = self._months(date_from, date_to)
        groups = self._leads._read_group(self._won(expression.AND([base, self._dt_range('date_closed', months[0], date_to)])),
                                         ['date_closed:month', 'source_id'], ['expected_revenue:sum'])
        none_label = _('Direct / unknown')
        totals = defaultdict(float)
        for _m, source, amount in groups:
            totals[source.name or none_label] += amount or 0.0
        keep, others = self._top_series(totals)
        other_label = _('Other')
        names = keep + ([other_label] if others else [])
        index = {m: i for i, m in enumerate(months)}
        data = {n: [0.0] * len(months) for n in names}
        for month, source, amount in groups:
            name = source.name or none_label
            name = other_label if name in others else name
            i = index.get(self._month_key(month))
            if i is not None:
                data[name][i] += amount or 0.0

        # lost reasons
        lost = self._leads._read_group(self._lost(expression.AND([base, closed])), ['lost_reason_id'], ['__count'])
        lost_rows = sorted(({'name': reason.name or _('No reason'), 'count': count} for reason, count in lost),
                           key=lambda r: r['count'], reverse=True)

        # opportunities created per month and their current stage
        stages = self.env['crm.stage'].search([])
        created = self._leads._read_group(
            expression.AND([base, self._dt_range('create_date', date_from, date_to)]),
            ['create_date:month', 'stage_id', 'active'], ['__count'])
        matrix = defaultdict(lambda: defaultdict(int))
        for month, stage, active, count in created:
            key = fields.Date.to_string(self._month_key(month))
            matrix[key]['lost' if not active else stage.id] += count
        matrix_rows = [{'month': m, 'cells': [matrix[m].get(s.id, 0) for s in stages] + [matrix[m].get('lost', 0)]}
                       for m in sorted(matrix)]
        return {
            'industry': industry_rows,
            'source_month': {'months': [fields.Date.to_string(m) for m in months],
                             'series': [{'name': n, 'data': data[n]} for n in names]},
            'lost_reasons': lost_rows,
            'stage_matrix': {'columns': [s.name for s in stages] + [_('Lost')], 'rows': matrix_rows},
        }

    def _domains(self, filters, base, date_from, date_to):
        """Domains the dashboard uses to open the matching records when a figure is clicked."""
        closed = self._dt_range('date_closed', date_from, date_to)

        def dump(domain):
            return [tuple(fields.Datetime.to_string(v) if isinstance(v, datetime) else v for v in leaf)
                    if isinstance(leaf, (list, tuple)) else leaf for leaf in domain]

        return {
            'won': dump(self._won(expression.AND([base, closed]))),
            'lost': dump(self._lost(expression.AND([base, closed]))),
            'open': dump(self._open(base)),
            'created': dump(expression.AND([base, self._dt_range('create_date', date_from, date_to)])),
            'sales': dump(expression.AND([self._order_domain(filters),
                                          self._dt_range('date_order', date_from, date_to)])),
        }
