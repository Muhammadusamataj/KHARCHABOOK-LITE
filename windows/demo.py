"""Sample book for demo mode (see privacy.py).

seed(c) fills an empty database with realistic, made-up entries: two construction plots and one
household register, dated over the last four months so the dashboard, charts and reports have
something to show. Every name and amount is invented.
"""
import datetime
import store

PLOT_A = ('demo-plot-a', 'Plot 7, Sunrise Avenue', 'plot', 'Sample construction project')
PLOT_B = ('demo-plot-b', 'House 23, Green Valley', 'plot', 'Sample renovation')
HOME = ('demo-home', 'Home Expenses', 'general', 'Sample household')

# (days ago, register, description, category, subcategory, qty, unit, rate, amount or None, voucher)
ENTRIES = [
    (118, 'a', 'Soil test and site survey', 'Professional Fees', '', 1, '', None, 35000, 'V-001'),
    (115, 'a', 'Map approval fee', 'Government Fees', '', 1, '', None, 82000, 'V-002'),
    (112, 'a', 'Excavation with machine', 'Excavation', '', 18, 'hour', 4500, None, 'V-003'),
    (110, 'a', 'Water tanker', 'Water', '', 6, 'tanker', 2800, None, ''),
    (106, 'a', 'Cement', 'Material', 'Cement', 350, 'bag', 1380, None, 'V-004'),
    (105, 'a', 'Crush', 'Material', 'Crush', 4, 'trolley', 26000, None, 'V-005'),
    (104, 'a', 'Sand', 'Material', 'Sand', 5, 'trolley', 14500, None, 'V-006'),
    (100, 'a', 'Steel 60 grade', 'Material', 'Steel', 2.5, 'ton', 268000, None, 'V-007'),
    (98, 'a', 'Mistri and labour, week 1', 'Labour', '', 1, '', None, 52000, ''),
    (91, 'a', 'Mistri and labour, week 2', 'Labour', '', 1, '', None, 54500, ''),
    (88, 'a', 'Bricks', 'Material', 'Bricks', 12000, 'brick', 17, None, 'V-008'),
    (84, 'a', 'Mistri and labour, week 3', 'Labour', '', 1, '', None, 51000, ''),
    (80, 'a', 'Electricity bill (site meter)', 'Utilities', 'Electricity', 1, '', None, 9400, ''),
    (77, 'a', 'Mistri and labour, week 4', 'Labour', '', 1, '', None, 56000, ''),
    (74, 'a', 'Cement', 'Material', 'Cement', 200, 'bag', 1400, None, 'V-009'),
    (72, 'a', 'Shuttering rent', 'Machinery', '', 1, '', None, 38000, 'V-010'),
    (70, 'a', 'Mistri and labour, week 5', 'Labour', '', 1, '', None, 53000, ''),
    (63, 'a', 'Steel 60 grade', 'Material', 'Steel', 1.5, 'ton', 271000, None, 'V-011'),
    (61, 'a', 'Mistri and labour, week 6', 'Labour', '', 1, '', None, 55500, ''),
    (56, 'a', 'Architect fee, second stage', 'Professional Fees', '', 1, '', None, 120000, 'V-012'),
    (54, 'a', 'Mistri and labour, week 7', 'Labour', '', 1, '', None, 52500, ''),
    (49, 'a', 'Electricity bill (site meter)', 'Utilities', 'Electricity', 1, '', None, 11200, ''),
    (47, 'a', 'Mistri and labour, week 8', 'Labour', '', 1, '', None, 57000, ''),
    (44, 'a', 'Bricks', 'Material', 'Bricks', 8000, 'brick', 17.5, None, 'V-013'),
    (40, 'a', 'Mistri and labour, week 9', 'Labour', '', 1, '', None, 54000, ''),
    (35, 'a', 'Plumbing pipes and fittings', 'Material', '', 1, '', None, 64000, 'V-014'),
    (33, 'a', 'Mistri and labour, week 10', 'Labour', '', 1, '', None, 56500, ''),
    (28, 'a', 'Electrical wiring', 'Material', '', 1, '', None, 87000, 'V-015'),
    (26, 'a', 'Mistri and labour, week 11', 'Labour', '', 1, '', None, 55000, ''),
    (21, 'a', 'Cement', 'Material', 'Cement', 150, 'bag', 1420, None, 'V-016'),
    (19, 'a', 'Mistri and labour, week 12', 'Labour', '', 1, '', None, 58000, ''),
    (14, 'a', 'Security guard, monthly', 'Security', '', 1, '', None, 30000, ''),
    (12, 'a', 'Mistri and labour, week 13', 'Labour', '', 1, '', None, 57500, ''),
    (7, 'a', 'Tiles', 'Material', '', 1800, 'sq ft', 145, None, 'V-017'),
    (5, 'a', 'Mistri and labour, week 14', 'Labour', '', 1, '', None, 59000, ''),
    (2, 'a', 'Transport for tiles', 'Transport', '', 1, '', None, 8500, ''),
    (95, 'b', 'Old plaster removal', 'Labour', '', 1, '', None, 42000, 'H-01'),
    (82, 'b', 'Paint and primer', 'Material', '', 1, '', None, 96000, 'H-02'),
    (60, 'b', 'Painter, full house', 'Labour', '', 1, '', None, 85000, 'H-03'),
    (38, 'b', 'Kitchen cabinets', 'Material', '', 1, '', None, 240000, 'H-04'),
    (16, 'b', 'Carpenter', 'Labour', '', 1, '', None, 60000, 'H-05'),
    (110, 'h', 'Groceries', 'Groceries', '', 1, '', None, 38500, ''),
    (104, 'h', 'School fees', 'Education', '', 1, '', None, 27000, ''),
    (100, 'h', 'Electricity bill', 'Utilities', 'Electricity', 1, '', None, 18400, ''),
    (95, 'h', 'Gas bill', 'Utilities', 'Gas', 1, '', None, 4200, ''),
    (80, 'h', 'Groceries', 'Groceries', '', 1, '', None, 41000, ''),
    (74, 'h', 'School fees', 'Education', '', 1, '', None, 27000, ''),
    (70, 'h', 'Electricity bill', 'Utilities', 'Electricity', 1, '', None, 16900, ''),
    (58, 'h', 'Doctor and medicines', 'Medical', '', 1, '', None, 9800, ''),
    (50, 'h', 'Groceries', 'Groceries', '', 1, '', None, 39500, ''),
    (44, 'h', 'School fees', 'Education', '', 1, '', None, 27000, ''),
    (40, 'h', 'Electricity bill', 'Utilities', 'Electricity', 1, '', None, 14100, ''),
    (36, 'h', 'Car service', 'Transport', '', 1, '', None, 12500, ''),
    (20, 'h', 'Groceries', 'Groceries', '', 1, '', None, 42500, ''),
    (14, 'h', 'School fees', 'Education', '', 1, '', None, 27000, ''),
    (10, 'h', 'Electricity bill', 'Utilities', 'Electricity', 1, '', None, 12800, ''),
    (6, 'h', 'Internet', 'Utilities', 'Internet', 1, '', None, 3500, ''),
    (1, 'h', 'Fuel', 'Transport', '', 1, '', None, 15000, ''),
]


def seed(c, today=None):
    """Fill an empty book. Does nothing if any register exists."""
    if c.execute('SELECT count(*) FROM ledgers').fetchone()[0]:
        return 0
    today = today or datetime.date.today()
    ids = {'a': PLOT_A[0], 'b': PLOT_B[0], 'h': HOME[0]}
    for lid, name, kind, address in (PLOT_A, PLOT_B, HOME):
        store.add_ledger(c, {'name': name, 'type': kind, 'address': address, 'opening': 0}, 'demo', lid=lid)
    n = 0
    for ago, reg, desc, cat, sub, qty, unit, rate, amount, voucher in ENTRIES:
        if amount is None:
            amount = round(qty * rate)
        store.add_expense(c, {'ledger_id': ids[reg], 'date': (today - datetime.timedelta(days=ago)).isoformat(),
                              'description': desc, 'category': cat, 'subcategory': sub, 'qty': qty, 'unit': unit,
                              'rate': rate, 'amount': amount, 'voucher': voucher}, 'demo', record=False)
        n += 1
    c.commit()
    return n
